from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Float, Text, Boolean, DateTime, ForeignKey, JSON, UniqueConstraint
)
from sqlalchemy.orm import relationship
from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    # Canonical roles: "Admin", "Safety Officer", "Project Manager", "Viewer"
    # (Legacy "admin" / "user" also supported and normalized in security/RBAC helpers)
    role = Column(String(50), default="Safety Officer", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    owned_projects = relationship("Project", back_populates="owner")
    project_memberships = relationship("ProjectMember", back_populates="user", cascade="all, delete-orphan")


class Project(Base):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    location = Column(String(255), nullable=False)
    status = Column(String(50), default="Active", nullable=False)
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    zones = Column(JSON, default=list, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    owner = relationship("User", back_populates="owned_projects")
    members = relationship("ProjectMember", back_populates="project", cascade="all, delete-orphan")
    hazards = relationship("Hazard", back_populates="project", cascade="all, delete-orphan")
    incidents = relationship("Incident", back_populates="project", cascade="all, delete-orphan")
    observations = relationship("SiteObservation", back_populates="project", cascade="all, delete-orphan")
    images = relationship("SiteImage", back_populates="project", cascade="all, delete-orphan")
    vision_analyses = relationship("VisionAnalysis", back_populates="project")
    alerts = relationship("Alert", back_populates="project")
    agent_runs = relationship("AgentRun", back_populates="project")
    safety_events = relationship("SafetyEvent", back_populates="project", cascade="all, delete-orphan")
    compliance_assessments = relationship("ComplianceAssessment", back_populates="project", cascade="all, delete-orphan")
    insurance_assessments = relationship("InsuranceAssessment", back_populates="project", cascade="all, delete-orphan")
    recommendations = relationship("Recommendation", back_populates="project", cascade="all, delete-orphan")
    corrective_actions = relationship("CorrectiveAction", back_populates="project", cascade="all, delete-orphan")
    generated_reports = relationship("GeneratedReport", back_populates="project", cascade="all, delete-orphan")


class ProjectMember(Base):
    __tablename__ = "project_members"
    __table_args__ = (
        UniqueConstraint("project_id", "user_id", name="uq_project_member"),
    )

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(50), default="Safety Officer", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    project = relationship("Project", back_populates="members")
    user = relationship("User", back_populates="project_memberships")


class Hazard(Base):
    __tablename__ = "hazards"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    vision_analysis_id = Column(Integer, ForeignKey("vision_analyses.id", ondelete="SET NULL"), nullable=True, index=True)
    analysis_session_id = Column(String(64), nullable=True, index=True)
    title = Column(String(255), nullable=False)
    category = Column(String(100), nullable=False, index=True)
    zone = Column(String(100), nullable=True)
    severity = Column(Integer, nullable=False)      # 1 - 5
    likelihood = Column(Integer, nullable=False)    # 1 - 5
    status = Column(String(50), default="Open", nullable=False, index=True)  # "Open" | "In Progress" | "Resolved"
    description = Column(Text, nullable=True)
    source = Column(String(50), default="manual", nullable=False)  # "manual" | "rule_engine" | "vision" | "agent"
    hazard_score = Column(Integer, nullable=False)  # severity * likelihood
    recommendation = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    project = relationship("Project", back_populates="hazards")


class Incident(Base):
    __tablename__ = "incidents"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    vision_analysis_id = Column(Integer, ForeignKey("vision_analyses.id", ondelete="SET NULL"), nullable=True, index=True)
    title = Column(String(255), nullable=False)
    incident_type = Column(String(100), nullable=False)  # "PPE Violation" | "Near Miss" | "Injury" | "Property Damage"
    severity = Column(String(50), nullable=False)       # "Low" | "Medium" | "High"
    status = Column(String(50), default="Open", nullable=False)  # "Open" | "Investigating" | "Closed"
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    project = relationship("Project", back_populates="incidents")


class SiteObservation(Base):
    __tablename__ = "site_observations"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    observed_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    weather = Column(String(50), nullable=False)  # "Clear" | "Rain" | "Wind" | "Heat"
    wind_speed_kmh = Column(Float, default=0.0, nullable=False)
    temperature_c = Column(Float, default=20.0, nullable=False)
    workers_on_site = Column(Integer, default=0, nullable=False)
    equipment_inspection_overdue_count = Column(Integer, default=0, nullable=False)
    scaffold_inspection_status = Column(String(50), default="ok", nullable=False)  # "ok" | "overdue" | "failed"
    notes = Column(Text, nullable=True)

    project = relationship("Project", back_populates="observations")


class SiteImage(Base):
    __tablename__ = "site_images"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    file_path = Column(String(500), nullable=False)
    annotated_file_path = Column(String(500), nullable=True)
    image_hash = Column(String(64), nullable=True, index=True)
    detections = Column(JSON, default=list, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    project = relationship("Project", back_populates="images")


class VisionAnalysis(Base):
    __tablename__ = "vision_analyses"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    image_uid = Column(String(64), unique=True, index=True, nullable=True)
    analysis_session_id = Column(String(64), unique=True, index=True, nullable=True)
    original_path = Column(String(500), nullable=False)
    annotated_path = Column(String(500), nullable=True)
    model_type = Column(String(50), nullable=False)  # "ppe_custom" | "coco_fallback" | "unavailable"
    detections = Column(JSON, default=list, nullable=False)
    summary = Column(JSON, default=dict, nullable=False)
    inference_ms = Column(Integer, default=0, nullable=False)
    image_hash = Column(String(64), nullable=True, index=True)
    image_metadata = Column(JSON, default=dict, nullable=True)
    zone = Column(String(100), nullable=True)
    orchestration_status = Column(String(50), default="pending", nullable=False)
    uploaded_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    uploaded_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    analysis_started_at = Column(DateTime, nullable=True)
    analysis_completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    project = relationship("Project", back_populates="vision_analyses")
    session_record = relationship("AnalysisSession", back_populates="vision_analysis", uselist=False, cascade="all, delete-orphan")
    detection_rows = relationship("VisionDetection", back_populates="vision_analysis", cascade="all, delete-orphan")
    safety_events = relationship("SafetyEvent", back_populates="vision_analysis", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="vision_analysis")
    agent_runs = relationship("AgentRun", back_populates="vision_analysis")
    agent_findings = relationship("AgentFinding", back_populates="vision_analysis", cascade="all, delete-orphan")
    compliance_assessments = relationship("ComplianceAssessment", back_populates="vision_analysis")
    insurance_assessments = relationship("InsuranceAssessment", back_populates="vision_analysis")
    recommendations = relationship("Recommendation", back_populates="vision_analysis")


class AnalysisSession(Base):
    __tablename__ = "analysis_sessions"

    id = Column(Integer, primary_key=True, index=True)
    session_uid = Column(String(64), unique=True, index=True, nullable=False)
    vision_analysis_id = Column(Integer, ForeignKey("vision_analyses.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True)
    uploaded_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    status = Column(String(50), default="pending", nullable=False)
    uploaded_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    analysis_started_at = Column(DateTime, nullable=True)
    analysis_completed_at = Column(DateTime, nullable=True)
    summary = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    vision_analysis = relationship("VisionAnalysis", back_populates="session_record")


class VisionDetection(Base):
    __tablename__ = "vision_detections"

    id = Column(Integer, primary_key=True, index=True)
    vision_analysis_id = Column(Integer, ForeignKey("vision_analyses.id", ondelete="CASCADE"), nullable=False, index=True)
    analysis_session_id = Column(String(64), nullable=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True)
    class_name = Column(String(100), nullable=False)
    kind = Column(String(50), nullable=False)
    confidence = Column(Float, nullable=False)
    bbox = Column(JSON, default=list, nullable=False)
    worker_track_id = Column(String(50), nullable=True)
    zone = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    vision_analysis = relationship("VisionAnalysis", back_populates="detection_rows")


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    vision_analysis_id = Column(Integer, ForeignKey("vision_analyses.id", ondelete="SET NULL"), nullable=True, index=True)
    message = Column(Text, nullable=False)
    level = Column(String(50), default="info", nullable=False)  # "info" | "warning" | "critical"
    is_read = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    worker_id = Column(String(50), nullable=True, index=True)
    zone = Column(String(100), nullable=True, index=True)
    violation_category = Column(String(100), nullable=True, index=True)
    risk_level = Column(String(20), default="Medium", nullable=False, index=True)  # "High" | "Medium" | "Low"
    status = Column(String(50), default="Open", nullable=False, index=True)       # "Open" | "Acknowledged" | "Resolved"
    dedup_key = Column(String(255), nullable=True, index=True)
    repeat_count = Column(Integer, default=1, nullable=False)
    recommended_action = Column(Text, nullable=True)
    assigned_officer = Column(String(100), default="Safety Officer", nullable=True)
    notification_channel = Column(String(50), default="in_app", nullable=False)
    notification_sent = Column(Boolean, default=True, nullable=False)
    acknowledged_at = Column(DateTime, nullable=True)
    acknowledged_by = Column(String(100), nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    resolved_by = Column(String(100), nullable=True)
    resolution_notes = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    project = relationship("Project", back_populates="alerts")
    vision_analysis = relationship("VisionAnalysis", back_populates="alerts")
    safety_events = relationship("SafetyEvent", back_populates="alert")


class SafetyEvent(Base):
    __tablename__ = "safety_events"

    id = Column(String(50), primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    vision_analysis_id = Column(Integer, ForeignKey("vision_analyses.id", ondelete="CASCADE"), nullable=True, index=True)
    analysis_session_id = Column(String(64), nullable=True, index=True)
    worker_id = Column(String(50), nullable=False, index=True)
    zone = Column(String(100), nullable=False, index=True)
    violation_category = Column(String(100), nullable=False, index=True)
    risk_level = Column(String(20), nullable=False, index=True)  # "High" | "Medium" | "Low"
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    evidence_ref = Column(Text, nullable=True)
    event_status = Column(String(50), default="detected", nullable=False)  # "detected" | "evaluated" | "alert_generated" | "no_alert" | "resolved"
    source = Column(String(50), default="camera_vision", nullable=False)

    alert_required = Column(Boolean, default=False, nullable=False)
    decision_reason = Column(Text, nullable=True)
    evaluated_at = Column(DateTime, nullable=True)
    alert_id = Column(Integer, ForeignKey("alerts.id", ondelete="SET NULL"), nullable=True, index=True)

    # Deduplication & Evidence Linkage
    event_fingerprint = Column(String(255), nullable=True, index=True)
    active_dedup_key = Column(String(255), nullable=True, unique=True, index=True)
    repeat_count = Column(Integer, default=1, nullable=False)
    first_seen_at = Column(DateTime, default=datetime.utcnow, nullable=True)
    last_seen_at = Column(DateTime, default=datetime.utcnow, nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    resolved_by = Column(String(100), nullable=True)
    resolution_notes = Column(Text, nullable=True)
    bounding_box = Column(JSON, nullable=True)
    confidence = Column(Float, nullable=True)
    hazard_id = Column(Integer, ForeignKey("hazards.id", ondelete="SET NULL"), nullable=True)

    project = relationship("Project", back_populates="safety_events")
    vision_analysis = relationship("VisionAnalysis", back_populates="safety_events")
    alert = relationship("Alert", back_populates="safety_events")
    history = relationship("EventHistory", back_populates="safety_event", cascade="all, delete-orphan")
    agent_findings = relationship("AgentFinding", back_populates="safety_event")
    compliance_assessments = relationship("ComplianceAssessment", back_populates="safety_event")
    insurance_assessments = relationship("InsuranceAssessment", back_populates="safety_event")
    recommendations = relationship("Recommendation", back_populates="safety_event")
    corrective_actions = relationship("CorrectiveAction", back_populates="safety_event")


class EventHistory(Base):
    __tablename__ = "event_history"

    id = Column(Integer, primary_key=True, index=True)
    safety_event_id = Column(String(50), ForeignKey("safety_events.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_name = Column(String(150), default="System", nullable=False)
    action = Column(String(100), nullable=False)  # created | repeat_detected | acknowledged | resolved | reopened | agent_enriched
    previous_status = Column(String(50), nullable=True)
    new_status = Column(String(50), nullable=True)
    notes = Column(Text, nullable=True)
    metadata_json = Column(JSON, default=dict, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    safety_event = relationship("SafetyEvent", back_populates="history")


class OshaBenchmark(Base):
    __tablename__ = "osha_benchmarks"

    id = Column(Integer, primary_key=True, index=True)
    category = Column(String(100), unique=True, index=True, nullable=False)
    citation_count = Column(Integer, default=0, nullable=False)
    share_pct = Column(Float, default=0.0, nullable=False)
    top_standard = Column(String(100), nullable=True)
    description = Column(Text, nullable=True)
    source_note = Column(String(255), default="US OSHA historical data, shown for context, not real-time", nullable=False)


class AgentRun(Base):
    __tablename__ = "agent_runs"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    vision_analysis_id = Column(Integer, ForeignKey("vision_analyses.id", ondelete="SET NULL"), nullable=True, index=True)
    analysis_session_id = Column(String(64), nullable=True, index=True)
    agent_name = Column(String(100), default="site_risk_agent", nullable=False, index=True)
    parent_run_id = Column(Integer, ForeignKey("agent_runs.id", ondelete="SET NULL"), nullable=True, index=True)
    started_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    finished_at = Column(DateTime, nullable=True)
    duration_ms = Column(Integer, default=0, nullable=False)
    status = Column(String(50), default="running", nullable=False, index=True)  # idle | queued | running | completed | partial_failure | failed
    summary = Column(Text, nullable=True)
    risk_score = Column(Integer, default=0, nullable=False)
    hazards_found = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, nullable=True)
    output_payload = Column(JSON, default=dict, nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)

    project = relationship("Project", back_populates="agent_runs")
    vision_analysis = relationship("VisionAnalysis", back_populates="agent_runs")
    findings = relationship("AgentFinding", back_populates="agent_run", cascade="all, delete-orphan")

    @property
    def agent_started_at(self):
        return self.started_at

    @property
    def agent_completed_at(self):
        return self.finished_at


class AgentFinding(Base):
    __tablename__ = "agent_findings"

    id = Column(Integer, primary_key=True, index=True)
    agent_run_id = Column(Integer, ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_name = Column(String(100), nullable=False, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    vision_analysis_id = Column(Integer, ForeignKey("vision_analyses.id", ondelete="CASCADE"), nullable=True, index=True)
    analysis_session_id = Column(String(64), nullable=True, index=True)
    safety_event_id = Column(String(50), ForeignKey("safety_events.id", ondelete="SET NULL"), nullable=True, index=True)
    finding_type = Column(String(100), nullable=False)
    title = Column(String(255), nullable=False)
    severity = Column(String(50), default="Medium", nullable=False)
    confidence = Column(Float, nullable=True)
    bbox = Column(JSON, nullable=True)
    summary = Column(Text, nullable=False)
    details = Column(JSON, default=dict, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    agent_run = relationship("AgentRun", back_populates="findings")
    vision_analysis = relationship("VisionAnalysis", back_populates="agent_findings")
    safety_event = relationship("SafetyEvent", back_populates="agent_findings")


class ComplianceAssessment(Base):
    __tablename__ = "compliance_assessments"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    vision_analysis_id = Column(Integer, ForeignKey("vision_analyses.id", ondelete="CASCADE"), nullable=True, index=True)
    analysis_session_id = Column(String(64), nullable=True, index=True)
    safety_event_id = Column(String(50), ForeignKey("safety_events.id", ondelete="SET NULL"), nullable=True, index=True)
    agent_run_id = Column(Integer, ForeignKey("agent_runs.id", ondelete="SET NULL"), nullable=True)
    requirement = Column(String(255), nullable=False)
    standard_code = Column(String(150), nullable=False)
    jurisdiction = Column(String(150), default="US OSHA (Reference Benchmark)", nullable=False)
    observed_evidence = Column(Text, nullable=False)
    status = Column(String(50), nullable=False, index=True)  # Compliant | Potential Violation | Non-Compliant | Unable to Verify
    confidence = Column(Float, nullable=True)
    corrective_action = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    project = relationship("Project", back_populates="compliance_assessments")
    vision_analysis = relationship("VisionAnalysis", back_populates="compliance_assessments")
    safety_event = relationship("SafetyEvent", back_populates="compliance_assessments")


class InsuranceAssessment(Base):
    __tablename__ = "insurance_assessments"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    vision_analysis_id = Column(Integer, ForeignKey("vision_analyses.id", ondelete="CASCADE"), nullable=True, index=True)
    analysis_session_id = Column(String(64), nullable=True, index=True)
    safety_event_id = Column(String(50), ForeignKey("safety_events.id", ondelete="SET NULL"), nullable=True, index=True)
    agent_run_id = Column(Integer, ForeignKey("agent_runs.id", ondelete="SET NULL"), nullable=True)
    exposure_category = Column(String(150), nullable=False)  # Workplace Injury | Equipment Damage | Property Damage | Operational Interruption
    exposure_level = Column(String(50), nullable=False)      # Low | Moderate | Elevated | Critical
    risk_indicators = Column(JSON, default=list, nullable=False)
    repeat_condition_flag = Column(Boolean, default=False, nullable=False)
    policy_status = Column(String(255), default="Policy information unavailable (no policy configured)", nullable=False)
    reasoning = Column(Text, nullable=False)
    preventive_measures = Column(JSON, default=list, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    project = relationship("Project", back_populates="insurance_assessments")
    vision_analysis = relationship("VisionAnalysis", back_populates="insurance_assessments")
    safety_event = relationship("SafetyEvent", back_populates="insurance_assessments")


class Recommendation(Base):
    __tablename__ = "recommendations"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    vision_analysis_id = Column(Integer, ForeignKey("vision_analyses.id", ondelete="CASCADE"), nullable=True, index=True)
    analysis_session_id = Column(String(64), nullable=True, index=True)
    safety_event_id = Column(String(50), ForeignKey("safety_events.id", ondelete="SET NULL"), nullable=True, index=True)
    agent_run_id = Column(Integer, ForeignKey("agent_runs.id", ondelete="SET NULL"), nullable=True)
    source_agent = Column(String(100), nullable=False)
    priority = Column(String(50), default="High", nullable=False)  # Immediate | High | Medium | Low
    action_title = Column(String(255), nullable=False)
    rationale = Column(Text, nullable=False)
    responsible_role = Column(String(100), default="Safety Officer", nullable=False)
    status = Column(String(50), default="Open", nullable=False)  # Open | In Progress | Completed
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    project = relationship("Project", back_populates="recommendations")
    vision_analysis = relationship("VisionAnalysis", back_populates="recommendations")
    safety_event = relationship("SafetyEvent", back_populates="recommendations")
    corrective_actions = relationship("CorrectiveAction", back_populates="recommendation", cascade="all, delete-orphan")


class CorrectiveAction(Base):
    __tablename__ = "corrective_actions"

    id = Column(Integer, primary_key=True, index=True)
    recommendation_id = Column(Integer, ForeignKey("recommendations.id", ondelete="CASCADE"), nullable=True, index=True)
    safety_event_id = Column(String(50), ForeignKey("safety_events.id", ondelete="SET NULL"), nullable=True, index=True)
    vision_analysis_id = Column(Integer, ForeignKey("vision_analyses.id", ondelete="CASCADE"), nullable=True, index=True)
    analysis_session_id = Column(String(64), nullable=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_to_role = Column(String(100), default="Safety Officer", nullable=False)
    assigned_to_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    due_date = Column(DateTime, nullable=True)
    status = Column(String(50), default="Pending", nullable=False)  # Pending | In Progress | Verified
    verified_by = Column(String(150), nullable=True)
    verified_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    recommendation = relationship("Recommendation", back_populates="corrective_actions")
    safety_event = relationship("SafetyEvent", back_populates="corrective_actions")
    project = relationship("Project", back_populates="corrective_actions")


class GeneratedReport(Base):
    __tablename__ = "generated_reports"

    id = Column(Integer, primary_key=True, index=True)
    report_uid = Column(String(64), unique=True, index=True, nullable=False)
    report_type = Column(String(50), nullable=False)  # event_insurance | project_risk
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    safety_event_id = Column(String(50), ForeignKey("safety_events.id", ondelete="SET NULL"), nullable=True, index=True)
    vision_analysis_id = Column(Integer, ForeignKey("vision_analyses.id", ondelete="SET NULL"), nullable=True)
    analysis_session_id = Column(String(64), nullable=True, index=True)
    generated_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    file_path = Column(String(500), nullable=False)
    report_generated_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    project = relationship("Project", back_populates="generated_reports")
