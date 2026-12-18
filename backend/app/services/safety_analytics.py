from datetime import datetime
from typing import Dict, Any, List, Optional
from collections import Counter, defaultdict
from sqlalchemy.orm import Session
from sqlalchemy import func, desc

from app.models import SafetyEvent, Alert, VisionAnalysis

def compute_worker_safety_analytics(
    db: Session,
    project_id: Optional[int] = None,
    zone: Optional[str] = None,
    risk_level: Optional[str] = None,
    violation_category: Optional[str] = None,
    worker_id: Optional[str] = None,
    alert_status: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None
) -> Dict[str, Any]:
    """
    Computes complete, 100% dynamic worker safety analytics from stored database records.
    Filters out legacy mock/simulation events and ensures all metrics reflect actual AI Vision detections.
    Supports filtering across all dimensions.
    """
    # 0. Count Total Completed AI Vision Analyses
    vision_q = db.query(VisionAnalysis)
    if project_id is not None:
        vision_q = vision_q.filter(VisionAnalysis.project_id == project_id)
    total_vision_analyses = vision_q.count()

    # 1. Base query for Safety Events (strictly real events, excluding legacy simulation)
    events_q = db.query(SafetyEvent).filter(SafetyEvent.source != "sample_simulation")
    if project_id is not None:
        events_q = events_q.filter(SafetyEvent.project_id == project_id)
    if zone:
        events_q = events_q.filter(SafetyEvent.zone == zone)
    if risk_level:
        events_q = events_q.filter(SafetyEvent.risk_level == risk_level)
    if violation_category:
        events_q = events_q.filter(SafetyEvent.violation_category == violation_category)
    if worker_id:
        events_q = events_q.filter(SafetyEvent.worker_id == worker_id)
    if start_date:
        events_q = events_q.filter(SafetyEvent.timestamp >= start_date)
    if end_date:
        events_q = events_q.filter(SafetyEvent.timestamp <= end_date)

    events = events_q.all()

    # 2. Base query for Alerts
    alerts_q = db.query(Alert)
    if project_id is not None:
        alerts_q = alerts_q.filter(Alert.project_id == project_id)
    if zone:
        alerts_q = alerts_q.filter(Alert.zone == zone)
    if risk_level:
        alerts_q = alerts_q.filter(Alert.risk_level == risk_level)
    if violation_category:
        alerts_q = alerts_q.filter(Alert.violation_category == violation_category)
    if worker_id:
        alerts_q = alerts_q.filter(Alert.worker_id == worker_id)
    if alert_status and alert_status != "all":
        alerts_q = alerts_q.filter(Alert.status == alert_status)
    if start_date:
        alerts_q = alerts_q.filter(Alert.created_at >= start_date)
    if end_date:
        alerts_q = alerts_q.filter(Alert.created_at <= end_date)

    alerts = alerts_q.all()

    # 3. OVERALL SAFETY KPIS
    actual_violations = [e for e in events if "compliant" not in e.violation_category.lower()]
    total_violations = len(actual_violations)
    unique_workers = len({e.worker_id for e in events})
    high_risk_count = sum(1 for e in events if e.risk_level == "High")
    medium_risk_count = sum(1 for e in events if e.risk_level == "Medium")
    low_risk_count = sum(1 for e in events if e.risk_level == "Low")

    open_alerts_count = sum(1 for a in alerts if a.status == "Open")
    acknowledged_alerts_count = sum(1 for a in alerts if a.status == "Acknowledged")
    resolved_alerts_count = sum(1 for a in alerts if a.status == "Resolved")

    # Worker repeat count aggregation
    worker_event_map = defaultdict(list)
    for e in actual_violations:
        worker_event_map[e.worker_id].append(e)

    repeat_worker_ids = {w for w, evs in worker_event_map.items() if len(evs) > 1}
    total_repeat_workers = len(repeat_worker_ids)

    # 4. VIOLATION ANALYSIS
    category_counter = Counter(e.violation_category for e in actual_violations)
    category_risk_map = defaultdict(lambda: {"High": 0, "Medium": 0, "Low": 0})
    for e in actual_violations:
        category_risk_map[e.violation_category][e.risk_level] += 1

    violations_by_category = []
    for cat, count in category_counter.most_common():
        pct = round((count / total_violations * 100), 1) if total_violations > 0 else 0.0
        violations_by_category.append({
            "category": cat,
            "count": count,
            "share_pct": pct,
            "high_risk": category_risk_map[cat]["High"],
            "medium_risk": category_risk_map[cat]["Medium"],
            "low_risk": category_risk_map[cat]["Low"],
        })

    most_frequent_violation = violations_by_category[0]["category"] if violations_by_category else "None"

    # Worker frequency ranking
    most_affected_workers = []
    for w_id, ev_list in sorted(worker_event_map.items(), key=lambda item: len(item[1]), reverse=True)[:10]:
        h_count = sum(1 for e in ev_list if e.risk_level == "High")
        m_count = sum(1 for e in ev_list if e.risk_level == "Medium")
        l_count = sum(1 for e in ev_list if e.risk_level == "Low")
        zones_visited = Counter(e.zone for e in ev_list)
        primary_zone = zones_visited.most_common(1)[0][0] if zones_visited else "N/A"
        cats = sorted(list({e.violation_category for e in ev_list}))
        last_dt = max(e.timestamp for e in ev_list).isoformat() if ev_list else ""

        most_affected_workers.append({
            "worker_id": w_id,
            "violation_count": len(ev_list),
            "high_risk": h_count,
            "medium_risk": m_count,
            "low_risk": l_count,
            "primary_zone": primary_zone,
            "categories": cats,
            "last_violation": last_dt,
            "is_repeat_offender": len(ev_list) > 1
        })

    repeat_violators_list = [w for w in most_affected_workers if w["is_repeat_offender"]]

    risk_distribution = {
        "High": high_risk_count,
        "Medium": medium_risk_count,
        "Low": low_risk_count
    }

    # 5. CONSTRUCTION ZONE ANALYSIS
    zone_event_map = defaultdict(list)
    for e in events:
        zone_event_map[e.zone].append(e)

    violations_by_zone = []
    for z_name, z_events in sorted(zone_event_map.items(), key=lambda item: len(item[1]), reverse=True):
        z_high = sum(1 for e in z_events if e.risk_level == "High")
        z_med = sum(1 for e in z_events if e.risk_level == "Medium")
        z_low = sum(1 for e in z_events if e.risk_level == "Low")
        z_cats = Counter(e.violation_category for e in z_events)
        top_cat = z_cats.most_common(1)[0][0] if z_cats else "None"

        violations_by_zone.append({
            "zone": z_name,
            "total_violations": len(z_events),
            "high_risk": z_high,
            "medium_risk": z_med,
            "low_risk": z_low,
            "most_common_violation": top_cat,
            "worker_count": len({e.worker_id for e in z_events})
        })

    highest_violation_zone = violations_by_zone[0]["zone"] if violations_by_zone else "None"
    highest_zone_count = violations_by_zone[0]["total_violations"] if violations_by_zone else 0

    # 6. ALERT ANALYTICS
    total_alerts = len(alerts)
    resolution_rate = round((resolved_alerts_count / total_alerts * 100), 1) if total_alerts > 0 else 0.0

    alerts_by_risk = {
        "High": sum(1 for a in alerts if a.risk_level == "High"),
        "Medium": sum(1 for a in alerts if a.risk_level == "Medium"),
        "Low": sum(1 for a in alerts if a.risk_level == "Low")
    }

    zone_alert_counter = Counter(a.zone for a in alerts if a.zone)
    alerts_by_zone = [{"zone": z, "count": c} for z, c in zone_alert_counter.most_common()]

    # Time period aggregation (daily counts for charts)
    daily_counter = Counter(e.timestamp.strftime("%Y-%m-%d") for e in events)
    trend_data = [
        {"date": d, "violations": c} for d, c in sorted(daily_counter.items())
    ]

    # 7. NO-ALERT CATEGORY ANALYSIS
    no_alert_events = [
        {
            "event_id": e.id,
            "worker_id": e.worker_id,
            "zone": e.zone,
            "violation_category": e.violation_category,
            "risk_level": e.risk_level,
            "timestamp": e.timestamp.isoformat(),
            "decision_reason": e.decision_reason or "Low-risk single occurrence logged for trend monitoring."
        }
        for e in events if not e.alert_required or e.event_status == "no_alert"
    ]

    # Available filter options to populate UI dropdowns dynamically
    all_stored_zones = sorted(list({e.zone for e in db.query(SafetyEvent.zone).distinct() if e.zone}))
    all_stored_categories = sorted(list({e.violation_category for e in db.query(SafetyEvent.violation_category).distinct() if e.violation_category}))
    all_stored_workers = sorted(list({e.worker_id for e in db.query(SafetyEvent.worker_id).distinct() if e.worker_id}))

    return {
        "kpis": {
            "total_vision_analyses": total_vision_analyses,
            "total_violations": total_violations,
            "unique_workers": unique_workers,
            "high_risk_count": high_risk_count,
            "medium_risk_count": medium_risk_count,
            "low_risk_count": low_risk_count,
            "open_alerts": open_alerts_count,
            "acknowledged_alerts": acknowledged_alerts_count,
            "resolved_alerts": resolved_alerts_count,
            "repeat_workers_count": total_repeat_workers
        },
        "violation_analysis": {
            "most_frequent_violation": most_frequent_violation,
            "by_category": violations_by_category,
            "most_affected_workers": most_affected_workers,
            "repeat_violators": repeat_violators_list,
            "risk_distribution": risk_distribution
        },
        "zone_analysis": {
            "highest_violation_zone": highest_violation_zone,
            "highest_zone_count": highest_zone_count,
            "by_zone": violations_by_zone
        },
        "alert_analytics": {
            "total_alerts": total_alerts,
            "open": open_alerts_count,
            "acknowledged": acknowledged_alerts_count,
            "resolved": resolved_alerts_count,
            "resolution_rate_pct": resolution_rate,
            "by_risk": alerts_by_risk,
            "by_zone": alerts_by_zone
        },
        "trend_data": trend_data,
        "no_alert_events": no_alert_events[:50],  # display up to 50 evaluated no-alert records
        "filter_options": {
            "zones": all_stored_zones,
            "categories": all_stored_categories,
            "workers": all_stored_workers,
            "risk_levels": ["High", "Medium", "Low"],
            "alert_statuses": ["all", "Open", "Acknowledged", "Resolved"]
        }
    }
