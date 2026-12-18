from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker
from app.config import settings

connect_args = {}
db_url = settings.resolved_database_url
if db_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    db_url,
    connect_args=connect_args,
    pool_pre_ping=True
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _ensure_columns(inspector, table_name: str, columns_to_add: list):
    """Non-destructive idempotent column migration helper for SQLite and PostgreSQL."""
    if table_name not in inspector.get_table_names():
        return
    existing_cols = {col["name"] for col in inspector.get_columns(table_name)}
    with engine.begin() as conn:
        for col_name, col_type in columns_to_add:
            if col_name not in existing_cols:
                try:
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_type}"))
                except Exception:
                    pass


def migrate_db():
    """Ensure all required tables and columns exist across SQLite and PostgreSQL without losing data."""
    from app import models  # Register all models on Base.metadata
    Base.metadata.create_all(bind=engine)

    inspector = inspect(engine)

    _ensure_columns(inspector, "users", [
        ("is_active", "BOOLEAN DEFAULT 1"),
    ])

    _ensure_columns(inspector, "projects", [
        ("owner_id", "INTEGER"),
        ("zones", "JSON"),
    ])

    _ensure_columns(inspector, "hazards", [
        ("vision_analysis_id", "INTEGER"),
        ("analysis_session_id", "VARCHAR(64)"),
        ("zone", "VARCHAR(100)"),
    ])

    _ensure_columns(inspector, "incidents", [
        ("vision_analysis_id", "INTEGER"),
    ])

    _ensure_columns(inspector, "site_images", [
        ("image_hash", "VARCHAR(64)"),
    ])

    _ensure_columns(inspector, "vision_analyses", [
        ("image_uid", "VARCHAR(64)"),
        ("analysis_session_id", "VARCHAR(64)"),
        ("image_hash", "VARCHAR(64)"),
        ("image_metadata", "JSON"),
        ("zone", "VARCHAR(100)"),
        ("orchestration_status", "VARCHAR(50) DEFAULT 'pending'"),
        ("uploaded_by_user_id", "INTEGER"),
        ("uploaded_at", "TIMESTAMP"),
        ("analysis_started_at", "TIMESTAMP"),
        ("analysis_completed_at", "TIMESTAMP"),
    ])

    _ensure_columns(inspector, "vision_detections", [
        ("analysis_session_id", "VARCHAR(64)"),
    ])

    _ensure_columns(inspector, "alerts", [
        ("vision_analysis_id", "INTEGER"),
        ("worker_id", "VARCHAR(50)"),
        ("zone", "VARCHAR(100)"),
        ("violation_category", "VARCHAR(100)"),
        ("risk_level", "VARCHAR(20) DEFAULT 'Medium'"),
        ("status", "VARCHAR(50) DEFAULT 'Open'"),
        ("dedup_key", "VARCHAR(255)"),
        ("repeat_count", "INTEGER DEFAULT 1"),
        ("recommended_action", "TEXT"),
        ("assigned_officer", "VARCHAR(100) DEFAULT 'Safety Officer'"),
        ("notification_channel", "VARCHAR(50) DEFAULT 'in_app'"),
        ("notification_sent", "BOOLEAN DEFAULT 1"),
        ("acknowledged_at", "TIMESTAMP"),
        ("acknowledged_by", "VARCHAR(100)"),
        ("resolved_at", "TIMESTAMP"),
        ("resolved_by", "VARCHAR(100)"),
        ("resolution_notes", "TEXT"),
        ("updated_at", "TIMESTAMP"),
    ])

    _ensure_columns(inspector, "safety_events", [
        ("vision_analysis_id", "INTEGER"),
        ("analysis_session_id", "VARCHAR(64)"),
        ("event_fingerprint", "VARCHAR(255)"),
        ("active_dedup_key", "VARCHAR(255)"),
        ("repeat_count", "INTEGER DEFAULT 1"),
        ("first_seen_at", "TIMESTAMP"),
        ("last_seen_at", "TIMESTAMP"),
        ("resolved_at", "TIMESTAMP"),
        ("resolved_by", "VARCHAR(100)"),
        ("resolution_notes", "TEXT"),
        ("bounding_box", "JSON"),
        ("confidence", "FLOAT"),
        ("hazard_id", "INTEGER"),
    ])

    _ensure_columns(inspector, "agent_runs", [
        ("vision_analysis_id", "INTEGER"),
        ("analysis_session_id", "VARCHAR(64)"),
        ("agent_name", "VARCHAR(100) DEFAULT 'site_risk_agent'"),
        ("parent_run_id", "INTEGER"),
        ("duration_ms", "INTEGER DEFAULT 0"),
        ("error_message", "TEXT"),
        ("output_payload", "JSON"),
        ("retry_count", "INTEGER DEFAULT 0"),
    ])

    _ensure_columns(inspector, "agent_findings", [
        ("analysis_session_id", "VARCHAR(64)"),
    ])
    _ensure_columns(inspector, "compliance_assessments", [
        ("analysis_session_id", "VARCHAR(64)"),
    ])
    _ensure_columns(inspector, "insurance_assessments", [
        ("analysis_session_id", "VARCHAR(64)"),
    ])
    _ensure_columns(inspector, "recommendations", [
        ("analysis_session_id", "VARCHAR(64)"),
    ])
    _ensure_columns(inspector, "corrective_actions", [
        ("vision_analysis_id", "INTEGER"),
        ("analysis_session_id", "VARCHAR(64)"),
    ])
    _ensure_columns(inspector, "generated_reports", [
        ("analysis_session_id", "VARCHAR(64)"),
        ("report_generated_at", "TIMESTAMP"),
    ])

    # Create indexes & backfill missing session/image identifiers non-destructively
    with engine.begin() as conn:
        for ddl in [
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_safety_events_active_dedup_key ON safety_events (active_dedup_key)",
            "CREATE INDEX IF NOT EXISTS ix_vision_analyses_image_hash ON vision_analyses (image_hash)",
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_vision_analyses_image_uid ON vision_analyses (image_uid)",
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_vision_analyses_session_id ON vision_analyses (analysis_session_id)",
            "CREATE INDEX IF NOT EXISTS ix_agent_runs_session_id ON agent_runs (analysis_session_id)",
            "CREATE INDEX IF NOT EXISTS ix_agent_findings_session_id ON agent_findings (analysis_session_id)",
            "CREATE INDEX IF NOT EXISTS ix_safety_events_session_id ON safety_events (analysis_session_id)",
        ]:
            try:
                conn.execute(text(ddl))
            except Exception:
                pass

    # Backfill uploaded_at, image_uid, analysis_session_id and AnalysisSession rows for legacy data
    with SessionLocal() as db:
        try:
            analyses = db.query(models.VisionAnalysis).filter(
                (models.VisionAnalysis.uploaded_at.is_(None)) |
                (models.VisionAnalysis.image_uid.is_(None)) |
                (models.VisionAnalysis.analysis_session_id.is_(None))
            ).all()
            for va in analyses:
                if not va.uploaded_at:
                    va.uploaded_at = va.created_at
                if not va.analysis_started_at:
                    va.analysis_started_at = va.created_at
                if not va.image_uid:
                    va.image_uid = f"IMG-{va.id:05d}"
                if not va.analysis_session_id:
                    va.analysis_session_id = f"SESSION-{va.id:05d}"
            db.flush()

            all_va = db.query(models.VisionAnalysis).all()
            existing_sess_vids = {s.vision_analysis_id for s in db.query(models.AnalysisSession).all()}
            for va in all_va:
                if va.id not in existing_sess_vids:
                    db.add(models.AnalysisSession(
                        session_uid=va.analysis_session_id or f"SESSION-{va.id:05d}",
                        vision_analysis_id=va.id,
                        project_id=va.project_id,
                        uploaded_by_user_id=va.uploaded_by_user_id,
                        status=va.orchestration_status or "pending",
                        uploaded_at=va.uploaded_at or va.created_at,
                        analysis_started_at=va.analysis_started_at or va.created_at,
                        analysis_completed_at=va.analysis_completed_at,
                        created_at=va.created_at
                    ))
            db.commit()
        except Exception:
            db.rollback()
