from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from collections import Counter
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Project, Hazard, Incident, Alert, OshaBenchmark, User,
    VisionAnalysis, SafetyEvent, AgentRun, AgentFinding,
    ComplianceAssessment, InsuranceAssessment, Recommendation
)
from app.schemas import (
    DashboardSummary, HazardOut, AlertOut,
    CategoryHazardCount, RiskTrendPoint, HAZARD_CATEGORIES, to_utc_iso
)
from app.services.scoring import (
    calculate_project_risk_score,
    calculate_portfolio_risk_score
)
from app.agents.base import AGENT_REGISTRY
from app.deps import get_current_user, get_accessible_project_ids, verify_project_access

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


def _compute_real_compliance_rate(
    db: Session,
    project_ids: Optional[List[int]],
    vision_analysis_id: Optional[int] = None
) -> tuple[Optional[float], int]:
    """
    Computes compliance percentage strictly from assessable ComplianceAssessment records
    (excludes 'Unable to Verify'). When vision_analysis_id is supplied, scopes strictly to that image.
    """
    cq = db.query(ComplianceAssessment).filter(
        ComplianceAssessment.status != "Unable to Verify"
    )
    if vision_analysis_id is not None:
        cq = cq.filter(ComplianceAssessment.vision_analysis_id == vision_analysis_id)
    elif project_ids is not None:
        if not project_ids:
            return None, 0
        cq = cq.filter(ComplianceAssessment.project_id.in_(project_ids))

    assessable = cq.all()
    if assessable:
        compliant = sum(1 for c in assessable if c.status == "Compliant")
        return round((compliant / len(assessable)) * 100.0, 1), len(assessable)

    vq = db.query(VisionAnalysis)
    if vision_analysis_id is not None:
        vq = vq.filter(VisionAnalysis.id == vision_analysis_id)
    elif project_ids is not None:
        vq = vq.filter(VisionAnalysis.project_id.in_(project_ids))
    analyses = vq.order_by(VisionAnalysis.created_at.desc()).limit(25).all()
    total_worn = sum((a.summary or {}).get("ppe_worn_count", 0) for a in analyses)
    total_missing = sum((a.summary or {}).get("ppe_missing_count", 0) for a in analyses)
    total_items = total_worn + total_missing
    if total_items > 0:
        return round((total_worn / total_items) * 100.0, 1), total_items

    return None, 0


def _compute_real_risk_trend(db: Session, project_ids: Optional[List[int]], current_portfolio_score: int) -> List[RiskTrendPoint]:
    """Computes real 7-day risk trend from stored AgentRun scores & active hazards created up to each day."""
    today = datetime.utcnow().date()
    trend: List[RiskTrendPoint] = []

    rq = db.query(AgentRun).filter(AgentRun.status == "completed")
    hq = db.query(Hazard)
    if project_ids is not None:
        if project_ids:
            rq = rq.filter(AgentRun.project_id.in_(project_ids))
            hq = hq.filter(Hazard.project_id.in_(project_ids))
        else:
            for i in range(6, -1, -1):
                day = today - timedelta(days=i)
                trend.append(RiskTrendPoint(date=day.strftime("%b %d"), score=0))
            return trend

    runs = rq.all()
    hazards = hq.all()

    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        day_end = datetime.combine(day, datetime.max.time())

        if i == 0:
            trend.append(RiskTrendPoint(date=day.strftime("%b %d"), score=current_portfolio_score))
            continue

        day_runs = [r for r in runs if r.started_at.date() == day and r.risk_score > 0]
        if day_runs:
            avg_score = round(sum(r.risk_score for r in day_runs) / len(day_runs))
            trend.append(RiskTrendPoint(date=day.strftime("%b %d"), score=min(100, max(0, avg_score))))
        else:
            # Calculate actual score from hazards that existed on or before that day
            hazards_on_day = [h for h in hazards if h.created_at <= day_end and h.status != "Resolved"]
            score_val = calculate_project_risk_score(hazards_on_day)["score"] if hazards_on_day else 0
            trend.append(RiskTrendPoint(date=day.strftime("%b %d"), score=score_val))

    return trend


@router.get("/summary", response_model=DashboardSummary)
def get_dashboard_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    accessible_ids = get_accessible_project_ids(db, current_user)

    proj_q = db.query(Project)
    haz_q = db.query(Hazard)
    inc_q = db.query(Incident)
    alt_q = db.query(Alert)
    if accessible_ids is not None:
        if not accessible_ids:
            return DashboardSummary(
                active_projects=0, open_hazards=0, open_incidents=0,
                compliance_rate=None, compliance_assessable_count=0,
                portfolio_score=0, band="Low",
                severity_distribution={str(s): 0 for s in range(1, 6)},
                hazards_by_category=[CategoryHazardCount(category=c, count=0, osha_share_pct=0.0) for c in HAZARD_CATEGORIES],
                risk_trend=_compute_real_risk_trend(db, [], 0),
                priority_hazards=[], recent_alerts=[]
            )
        proj_q = proj_q.filter(Project.id.in_(accessible_ids))
        haz_q = haz_q.filter(Hazard.project_id.in_(accessible_ids))
        inc_q = inc_q.filter(Incident.project_id.in_(accessible_ids))
        alt_q = alt_q.filter(Alert.project_id.in_(accessible_ids))

    projects = proj_q.all()
    active_projects_count = len([p for p in projects if p.status.lower() == "active"]) or len(projects)

    all_hazards = haz_q.all()
    active_hazards = [h for h in all_hazards if h.status != "Resolved"]
    open_hazards_count = len(active_hazards)

    all_incidents = inc_q.all()
    open_incidents_count = len([i for i in all_incidents if i.status.lower() != "closed"])

    project_scores = [calculate_project_risk_score(p.hazards)["score"] for p in projects]
    portfolio_res = calculate_portfolio_risk_score(project_scores)
    portfolio_score = portfolio_res["score"]
    band = portfolio_res["band"]

    compliance_rate, assessable_count = _compute_real_compliance_rate(db, accessible_ids)

    sev_counts = Counter(h.severity for h in active_hazards)
    severity_distribution = {str(sev): sev_counts.get(sev, 0) for sev in range(1, 6)}

    osha_benchmarks = {b.category: b.share_pct for b in db.query(OshaBenchmark).all()}
    cat_counts = Counter(h.category for h in active_hazards)
    hazards_by_category = [
        CategoryHazardCount(
            category=cat,
            count=cat_counts.get(cat, 0),
            osha_share_pct=osha_benchmarks.get(cat, 0.0)
        )
        for cat in HAZARD_CATEGORIES
    ]

    risk_trend = _compute_real_risk_trend(db, accessible_ids, portfolio_score)

    sorted_hazards = sorted(active_hazards, key=lambda h: h.hazard_score, reverse=True)[:5]
    priority_hazards = [HazardOut.model_validate(h) for h in sorted_hazards]

    recent_alerts_db = alt_q.order_by(Alert.created_at.desc()).limit(5).all()
    recent_alerts = [AlertOut.model_validate(a) for a in recent_alerts_db]

    return DashboardSummary(
        active_projects=active_projects_count,
        open_hazards=open_hazards_count,
        open_incidents=open_incidents_count,
        compliance_rate=compliance_rate,
        compliance_assessable_count=assessable_count,
        portfolio_score=portfolio_score,
        band=band,
        severity_distribution=severity_distribution,
        hazards_by_category=hazards_by_category,
        risk_trend=risk_trend,
        priority_hazards=priority_hazards,
        recent_alerts=recent_alerts
    )


@router.get("/command-center")
def get_command_center_intelligence(
    project_id: Optional[int] = Query(None),
    vision_analysis_id: Optional[int] = Query(None),
    image_id: Optional[int] = Query(None),
    analysis_session_id: Optional[str] = Query(None),
    scope: Optional[str] = Query(None),
    event_severity: Optional[str] = Query(None),
    event_status: Optional[str] = Query(None),
    event_source: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Unified Multi-Agent Command Center endpoint integrating outputs from all 7 specialized agents.
    When an uploaded image or analysis session is selected (or active), isolates findings, risk,
    compliance, insurance, agent statuses, and events strictly to that single image session.
    When scope='overview' (or no image exists), returns a clearly labeled project historical overview.
    """
    requested_va_id = vision_analysis_id if vision_analysis_id is not None else image_id
    explicit_va = None
    if requested_va_id is not None:
        explicit_va = db.query(VisionAnalysis).filter(VisionAnalysis.id == requested_va_id).first()
        if not explicit_va:
            raise HTTPException(status_code=404, detail=f"Image #{requested_va_id} not found.")
        if explicit_va.project_id:
            verify_project_access(db, current_user, explicit_va.project_id, require_write=False)
        if project_id is not None and explicit_va.project_id != project_id:
            raise HTTPException(status_code=404, detail=f"Image #{requested_va_id} does not belong to Project #{project_id}.")
        project_id = explicit_va.project_id
    elif analysis_session_id:
        explicit_va = db.query(VisionAnalysis).filter(VisionAnalysis.analysis_session_id == analysis_session_id).first()
        if not explicit_va:
            raise HTTPException(status_code=404, detail=f"Session '{analysis_session_id}' not found.")
        if explicit_va.project_id:
            verify_project_access(db, current_user, explicit_va.project_id, require_write=False)
        if project_id is not None and explicit_va.project_id != project_id:
            raise HTTPException(status_code=404, detail=f"Session '{analysis_session_id}' does not belong to Project #{project_id}.")
        project_id = explicit_va.project_id

    accessible_ids = get_accessible_project_ids(db, current_user)
    if project_id is not None:
        verify_project_access(db, current_user, project_id, require_write=False)
        scope_ids = [project_id]
    else:
        scope_ids = accessible_ids  # None means Admin sees all

    proj_q = db.query(Project)
    haz_q = db.query(Hazard)
    ev_q = db.query(SafetyEvent).filter(SafetyEvent.source != "sample_simulation")
    vis_q = db.query(VisionAnalysis)
    comp_q = db.query(ComplianceAssessment)
    ins_q = db.query(InsuranceAssessment)
    rec_q = db.query(Recommendation)
    run_q = db.query(AgentRun)

    if scope_ids is not None:
        if not scope_ids:
            return {
                "view_scope": "project_overview",
                "site_intelligence": {
                    "projects_count": 0, "overall_risk_score": 0, "risk_band": "Low",
                    "compliance_score": None, "insurance_exposure": "Unavailable",
                    "total_hazards": 0, "open_events": 0, "resolved_events": 0,
                    "active_agents_completed": 0,
                },
                "latest_image_analysis": None,
                "selected_image_analysis": None,
                "available_images": [],
                "site_narrative": None,
                "agent_cards": [],
                "unified_events": []
            }
        proj_q = proj_q.filter(Project.id.in_(scope_ids))
        haz_q = haz_q.filter(Hazard.project_id.in_(scope_ids))
        ev_q = ev_q.filter(SafetyEvent.project_id.in_(scope_ids))
        vis_q = vis_q.filter(VisionAnalysis.project_id.in_(scope_ids))
        comp_q = comp_q.filter(ComplianceAssessment.project_id.in_(scope_ids))
        ins_q = ins_q.filter(InsuranceAssessment.project_id.in_(scope_ids))
        rec_q = rec_q.filter(Recommendation.project_id.in_(scope_ids))
        run_q = run_q.filter(AgentRun.project_id.in_(scope_ids))

    projects = proj_q.all()
    project_name_map = {p.id: p.name for p in projects}
    project_scores = [calculate_project_risk_score(p.hazards)["score"] for p in projects]
    portfolio = calculate_portfolio_risk_score(project_scores)

    all_images = vis_q.order_by(VisionAnalysis.uploaded_at.desc(), VisionAnalysis.created_at.desc()).limit(30).all()

    view_scope = "image_session"
    target_vis = explicit_va
    if target_vis is None:
        if scope == "overview":
            view_scope = "project_overview"
        elif all_images:
            target_vis = all_images[0]
        else:
            view_scope = "project_overview"

    # Historical project aggregates (always kept separately for transparent comparison)
    hist_active_hazards = [h for h in haz_q.all() if h.status != "Resolved"]
    hist_events = ev_q.order_by(SafetyEvent.timestamp.desc()).all()
    hist_compliance, _ = _compute_real_compliance_rate(db, scope_ids)

    level_rank = {"Low": 0, "Moderate": 1, "Elevated": 2, "Critical": 3}

    latest_image_payload = None
    site_narrative = None

    if target_vis is not None:
        # Strict image-session isolation
        vis_hazards = db.query(Hazard).filter(Hazard.vision_analysis_id == target_vis.id).all()
        vis_active_hazards = [h for h in vis_hazards if h.status != "Resolved"]
        img_risk_calc = calculate_project_risk_score(vis_hazards)

        vis_events = db.query(SafetyEvent).filter(
            SafetyEvent.vision_analysis_id == target_vis.id,
            SafetyEvent.source != "sample_simulation"
        ).order_by(SafetyEvent.timestamp.desc()).all()

        vis_comp = db.query(ComplianceAssessment).filter(
            ComplianceAssessment.vision_analysis_id == target_vis.id
        ).all()
        vis_ins = db.query(InsuranceAssessment).filter(
            InsuranceAssessment.vision_analysis_id == target_vis.id
        ).all()
        vis_recs = db.query(Recommendation).filter(
            Recommendation.vision_analysis_id == target_vis.id
        ).all()
        vis_runs = db.query(AgentRun).filter(
            AgentRun.vision_analysis_id == target_vis.id
        ).all()

        scoped_risk_score = img_risk_calc["score"]
        scoped_risk_band = img_risk_calc["band"]
        scoped_compliance, assessable_cnt = _compute_real_compliance_rate(db, scope_ids, vision_analysis_id=target_vis.id)
        highest_ins = (
            max(vis_ins, key=lambda x: level_rank.get(x.exposure_level, 0)).exposure_level
            if vis_ins else "Unavailable"
        )
        scoped_hazards = vis_active_hazards
        scoped_events = vis_events

        latest_image_payload = {
            "analysis_id": target_vis.id,
            "image_uid": target_vis.image_uid or f"IMG-{target_vis.id:05d}",
            "analysis_session_id": target_vis.analysis_session_id or f"SESSION-{target_vis.id:05d}",
            "project_id": target_vis.project_id,
            "project_name": project_name_map.get(target_vis.project_id, f"Project #{target_vis.project_id}"),
            "zone": target_vis.zone or "General Site",
            "original_url": target_vis.original_path,
            "annotated_url": target_vis.annotated_path,
            "image_hash": target_vis.image_hash,
            "orchestration_status": target_vis.orchestration_status,
            "uploaded_at": to_utc_iso(target_vis.uploaded_at or target_vis.created_at),
            "analysis_started_at": to_utc_iso(target_vis.analysis_started_at or target_vis.created_at),
            "analysis_completed_at": to_utc_iso(target_vis.analysis_completed_at),
            "created_at": to_utc_iso(target_vis.created_at),
            "summary": target_vis.summary,
            "detections_count": len(target_vis.detections or []),
        }

        sum_d = target_vis.summary or {}
        workers_det = sum_d.get("workers_detected", 0)
        missing_cnt = sum_d.get("ppe_missing_count", 0)
        worn_cnt = sum_d.get("ppe_worn_count", 0)
        violations_txt = ", ".join(f"{v['type']} ({v['count']}x)" for v in (sum_d.get("violations") or []))

        comp_issues = [c for c in vis_comp if c.status in ("Non-Compliant", "Potential Violation")]
        comp_unverified = [c for c in vis_comp if c.status == "Unable to Verify"]

        ins_summary = (
            ", ".join(f"{ia.exposure_category}: {ia.exposure_level}" for ia in vis_ins if ia.risk_indicators)
            if vis_ins else "Insurance assessment not yet run for this image."
        )
        if vis_ins and not any(ia.risk_indicators for ia in vis_ins):
            ins_summary = "Low exposure — no active loss indicators detected in this image."

        immediate_actions = [r.action_title for r in vis_recs[:4]]
        if not immediate_actions and sum_d.get("violations"):
            immediate_actions = ["Dispatch Safety Officer to verify missing PPE and resolve flagged detections."]

        site_narrative = {
            "what_was_detected": (
                f"Analyzed {latest_image_payload['image_uid']} (Session {latest_image_payload['analysis_session_id']}) "
                f"at {project_name_map.get(target_vis.project_id, 'Site')} ({target_vis.zone or 'Site Zone'}): "
                f"detected {workers_det} worker(s), {worn_cnt} worn PPE item(s), and {missing_cnt} missing PPE item(s)"
                + (f" [{violations_txt}]." if violations_txt else ".")
            ),
            "compliance_status": (
                f"{len(comp_issues)} requirement(s) flagged ({', '.join(c.requirement for c in comp_issues[:3])}); "
                f"{len(comp_unverified)} requirement(s) marked Unable to Verify from this camera angle."
                if vis_comp else "Safety Compliance Agent has not evaluated this image yet."
            ),
            "hazard_seriousness": (
                f"Image risk level is {sum_d.get('image_risk_level', 'Low')}; image session risk score is "
                f"{scoped_risk_score}/100 ({scoped_risk_band} band) with {len(vis_events)} safety event(s) linked."
            ),
            "potential_insurance_risks": ins_summary,
            "immediate_actions": immediate_actions,
            "completed_agents_count": len({r.agent_name for r in vis_runs if r.status == "completed" and r.agent_name != "central_orchestrator"}),
        }
    else:
        # Project-level historical overview (no specific image locked)
        scoped_risk_score = portfolio["score"]
        scoped_risk_band = portfolio["band"]
        scoped_compliance, assessable_cnt = _compute_real_compliance_rate(db, scope_ids)
        latest_ins = ins_q.order_by(InsuranceAssessment.created_at.desc()).limit(12).all()
        highest_ins = (
            max(latest_ins, key=lambda x: level_rank.get(x.exposure_level, 0)).exposure_level
            if latest_ins else "Unavailable"
        )
        scoped_hazards = hist_active_hazards
        scoped_events = hist_events

    open_events = [e for e in scoped_events if e.event_status != "resolved"]
    resolved_events = [e for e in scoped_events if e.event_status == "resolved"]

    # Build Agent Intelligence Cards strictly scoped to target_vis (or project overview if no image selected)
    agent_cards = []
    for agent_key, meta in AGENT_REGISTRY.items():
        r_q = run_q.filter(AgentRun.agent_name == agent_key)
        if target_vis is not None:
            r_q = r_q.filter(AgentRun.vision_analysis_id == target_vis.id)
        latest_run = r_q.order_by(AgentRun.started_at.desc()).first()
        findings_cnt = 0
        if latest_run:
            findings_cnt = db.query(AgentFinding).filter(AgentFinding.agent_run_id == latest_run.id).count()
        agent_cards.append({
            "agent_name": agent_key,
            "display_name": meta["display_name"],
            "description": meta["description"],
            "route": meta["route"],
            "status": latest_run.status if latest_run else "idle",
            "last_run_at": to_utc_iso(latest_run.started_at) if latest_run else None,
            "agent_started_at": to_utc_iso(latest_run.started_at) if latest_run else None,
            "agent_completed_at": to_utc_iso(latest_run.finished_at) if latest_run else None,
            "vision_analysis_id": target_vis.id if target_vis else (latest_run.vision_analysis_id if latest_run else None),
            "analysis_session_id": (target_vis.analysis_session_id if target_vis else (latest_run.analysis_session_id if latest_run else None)),
            "duration_ms": latest_run.duration_ms if latest_run else 0,
            "latest_summary": latest_run.summary if latest_run else "Not yet executed for this image session.",
            "related_events_count": latest_run.hazards_found if latest_run else 0,
            "findings_count": findings_cnt,
            "error_message": latest_run.error_message if latest_run else None,
        })

    # Unified Event Feed with filters
    filtered_events = scoped_events
    if event_severity:
        filtered_events = [e for e in filtered_events if e.risk_level.lower() == event_severity.lower()]
    if event_status:
        filtered_events = [e for e in filtered_events if e.event_status.lower() == event_status.lower()]
    if event_source:
        filtered_events = [e for e in filtered_events if e.source.lower() == event_source.lower()]

    unified_events = [
        {
            "id": e.id,
            "event_type": e.violation_category,
            "project_id": e.project_id,
            "project_name": project_name_map.get(e.project_id, f"Project #{e.project_id}"),
            "vision_analysis_id": e.vision_analysis_id,
            "analysis_session_id": e.analysis_session_id,
            "evidence_ref": e.evidence_ref,
            "zone": e.zone,
            "worker_id": e.worker_id,
            "severity": e.risk_level,
            "risk_level": e.risk_level,
            "source_agent": e.source,
            "repeat_count": e.repeat_count or 1,
            "timestamp": to_utc_iso(e.timestamp),
            "event_status": e.event_status,
        }
        for e in filtered_events[:50]
    ]

    available_images = [
        {
            "analysis_id": va.id,
            "image_uid": va.image_uid or f"IMG-{va.id:05d}",
            "analysis_session_id": va.analysis_session_id or f"SESSION-{va.id:05d}",
            "project_id": va.project_id,
            "project_name": project_name_map.get(va.project_id, f"Project #{va.project_id}"),
            "zone": va.zone or "General Site",
            "orchestration_status": va.orchestration_status,
            "uploaded_at": to_utc_iso(va.uploaded_at or va.created_at),
            "analysis_started_at": to_utc_iso(va.analysis_started_at or va.created_at),
            "analysis_completed_at": to_utc_iso(va.analysis_completed_at),
        }
        for va in all_images
    ]

    return {
        "view_scope": view_scope,
        "site_intelligence": {
            "projects_count": len(projects),
            "overall_risk_score": scoped_risk_score,
            "risk_band": scoped_risk_band,
            "compliance_score": scoped_compliance,
            "compliance_assessable_count": assessable_cnt,
            "insurance_exposure": highest_ins,
            "total_hazards": len(scoped_hazards),
            "open_events": len(open_events),
            "resolved_events": len(resolved_events),
            "active_agents_completed": sum(1 for c in agent_cards if c["status"] == "completed"),
        },
        "project_historical": {
            "portfolio_risk_score": portfolio["score"],
            "portfolio_risk_band": portfolio["band"],
            "historical_compliance_score": hist_compliance,
            "historical_total_hazards": len(hist_active_hazards),
            "historical_total_events": len(hist_events),
        },
        "selected_image_analysis": latest_image_payload,
        "latest_image_analysis": latest_image_payload,
        "available_images": available_images,
        "site_narrative": site_narrative,
        "agent_cards": agent_cards,
        "unified_events": unified_events,
    }
