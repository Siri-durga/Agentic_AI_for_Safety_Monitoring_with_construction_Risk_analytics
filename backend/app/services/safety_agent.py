import uuid
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models import SafetyEvent, Project, Alert, VisionAnalysis, EventHistory
from app.services.safety_decision_engine import evaluate_safety_event
from app.services.alert_service import process_alert_for_event, generate_dedup_key

logger = logging.getLogger("safety_agent")

SUPPORTED_VIOLATION_CATEGORIES = [
    "Missing safety helmet",
    "Missing safety vest",
    "Missing required PPE",
    "Unsafe worker behavior",
    "Working without fall protection",
    "Unauthorized zone access",
    "Improper tool handling",
    "Pedestrian-vehicle proximity risk",
    "Mandatory PPE Compliant"
]


def generate_unique_event_id() -> str:
    """Generates a unique structured event ID, e.g., 'SEV-20261209162000-a1b2c3'."""
    now_str = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    rand_suffix = uuid.uuid4().hex[:6]
    return f"SEV-{now_str}-{rand_suffix}"


def compute_event_fingerprint(
    project_id: int,
    worker_id: str,
    violation_category: str,
    zone: str
) -> str:
    """Computes a stable fingerprint for deduplication across worker/category/zone/project."""
    return generate_dedup_key(project_id, worker_id, violation_category, zone)


def register_and_process_safety_violation(
    db: Session,
    project_id: int,
    worker_id: str,
    zone: str,
    violation_category: str,
    risk_level: str = "Medium",
    evidence_ref: Optional[str] = None,
    source: str = "safety_agent",
    timestamp: Optional[datetime] = None,
    custom_event_id: Optional[str] = None,
    vision_analysis_id: Optional[int] = None,
    analysis_session_id: Optional[str] = None,
    bounding_box: Optional[List[float]] = None,
    confidence: Optional[float] = None,
    hazard_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Core entry point for Safety Event creation & deduplication:
    1. Checks image-hash / custom_event_id idempotency.
    2. Checks active unresolved event fingerprint (project_id, worker_id, category, zone[, image_hash]).
       - If an unresolved event exists: updates repeat_count & last_seen_at, records EventHistory,
         and updates linked alert without creating duplicate records.
    3. Evaluates via Safety Decision Engine & inserts new SafetyEvent under a nested savepoint
       so concurrent requests colliding on active_dedup_key safely merge instead of duplicating.
    """
    event_id = custom_event_id or generate_unique_event_id()
    event_timestamp = timestamp or datetime.utcnow()
    now = datetime.utcnow()
    fingerprint = compute_event_fingerprint(project_id, worker_id, violation_category, zone)

    analysis_obj = None
    if vision_analysis_id:
        analysis_obj = db.query(VisionAnalysis).filter(VisionAnalysis.id == vision_analysis_id).first()
        if analysis_obj:
            if not analysis_session_id:
                analysis_session_id = analysis_obj.analysis_session_id
            # For camera vision detections, scope event fingerprint by image_hash so two distinct images
            # generate independent image-scoped events, while identical image re-uploads & retries deduplicate.
            if source == "camera_vision" and analysis_obj.image_hash:
                fingerprint = f"{fingerprint}__img_{analysis_obj.image_hash[:12]}"

    # 1. Exact custom_event_id idempotency
    if custom_event_id:
        existing_by_id = db.query(SafetyEvent).filter(SafetyEvent.id == custom_event_id).first()
        if existing_by_id:
            decision = evaluate_safety_event(
                db=db,
                project_id=project_id,
                worker_id=worker_id,
                zone=zone,
                violation_category=violation_category,
                base_risk_level=risk_level
            )
            return {
                "event": existing_by_id,
                "evaluation": decision,
                "alert": existing_by_id.alert,
                "is_new_alert": False,
                "is_duplicate_event": True
            }

    # 2. If vision_analysis_id provided, check if this exact image_hash already created events
    if analysis_obj and analysis_obj.image_hash:
        matching_analyses = db.query(VisionAnalysis.id).filter(
            VisionAnalysis.project_id == project_id,
            VisionAnalysis.image_hash == analysis_obj.image_hash
        ).all()
        matching_ids = [row[0] for row in matching_analyses]
        if matching_ids:
            same_image_event = db.query(SafetyEvent).filter(
                SafetyEvent.vision_analysis_id.in_(matching_ids),
                SafetyEvent.event_fingerprint == fingerprint
            ).order_by(SafetyEvent.timestamp.desc()).first()
            if same_image_event:
                logger.info(
                    f"[Event Deduplication] Identical image_hash already processed for "
                    f"fingerprint={fingerprint} (existing event {same_image_event.id}). Skipping duplicate."
                )
                decision = evaluate_safety_event(
                    db=db,
                    project_id=project_id,
                    worker_id=worker_id,
                    zone=zone,
                    violation_category=violation_category,
                    base_risk_level=risk_level
                )
                return {
                    "event": same_image_event,
                    "evaluation": decision,
                    "alert": same_image_event.alert,
                    "is_new_alert": False,
                    "is_duplicate_event": True
                }

    # 3. Evaluate via Safety Decision Engine
    decision = evaluate_safety_event(
        db=db,
        project_id=project_id,
        worker_id=worker_id,
        zone=zone,
        violation_category=violation_category,
        base_risk_level=risk_level
    )

    alert_required = decision["alert_required"]
    evaluated_risk = decision["evaluated_risk_level"]
    decision_reason = decision["decision_reason"]
    recommended_action = decision["recommended_action"]
    initial_status = "alert_generated" if alert_required else "no_alert"

    # 4. Check existing unresolved event with identical active_dedup_key
    existing_active = db.query(SafetyEvent).filter(
        SafetyEvent.active_dedup_key == fingerprint,
        SafetyEvent.event_status != "resolved"
    ).first()

    if existing_active:
        return _merge_into_existing_event(
            db=db,
            existing_event=existing_active,
            decision=decision,
            recommended_action=recommended_action,
            vision_analysis_id=vision_analysis_id,
            evidence_ref=evidence_ref,
            bounding_box=bounding_box,
            confidence=confidence
        )

    # 5. Create new Safety Event inside a savepoint for concurrency safety
    safety_event = SafetyEvent(
        id=event_id,
        project_id=project_id,
        vision_analysis_id=vision_analysis_id,
        analysis_session_id=analysis_session_id,
        worker_id=worker_id,
        zone=zone,
        violation_category=violation_category,
        risk_level=evaluated_risk,
        timestamp=event_timestamp,
        evidence_ref=evidence_ref,
        event_status=initial_status,
        source=source,
        alert_required=alert_required,
        decision_reason=decision_reason,
        evaluated_at=now,
        event_fingerprint=fingerprint,
        active_dedup_key=fingerprint,
        repeat_count=1,
        first_seen_at=now,
        last_seen_at=now,
        bounding_box=bounding_box,
        confidence=confidence,
        hazard_id=hazard_id
    )

    try:
        with db.begin_nested():
            db.add(safety_event)
            db.flush()
    except IntegrityError:
        # Concurrent race hit active_dedup_key unique index — fetch winner & merge!
        logger.warning(f"[Event Deduplication] Concurrent collision on {fingerprint}; merging into active event.")
        winner = db.query(SafetyEvent).filter(
            SafetyEvent.active_dedup_key == fingerprint,
            SafetyEvent.event_status != "resolved"
        ).first()
        if winner:
            return _merge_into_existing_event(
                db=db,
                existing_event=winner,
                decision=decision,
                recommended_action=recommended_action,
                vision_analysis_id=vision_analysis_id,
                evidence_ref=evidence_ref,
                bounding_box=bounding_box,
                confidence=confidence
            )
        raise

    # Log initial creation in EventHistory
    db.add(EventHistory(
        safety_event_id=safety_event.id,
        actor_name="Safety Intelligence System",
        action="created",
        previous_status=None,
        new_status=initial_status,
        notes=f"Created from {source} in {zone} ({violation_category}, {evaluated_risk} risk).",
        metadata_json={"vision_analysis_id": vision_analysis_id, "confidence": confidence}
    ))

    alert_record = None
    is_new_alert = False
    if alert_required:
        alert_record, is_new_alert = process_alert_for_event(
            db=db,
            safety_event=safety_event,
            recommended_action=recommended_action
        )
    else:
        db.commit()

    db.refresh(safety_event)
    if alert_record:
        db.refresh(alert_record)

    return {
        "event": safety_event,
        "evaluation": decision,
        "alert": alert_record,
        "is_new_alert": is_new_alert,
        "is_duplicate_event": False
    }


def _merge_into_existing_event(
    db: Session,
    existing_event: SafetyEvent,
    decision: Dict[str, Any],
    recommended_action: str,
    vision_analysis_id: Optional[int],
    evidence_ref: Optional[str],
    bounding_box: Optional[List[float]],
    confidence: Optional[float]
) -> Dict[str, Any]:
    """Updates repeat_count, last_seen_at, and audit history for an existing unresolved event."""
    now = datetime.utcnow()
    existing_event.repeat_count = (existing_event.repeat_count or 1) + 1
    existing_event.last_seen_at = now
    if vision_analysis_id and not existing_event.vision_analysis_id:
        existing_event.vision_analysis_id = vision_analysis_id
    if evidence_ref:
        existing_event.evidence_ref = evidence_ref
    if bounding_box:
        existing_event.bounding_box = bounding_box
    if confidence is not None:
        existing_event.confidence = confidence

    # Re-evaluate alert if escalated
    alert_record = existing_event.alert
    is_new_alert = False
    if decision["alert_required"]:
        if decision["evaluated_risk_level"] == "High" and existing_event.risk_level != "High":
            existing_event.risk_level = "High"
        existing_event.alert_required = True
        existing_event.decision_reason = decision["decision_reason"]
        alert_record, is_new_alert = process_alert_for_event(
            db=db,
            safety_event=existing_event,
            recommended_action=recommended_action
        )

    db.add(EventHistory(
        safety_event_id=existing_event.id,
        actor_name="Deduplication Engine",
        action="repeat_detected",
        previous_status=existing_event.event_status,
        new_status=existing_event.event_status,
        notes=f"Repeated detection merged (repeat_count={existing_event.repeat_count}).",
        metadata_json={"vision_analysis_id": vision_analysis_id, "confidence": confidence}
    ))
    db.commit()
    db.refresh(existing_event)
    if alert_record:
        db.refresh(alert_record)

    return {
        "event": existing_event,
        "evaluation": decision,
        "alert": alert_record,
        "is_new_alert": is_new_alert,
        "is_duplicate_event": True
    }


def resolve_safety_event(
    db: Session,
    event_id: str,
    officer_name: str,
    resolution_notes: str,
    actor_user_id: Optional[int] = None
) -> SafetyEvent:
    """Marks a SafetyEvent as resolved, clears active_dedup_key, resolves linked alert if open, and logs audit history."""
    event = db.query(SafetyEvent).filter(SafetyEvent.id == event_id).first()
    if not event:
        raise ValueError(f"Safety event '{event_id}' not found.")

    now = datetime.utcnow()
    prev_status = event.event_status
    event.event_status = "resolved"
    event.active_dedup_key = None
    event.resolved_at = now
    event.resolved_by = officer_name
    event.resolution_notes = resolution_notes

    if event.alert and event.alert.status != "Resolved":
        event.alert.status = "Resolved"
        event.alert.resolved_at = now
        event.alert.resolved_by = officer_name
        event.alert.resolution_notes = resolution_notes
        event.alert.is_read = True
        event.alert.updated_at = now

    db.add(EventHistory(
        safety_event_id=event.id,
        actor_user_id=actor_user_id,
        actor_name=officer_name,
        action="resolved",
        previous_status=prev_status,
        new_status="resolved",
        notes=resolution_notes
    ))
    db.commit()
    db.refresh(event)
    return event


def map_vision_violation_to_standard(v_raw: str) -> tuple[str, str]:
    """Maps raw YOLO / vision violation strings to standard category and baseline risk level."""
    clean = (v_raw or "").strip()
    c_lower = clean.lower()

    if "hardhat" in c_lower or "helmet" in c_lower:
        return "Missing safety helmet", "High"
    if "vest" in c_lower:
        return "Missing safety vest", "Medium"
    if "mask" in c_lower or "glove" in c_lower or "ppe" in c_lower:
        return "Missing required PPE", "Low"
    if "fall" in c_lower or "height" in c_lower:
        return "Working without fall protection", "High"
    if "unauthorized" in c_lower or "zone" in c_lower:
        return "Unauthorized zone access", "Medium"
    if "vehicle" in c_lower or "proximity" in c_lower or "conflict" in c_lower:
        return "Pedestrian-vehicle proximity risk", "High"
    return "Unsafe worker behavior", "Medium"


def process_vision_analysis_events(
    db: Session,
    analysis_id: int,
    project_id: Optional[int] = None,
    zone: Optional[str] = None
) -> Dict[str, Any]:
    """
    Connects stored AI Vision results directly to the Safety Event Deduplication & Decision Engine.
    Idempotent on analysis_id and image_hash.
    """
    # 1. Idempotency: Return existing events/alerts if this analysis has already been processed
    existing_events = db.query(SafetyEvent).filter(SafetyEvent.vision_analysis_id == analysis_id).all()
    if existing_events:
        alert_ids = {e.alert_id for e in existing_events if e.alert_id}
        existing_alerts = db.query(Alert).filter(Alert.id.in_(alert_ids)).all() if alert_ids else []
        return {
            "safety_events": existing_events,
            "alerts": existing_alerts,
            "is_new_alert": False
        }

    # 2. Retrieve VisionAnalysis
    analysis = db.query(VisionAnalysis).filter(VisionAnalysis.id == analysis_id).first()
    if not analysis:
        logger.warning(f"[Safety Agent] VisionAnalysis #{analysis_id} not found.")
        return {"safety_events": [], "alerts": [], "is_new_alert": False}

    target_project_id = project_id or analysis.project_id or 1
    if analysis.project_id != target_project_id:
        analysis.project_id = target_project_id
        db.commit()

    if zone or analysis.zone:
        effective_zone = zone or analysis.zone
    else:
        zone_defaults = {
            1: "Zone B - Scaffold Level 4",
            2: "Zone C - Underground Transit Tunnel",
            3: "Zone D - Harbour Marshalling Yard"
        }
        effective_zone = zone_defaults.get(target_project_id, "Zone B - Scaffold Level 4")

    summary = analysis.summary or {}
    persons = summary.get("persons") or []
    violations_summary = summary.get("violations") or []
    detections = analysis.detections or []
    evidence = analysis.annotated_path or analysis.original_path

    created_events: List[SafetyEvent] = []
    created_alerts: List[Alert] = []

    # 3. Process detections per localized worker
    if persons:
        for p in persons:
            person_id = p.get("id", 1)
            worker_id = f"W-CAM-{person_id:03d}"
            p_violations = p.get("violations") or []
            p_bbox = p.get("bbox")

            for v_str in p_violations:
                cat, risk = map_vision_violation_to_standard(v_str)
                # Find matching detection confidence if available
                best_conf = None
                for d in detections:
                    if d.get("kind") == "ppe_missing":
                        best_conf = max(best_conf or 0.0, float(d.get("confidence", 0.0)))
                res = register_and_process_safety_violation(
                    db=db,
                    project_id=target_project_id,
                    worker_id=worker_id,
                    zone=effective_zone,
                    violation_category=cat,
                    risk_level=risk,
                    evidence_ref=evidence,
                    source="camera_vision",
                    timestamp=analysis.uploaded_at or analysis.created_at,
                    vision_analysis_id=analysis.id,
                    analysis_session_id=analysis.analysis_session_id,
                    bounding_box=p_bbox,
                    confidence=best_conf
                )
                if res["event"] not in created_events:
                    created_events.append(res["event"])
                if res.get("alert") and res["alert"] not in created_alerts:
                    created_alerts.append(res["alert"])

    elif violations_summary:
        worker_counter = 1
        for item in violations_summary:
            v_type = item.get("type", "")
            v_count = item.get("count", 1)
            cat, risk = map_vision_violation_to_standard(v_type)
            for _ in range(v_count):
                w_id = f"W-CAM-{worker_counter:03d}"
                res = register_and_process_safety_violation(
                    db=db,
                    project_id=target_project_id,
                    worker_id=w_id,
                    zone=effective_zone,
                    violation_category=cat,
                    risk_level=risk,
                    evidence_ref=evidence,
                    source="camera_vision",
                    timestamp=analysis.uploaded_at or analysis.created_at,
                    vision_analysis_id=analysis.id,
                    analysis_session_id=analysis.analysis_session_id
                )
                if res["event"] not in created_events:
                    created_events.append(res["event"])
                if res.get("alert") and res["alert"] not in created_alerts:
                    created_alerts.append(res["alert"])
                worker_counter += 1

    # 4. Also check pedestrian-vehicle proximity from detections
    from app.services.vision import PERSON_KEYWORDS, VEHICLE_KEYWORDS, boxes_are_near_or_overlapping
    det_persons = [d for d in detections if d.get("kind") == "person" or d.get("class_name", "").lower() in PERSON_KEYWORDS]
    det_vehicles = [d for d in detections if d.get("kind") == "vehicle" or any(v in d.get("class_name", "").lower() for v in VEHICLE_KEYWORDS)]
    for idx, dp in enumerate(det_persons, 1):
        p_box = dp.get("bbox") or dp.get("box", [0, 0, 0, 0])
        for dv in det_vehicles:
            v_box = dv.get("bbox") or dv.get("box", [0, 0, 0, 0])
            if boxes_are_near_or_overlapping(p_box, v_box):
                res = register_and_process_safety_violation(
                    db=db,
                    project_id=target_project_id,
                    worker_id=f"W-CAM-{idx:03d}",
                    zone=effective_zone,
                    violation_category="Pedestrian-vehicle proximity risk",
                    risk_level="High",
                    evidence_ref=evidence,
                    source="camera_vision",
                    timestamp=analysis.uploaded_at or analysis.created_at,
                    vision_analysis_id=analysis.id,
                    analysis_session_id=analysis.analysis_session_id,
                    bounding_box=p_box,
                    confidence=float(dp.get("confidence", 0.0))
                )
                if res["event"] not in created_events:
                    created_events.append(res["event"])
                if res.get("alert") and res["alert"] not in created_alerts:
                    created_alerts.append(res["alert"])
                break

    return {
        "safety_events": created_events,
        "alerts": created_alerts,
        "is_new_alert": len(created_alerts) > 0
    }


def sync_all_existing_vision_analyses(db: Session) -> Dict[str, Any]:
    """
    Purges legacy mock/simulation events and non-violation compliant rows from safety_events,
    backfills event_fingerprint / active_dedup_key on existing rows, and processes all stored VisionAnalysis records.
    """
    logger.info("[Safety Agent] Cleaning legacy mock and non-violation rows...")
    db.query(SafetyEvent).filter(SafetyEvent.source == "sample_simulation").delete()
    db.query(SafetyEvent).filter(SafetyEvent.violation_category == "Mandatory PPE Compliant").delete()

    sample_dedup_keys = [
        "p_1__w_W-104__cat_missing_safety_helmet__z_zone_b_-_scaffold_level_4",
        "p_1__w_W-112__cat_working_without_fall_protection__z_zone_e_-_rooftop_operations",
        "p_1__w_W-205__cat_missing_safety_vest__z_zone_c_-_ground_transit_corridor",
        "p_1__w_W-310__cat_missing_required_ppe__z_zone_a_-_excavation_pit"
    ]
    for key in sample_dedup_keys:
        db.query(Alert).filter(Alert.dedup_key == key).delete()
    db.commit()

    # Backfill fingerprints on any pre-existing safety events
    existing_events = db.query(SafetyEvent).all()
    seen_active_keys = set()
    for ev in existing_events:
        fp = compute_event_fingerprint(ev.project_id, ev.worker_id, ev.violation_category, ev.zone)
        ev.event_fingerprint = fp
        if ev.event_status != "resolved":
            if fp not in seen_active_keys:
                ev.active_dedup_key = fp
                seen_active_keys.add(fp)
            else:
                ev.active_dedup_key = None
        else:
            ev.active_dedup_key = None
    db.commit()

    analyses = db.query(VisionAnalysis).order_by(VisionAnalysis.id.asc()).all()
    total_analyses = len(analyses)
    total_events_created = 0
    total_alerts_created = 0

    for an in analyses:
        res = process_vision_analysis_events(db, an.id)
        total_events_created += len(res.get("safety_events", []))
        total_alerts_created += len(res.get("alerts", []))

    return {
        "total_analyses": total_analyses,
        "events_created": total_events_created,
        "alerts_created": total_alerts_created
    }
