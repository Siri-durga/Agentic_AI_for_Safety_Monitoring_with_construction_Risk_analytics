import logging
from datetime import datetime, timedelta
from typing import Optional, Tuple
from sqlalchemy.orm import Session
from app.models import Alert, SafetyEvent, EventHistory

logger = logging.getLogger("alert_service")

ALERT_COOLDOWN_MINUTES = 30


def generate_dedup_key(project_id: int, worker_id: str, violation_category: str, zone: str) -> str:
    """Computes a stable deduplication key for an unresolved safety incident."""
    clean_w = (worker_id or "unknown").strip().upper()
    clean_cat = (violation_category or "general").strip().lower().replace(" ", "_")
    clean_zone = (zone or "site").strip().lower().replace(" ", "_")
    return f"p_{project_id}__w_{clean_w}__cat_{clean_cat}__z_{clean_zone}"


def process_alert_for_event(
    db: Session,
    safety_event: SafetyEvent,
    recommended_action: Optional[str] = None,
    assigned_officer: str = "Safety Officer Sarah Jenkins"
) -> Tuple[Optional[Alert], bool]:
    """
    Evaluates whether an alert should be created or updated for a safety event.
    Enforces duplicate prevention:
    - If an unresolved alert exists for the incident key (Open or Acknowledged):
      Updates the existing alert (repeat_count += 1, updated_at, latest message).
      Does NOT dispatch a duplicate notification.
    - If no unresolved alert exists (or prior was Resolved):
      Creates a new alert with status "Open", repeat_count = 1, and dispatches in-app notification.
    Returns:
      (alert, is_new_alert: bool)
    """
    dedup_key = generate_dedup_key(
        safety_event.project_id,
        safety_event.worker_id,
        safety_event.violation_category,
        safety_event.zone
    )

    existing_alert = db.query(Alert).filter(
        Alert.dedup_key == dedup_key,
        Alert.status.in_(["Open", "Acknowledged"])
    ).order_by(Alert.created_at.desc()).first()

    now = datetime.utcnow()

    if existing_alert:
        existing_alert.repeat_count += 1
        existing_alert.updated_at = now
        if safety_event.vision_analysis_id and not existing_alert.vision_analysis_id:
            existing_alert.vision_analysis_id = safety_event.vision_analysis_id
        existing_alert.message = (
            f"Repeated violation: {safety_event.violation_category} detected for worker "
            f"{safety_event.worker_id} in {safety_event.zone} (logged {existing_alert.repeat_count} times)."
        )
        if recommended_action:
            existing_alert.recommended_action = recommended_action

        safety_event.alert_id = existing_alert.id
        safety_event.event_status = "alert_generated"
        db.commit()
        db.refresh(existing_alert)

        logger.info(
            f"[Alert Deduplication] Updated existing alert #{existing_alert.id} "
            f"for worker {safety_event.worker_id} (repeat_count={existing_alert.repeat_count}). "
            f"Duplicate notification suppressed."
        )
        return existing_alert, False

    level_map = {
        "High": "critical",
        "Medium": "warning",
        "Low": "info"
    }
    alert_level = level_map.get(safety_event.risk_level, "warning")

    new_alert = Alert(
        project_id=safety_event.project_id,
        vision_analysis_id=safety_event.vision_analysis_id,
        worker_id=safety_event.worker_id,
        zone=safety_event.zone,
        violation_category=safety_event.violation_category,
        risk_level=safety_event.risk_level,
        status="Open",
        dedup_key=dedup_key,
        repeat_count=1,
        message=(
            f"{safety_event.violation_category} detected for worker "
            f"{safety_event.worker_id} in {safety_event.zone}."
        ),
        recommended_action=recommended_action or (
            f"Dispatch safety supervisor to {safety_event.zone} for worker {safety_event.worker_id}."
        ),
        assigned_officer=assigned_officer,
        level=alert_level,
        is_read=False,
        notification_channel="in_app",
        notification_sent=True,
        created_at=now,
        updated_at=now
    )

    db.add(new_alert)
    db.flush()

    safety_event.alert_id = new_alert.id
    safety_event.event_status = "alert_generated"
    db.commit()
    db.refresh(new_alert)

    _dispatch_notification(new_alert)
    return new_alert, True


def _dispatch_notification(alert: Alert) -> None:
    """Dispatches notification via active channels."""
    logger.info(
        f"[Safety Notification] DISPATCHED: Alert #{alert.id} | Level={alert.risk_level.upper()} | "
        f"Worker={alert.worker_id} | Zone={alert.zone} | Recipient='{alert.assigned_officer}'"
    )


def acknowledge_alert(
    db: Session,
    alert_id: int,
    officer_name: str = "Safety Officer",
    actor_user_id: Optional[int] = None
) -> Alert:
    """Transitions an alert from Open to Acknowledged and records event audit history."""
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise ValueError(f"Alert with ID {alert_id} not found.")

    now = datetime.utcnow()
    alert.status = "Acknowledged"
    alert.acknowledged_at = now
    alert.acknowledged_by = officer_name
    alert.updated_at = now

    for event in alert.safety_events:
        db.add(EventHistory(
            safety_event_id=event.id,
            actor_user_id=actor_user_id,
            actor_name=officer_name,
            action="acknowledged",
            previous_status=event.event_status,
            new_status=event.event_status,
            notes=f"Alert #{alert.id} acknowledged by {officer_name}."
        ))

    db.commit()
    db.refresh(alert)
    return alert


def resolve_alert(
    db: Session,
    alert_id: int,
    officer_name: str = "Safety Officer",
    resolution_notes: Optional[str] = None,
    actor_user_id: Optional[int] = None
) -> Alert:
    """Resolves an alert and linked safety events, clearing active_dedup_key so future incidents can be logged."""
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise ValueError(f"Alert with ID {alert_id} not found.")

    now = datetime.utcnow()
    notes_text = resolution_notes or "Violation addressed on-site; corrective measure confirmed."
    alert.status = "Resolved"
    alert.resolved_at = now
    alert.resolved_by = officer_name
    alert.resolution_notes = notes_text
    alert.is_read = True
    alert.updated_at = now

    for event in alert.safety_events:
        prev_status = event.event_status
        event.event_status = "resolved"
        event.active_dedup_key = None  # Frees uniqueness constraint for genuinely new occurrences
        event.resolved_at = now
        event.resolved_by = officer_name
        event.resolution_notes = notes_text
        db.add(EventHistory(
            safety_event_id=event.id,
            actor_user_id=actor_user_id,
            actor_name=officer_name,
            action="resolved",
            previous_status=prev_status,
            new_status="resolved",
            notes=notes_text
        ))

    db.commit()
    db.refresh(alert)
    return alert
