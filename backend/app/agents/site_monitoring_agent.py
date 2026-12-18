from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from app.models import Project, SiteObservation, VisionAnalysis, AgentFinding, SafetyEvent
from app.agents.base import save_agent_finding, get_latest_vision_analysis
from app.services.vision import PERSON_KEYWORDS, VEHICLE_KEYWORDS, boxes_are_near_or_overlapping
from app.services.rules import evaluate_observation_rules


def run_site_monitoring_agent(
    db: Session,
    project_id: int,
    vision_analysis_id: Optional[int],
    agent_run_id: int
) -> Dict[str, Any]:
    """
    AGENT 1: SITE MONITORING AGENT
    Analyzes uploaded site image detections, bounding boxes, configured zones,
    pedestrian-vehicle proximity, and compares with prior observations/images for the project.
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    analysis = get_latest_vision_analysis(db, project_id, vision_analysis_id)
    latest_obs = db.query(SiteObservation).filter(
        SiteObservation.project_id == project_id
    ).order_by(SiteObservation.observed_at.desc()).first()

    prev_analyses = db.query(VisionAnalysis).filter(
        VisionAnalysis.project_id == project_id,
        VisionAnalysis.id != (analysis.id if analysis else -1)
    ).order_by(VisionAnalysis.created_at.desc()).limit(5).all()

    detections = (analysis.detections or []) if analysis else []
    summary_data = (analysis.summary or {}) if analysis else {}
    persons = summary_data.get("persons") or []
    general_objects = summary_data.get("general_objects") or []
    all_objects = detections + general_objects

    active_zone = (analysis.zone if analysis and analysis.zone else None) or (
        (project.zones[0] if project.zones else None) or "General Site Area"
    )
    configured_zones = project.zones or []
    zone_is_hazardous = any(
        kw in active_zone.lower()
        for kw in ["scaffold", "height", "roof", "trench", "excavation", "crane", "tunnel", "shaft", "marshalling"]
    )

    # Categorize detected objects
    object_counts: Dict[str, int] = {}
    vehicles = []
    person_boxes = []
    equipment_items = []
    ppe_missing_items = []
    ppe_worn_items = []

    for det in all_objects:
        cname = det.get("class_name", "unknown")
        kind = det.get("kind", "other")
        conf = float(det.get("confidence", 0.0))
        bbox = det.get("bbox") or det.get("box") or []
        object_counts[cname] = object_counts.get(cname, 0) + 1

        low = cname.lower()
        if kind == "person" or low in PERSON_KEYWORDS:
            person_boxes.append({"bbox": bbox, "confidence": conf, "class_name": cname})
        elif kind == "vehicle" or any(v in low for v in VEHICLE_KEYWORDS):
            vehicles.append({"bbox": bbox, "confidence": conf, "class_name": cname})
        elif kind == "ppe_missing":
            ppe_missing_items.append({"bbox": bbox, "confidence": conf, "class_name": cname})
        elif kind == "ppe_worn":
            ppe_worn_items.append({"bbox": bbox, "confidence": conf, "class_name": cname})
        if any(eq in low for eq in ["ladder", "scaffold", "excavator", "crane", "loader", "machinery", "cone"]):
            equipment_items.append({"bbox": bbox, "confidence": conf, "class_name": cname})

    # Detect pedestrian-vehicle proximity risks
    proximity_conflicts = []
    for idx, p in enumerate(person_boxes, 1):
        for v in vehicles:
            if p["bbox"] and v["bbox"] and boxes_are_near_or_overlapping(p["bbox"], v["bbox"]):
                proximity_conflicts.append({
                    "worker_ref": f"W-CAM-{idx:03d}",
                    "vehicle": v["class_name"],
                    "worker_bbox": p["bbox"],
                    "vehicle_bbox": v["bbox"],
                    "confidence": round(min(p["confidence"], v["confidence"]), 3)
                })

    identified_hazards = []
    recommended_actions = []

    # Idempotency check: clear previous findings for same agent_run_id only (each run records its own traceable findings)
    if ppe_missing_items:
        for item in ppe_missing_items:
            title = f"Visual Detection: {item['class_name']}"
            identified_hazards.append({
                "title": title,
                "category": "PPE",
                "severity": "High" if "hardhat" in item["class_name"].lower() or "helmet" in item["class_name"].lower() else "Medium",
                "confidence": item["confidence"],
                "bbox": item["bbox"],
                "zone": active_zone,
            })
            save_agent_finding(
                db=db,
                agent_run_id=agent_run_id,
                agent_name="site_monitoring",
                project_id=project_id,
                vision_analysis_id=analysis.id if analysis else None,
                finding_type="visual_ppe_violation",
                title=title,
                severity="High" if "hardhat" in item["class_name"].lower() or "helmet" in item["class_name"].lower() else "Medium",
                confidence=item["confidence"],
                bbox=item["bbox"],
                summary=f"Detected {item['class_name']} in {active_zone} (conf {item['confidence']:.2f}).",
                details={"zone": active_zone, "evidence": analysis.annotated_path or analysis.original_path if analysis else None}
            )
        recommended_actions.append("Stop non-compliant task activity and issue missing PPE before resuming work.")

    if proximity_conflicts:
        for conflict in proximity_conflicts:
            title = f"Pedestrian-vehicle proximity risk near {conflict['vehicle']}"
            identified_hazards.append({
                "title": title,
                "category": "Equipment",
                "severity": "High",
                "confidence": conflict["confidence"],
                "bbox": conflict["worker_bbox"],
                "zone": active_zone,
            })
            save_agent_finding(
                db=db,
                agent_run_id=agent_run_id,
                agent_name="site_monitoring",
                project_id=project_id,
                vision_analysis_id=analysis.id if analysis else None,
                finding_type="proximity_risk",
                title=title,
                severity="High",
                confidence=conflict["confidence"],
                bbox=conflict["worker_bbox"],
                summary=f"{conflict['worker_ref']} located within proximity threshold of {conflict['vehicle']} in {active_zone}.",
                details=conflict
            )
        recommended_actions.append("Establish physical barricades or spotter supervision between workers and mobile vehicles.")

    # Environmental & site observation check (only logged as image-session findings when running without an uploaded image;
    # when an image IS present, telemetry is included separately in telemetry_context so image findings remain strictly image-scoped)
    obs_hazards = []
    telemetry_context = None
    if latest_obs:
        obs_hazards = evaluate_observation_rules(latest_obs, set())
        telemetry_context = {
            "observation_id": latest_obs.id,
            "weather": latest_obs.weather,
            "wind_speed_kmh": latest_obs.wind_speed_kmh,
            "temperature_c": latest_obs.temperature_c,
            "scaffold_inspection_status": latest_obs.scaffold_inspection_status,
            "telemetry_alerts": [oh["title"] for oh in obs_hazards],
        }
        if analysis is None:
            for oh in obs_hazards:
                identified_hazards.append({
                    "title": oh["title"],
                    "category": oh["category"],
                    "severity": "High" if oh["severity"] >= 4 else "Medium",
                    "confidence": 1.0,
                    "bbox": None,
                    "zone": active_zone,
                })
                save_agent_finding(
                    db=db,
                    agent_run_id=agent_run_id,
                    agent_name="site_monitoring",
                    project_id=project_id,
                    vision_analysis_id=None,
                    finding_type="site_observation_condition",
                    title=oh["title"],
                    severity="High" if oh["severity"] >= 4 else "Medium",
                    confidence=1.0,
                    summary=oh["description"],
                    details={"observation_id": latest_obs.id, "weather": latest_obs.weather, "wind_speed_kmh": latest_obs.wind_speed_kmh}
                )
                if oh.get("recommendation"):
                    recommended_actions.append(oh["recommendation"])

    # Historical comparison with previous image analyses on same project
    comparison_note = "No prior site image analyses available for historical comparison."
    if prev_analyses:
        prev_latest = prev_analyses[0]
        prev_missing = (prev_latest.summary or {}).get("ppe_missing_count", 0)
        curr_missing = len(ppe_missing_items)
        if curr_missing > prev_missing:
            comparison_note = f"PPE violations increased from {prev_missing} (Analysis #{prev_latest.id}) to {curr_missing} in current evidence."
        elif curr_missing < prev_missing:
            comparison_note = f"PPE compliance improved: missing items dropped from {prev_missing} (Analysis #{prev_latest.id}) to {curr_missing}."
        else:
            comparison_note = f"PPE missing item count ({curr_missing}) is unchanged compared to prior Analysis #{prev_latest.id}."

    workers_detected = len(persons) if persons else len(person_boxes)
    if analysis:
        site_condition_summary = (
            f"Site image #{analysis.id} ({active_zone}) shows {workers_detected} worker(s), "
            f"{len(vehicles)} vehicle/machinery unit(s), {len(ppe_worn_items)} worn PPE item(s), "
            f"and {len(ppe_missing_items)} missing PPE indicator(s)."
        )
    elif latest_obs:
        site_condition_summary = (
            f"No image uploaded yet; evaluated latest site telemetry ({latest_obs.weather}, "
            f"wind {latest_obs.wind_speed_kmh} km/h, {latest_obs.workers_on_site} workers)."
        )
    else:
        site_condition_summary = "No site image or observation data available for this project."

    if not identified_hazards and analysis:
        save_agent_finding(
            db=db,
            agent_run_id=agent_run_id,
            agent_name="site_monitoring",
            project_id=project_id,
            vision_analysis_id=analysis.id,
            finding_type="site_condition_observation",
            title="Site Monitoring Scene Summary",
            severity="Low",
            confidence=1.0,
            summary=site_condition_summary,
            details={"object_counts": object_counts, "zone": active_zone, "comparison": comparison_note}
        )

    db.commit()

    return {
        "summary": site_condition_summary,
        "vision_analysis_id": analysis.id if analysis else None,
        "image_uid": analysis.image_uid if analysis else None,
        "analysis_session_id": analysis.analysis_session_id if analysis else None,
        "zone_info": {
            "active_zone": active_zone,
            "is_hazardous_zone": zone_is_hazardous,
            "configured_zones": configured_zones,
        },
        "detected_objects": object_counts,
        "workers_detected": workers_detected,
        "vehicles_detected": len(vehicles),
        "equipment_detected": [e["class_name"] for e in equipment_items],
        "proximity_conflicts": proximity_conflicts,
        "identified_hazards": identified_hazards,
        "hazards_found": len(identified_hazards),
        "findings_count": len(identified_hazards) or (1 if analysis else 0),
        "historical_comparison": comparison_note,
        "telemetry_context": telemetry_context,
        "evidence_refs": {
            "original_image": analysis.original_path if analysis else None,
            "annotated_image": analysis.annotated_path if analysis else None,
            "observation_id": latest_obs.id if latest_obs else None,
        },
        "recommended_actions": list(dict.fromkeys(recommended_actions)) or [
            "Continue routine site monitoring and log daily field observations."
        ],
    }
