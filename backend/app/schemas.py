from datetime import datetime, timezone
from typing import Optional, List, Dict, Any, Literal, Annotated
from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_validator, PlainSerializer


def to_utc_iso(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


UTCDatetime = Annotated[
    datetime,
    PlainSerializer(lambda dt: to_utc_iso(dt), return_type=str),
]

HAZARD_CATEGORIES = [
    "Working at Height",
    "Equipment",
    "Electrical",
    "Excavation",
    "Housekeeping",
    "Environmental",
    "PPE",
    "Other",
]

# User Schemas
class UserCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    role: Optional[str] = "Safety Officer"

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one letter and one number.")
        return v

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserOut(BaseModel):
    id: int
    name: str
    email: EmailStr
    role: str
    is_active: bool = True
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class UserRoleUpdate(BaseModel):
    role: Literal["Admin", "Safety Officer", "Project Manager", "Viewer"]
    is_active: Optional[bool] = None

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut

class TokenData(BaseModel):
    user_id: Optional[int] = None
    email: Optional[str] = None

# Project Schemas
class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    location: str = Field(..., min_length=2, max_length=255)
    status: Optional[str] = "Active"
    zones: Optional[List[str]] = None

class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    location: Optional[str] = None
    status: Optional[str] = None
    zones: Optional[List[str]] = None

class ProjectOut(BaseModel):
    id: int
    name: str
    location: str
    status: str
    owner_id: Optional[int] = None
    zones: Optional[List[str]] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class ProjectWithScore(ProjectOut):
    risk_score: int
    band: str
    open_hazards: int
    top_category: Optional[str] = None

class ProjectMemberCreate(BaseModel):
    user_id: int
    role: Literal["Safety Officer", "Project Manager", "Viewer"] = "Viewer"

class ProjectMemberOut(BaseModel):
    id: int
    project_id: int
    user_id: int
    role: str
    user_name: Optional[str] = None
    user_email: Optional[str] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

# Hazard Schemas
class HazardCreate(BaseModel):
    project_id: int
    title: str = Field(..., min_length=2, max_length=255)
    category: str
    severity: int = Field(..., ge=1, le=5)
    likelihood: int = Field(..., ge=1, le=5)
    status: Optional[Literal["Open", "In Progress", "Resolved"]] = "Open"
    description: Optional[str] = None
    source: Optional[Literal["manual", "rule_engine", "vision", "agent"]] = "manual"
    recommendation: Optional[str] = None

class HazardUpdate(BaseModel):
    status: Optional[Literal["Open", "In Progress", "Resolved"]] = None
    severity: Optional[int] = Field(None, ge=1, le=5)
    likelihood: Optional[int] = Field(None, ge=1, le=5)
    recommendation: Optional[str] = None
    description: Optional[str] = None

class HazardOut(BaseModel):
    id: int
    project_id: int
    vision_analysis_id: Optional[int] = None
    analysis_session_id: Optional[str] = None
    zone: Optional[str] = None
    title: str
    category: str
    severity: int
    likelihood: int
    status: str
    description: Optional[str] = None
    source: str
    hazard_score: int
    recommendation: Optional[str] = None
    created_at: UTCDatetime
    model_config = ConfigDict(from_attributes=True)

# Incident Schemas
class IncidentCreate(BaseModel):
    project_id: int
    title: str = Field(..., min_length=2, max_length=255)
    incident_type: Literal["PPE Violation", "Near Miss", "Injury", "Property Damage"]
    severity: Literal["Low", "Medium", "High"]
    status: Optional[str] = "Open"

class IncidentUpdate(BaseModel):
    status: Optional[str] = None
    severity: Optional[Literal["Low", "Medium", "High"]] = None

class IncidentOut(BaseModel):
    id: int
    project_id: int
    title: str
    incident_type: str
    severity: str
    status: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

# Site Observation Schemas
class SiteObservationCreate(BaseModel):
    project_id: int
    observed_at: Optional[datetime] = None
    weather: Literal["Clear", "Rain", "Wind", "Heat"]
    wind_speed_kmh: float = Field(0.0, ge=0.0)
    temperature_c: float = 20.0
    workers_on_site: int = Field(0, ge=0)
    equipment_inspection_overdue_count: int = Field(0, ge=0)
    scaffold_inspection_status: Literal["ok", "overdue", "failed"]
    notes: Optional[str] = None

class SiteObservationOut(BaseModel):
    id: int
    project_id: int
    observed_at: datetime
    weather: str
    wind_speed_kmh: float
    temperature_c: float
    workers_on_site: int
    equipment_inspection_overdue_count: int
    scaffold_inspection_status: str
    notes: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)

# Site Image & Detection Schemas
class DetectionItem(BaseModel):
    class_name: str
    confidence: float
    box: List[float]  # [x1, y1, x2, y2]
    is_missing_ppe: Optional[bool] = False

class SiteImageOut(BaseModel):
    id: int
    project_id: int
    file_path: str
    annotated_file_path: Optional[str] = None
    detections: List[Dict[str, Any]]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class ImageUploadResponse(BaseModel):
    image: SiteImageOut
    hazards_created: List[HazardOut]
    incidents_created: List[IncidentOut]
    note: Optional[str] = None

# Alert Schemas
class AlertOut(BaseModel):
    id: int
    project_id: Optional[int] = None
    vision_analysis_id: Optional[int] = None
    message: str
    level: str = "warning"
    is_read: bool = False
    created_at: UTCDatetime
    # Milestone 2 Fields
    worker_id: Optional[str] = None
    zone: Optional[str] = None
    violation_category: Optional[str] = None
    risk_level: Optional[str] = "Medium"
    status: Optional[str] = "Open"
    dedup_key: Optional[str] = None
    repeat_count: Optional[int] = 1
    recommended_action: Optional[str] = None
    assigned_officer: Optional[str] = "Safety Officer Sarah Jenkins"
    notification_channel: Optional[str] = "in_app"
    notification_sent: Optional[bool] = True
    acknowledged_at: Optional[UTCDatetime] = None
    acknowledged_by: Optional[str] = None
    resolved_at: Optional[UTCDatetime] = None
    resolved_by: Optional[str] = None
    resolution_notes: Optional[str] = None
    updated_at: Optional[UTCDatetime] = None
    model_config = ConfigDict(from_attributes=True)

class AlertUpdate(BaseModel):
    is_read: bool

class AlertAcknowledgeRequest(BaseModel):
    officer_name: Optional[str] = "Safety Officer Sarah Jenkins"

class AlertResolveRequest(BaseModel):
    resolution_notes: str = Field(..., min_length=3, max_length=1000)
    officer_name: Optional[str] = "Safety Officer Sarah Jenkins"

# Milestone 2 Safety Event Schemas
class SafetyEventCreate(BaseModel):
    project_id: int
    worker_id: str = Field(..., min_length=1, max_length=50)
    zone: str = Field(..., min_length=1, max_length=100)
    violation_category: str = Field(..., min_length=2, max_length=100)
    risk_level: Optional[Literal["High", "Medium", "Low"]] = "Medium"
    evidence_ref: Optional[str] = None
    source: Optional[Literal["camera_vision", "safety_agent", "sample_simulation"]] = "safety_agent"
    timestamp: Optional[datetime] = None
    custom_event_id: Optional[str] = None

class SafetyEventOut(BaseModel):
    id: str
    project_id: int
    vision_analysis_id: Optional[int] = None
    analysis_session_id: Optional[str] = None
    worker_id: str
    zone: str
    violation_category: str
    risk_level: str
    timestamp: UTCDatetime
    evidence_ref: Optional[str] = None
    event_status: str
    source: str
    alert_required: bool
    decision_reason: Optional[str] = None
    evaluated_at: Optional[UTCDatetime] = None
    alert_id: Optional[int] = None
    event_fingerprint: Optional[str] = None
    repeat_count: Optional[int] = 1
    first_seen_at: Optional[UTCDatetime] = None
    last_seen_at: Optional[UTCDatetime] = None
    resolved_at: Optional[UTCDatetime] = None
    resolved_by: Optional[str] = None
    resolution_notes: Optional[str] = None
    bounding_box: Optional[List[float]] = None
    confidence: Optional[float] = None
    model_config = ConfigDict(from_attributes=True)

class SafetyEventResolveRequest(BaseModel):
    resolution_notes: str = Field(..., min_length=3, max_length=1000)

class EventHistoryOut(BaseModel):
    id: int
    safety_event_id: str
    actor_name: str
    action: str
    previous_status: Optional[str] = None
    new_status: Optional[str] = None
    notes: Optional[str] = None
    metadata_json: Optional[Dict[str, Any]] = None
    created_at: UTCDatetime
    model_config = ConfigDict(from_attributes=True)

class SafetyEventProcessResponse(BaseModel):
    event: SafetyEventOut
    evaluation: Dict[str, Any]
    alert: Optional[AlertOut] = None
    is_new_alert: bool

# OSHA Benchmark Schemas
class OshaBenchmarkOut(BaseModel):
    id: int
    category: str
    citation_count: int
    share_pct: float
    top_standard: Optional[str] = None
    description: Optional[str] = None
    source_note: str
    model_config = ConfigDict(from_attributes=True)

# Agent Schemas
class AgentRunOut(BaseModel):
    id: int
    project_id: int
    started_at: datetime
    finished_at: Optional[datetime] = None
    status: str
    summary: Optional[str] = None
    risk_score: int
    hazards_found: int
    model_config = ConfigDict(from_attributes=True)

class AgentNodeStep(BaseModel):
    node: str
    status: str
    message: str
    timestamp: datetime

class AgentRunResponse(BaseModel):
    agent_run: AgentRunOut
    new_hazards: List[HazardOut]
    new_alerts: List[AlertOut]
    steps: List[AgentNodeStep]

# Dashboard Schemas
class CategoryHazardCount(BaseModel):
    category: str
    count: int
    osha_share_pct: Optional[float] = 0.0

class RiskTrendPoint(BaseModel):
    date: str
    score: int

class DashboardSummary(BaseModel):
    active_projects: int
    open_hazards: int
    open_incidents: int
    compliance_rate: Optional[float] = None
    compliance_assessable_count: int = 0
    portfolio_score: int
    band: str
    severity_distribution: Dict[str, int]
    hazards_by_category: List[CategoryHazardCount]
    risk_trend: List[RiskTrendPoint]
    priority_hazards: List[HazardOut]
    recent_alerts: List[AlertOut]

# Health Check Schema
class HealthCheckResponse(BaseModel):
    status: str
    ppe_model: Literal["loaded", "missing"]
    fallback_model: Literal["loaded", "unavailable"]
    llm_provider: str
    osha_data: Literal["full", "sample", "missing"]

# Vision AI Schemas
class VisionPersonItem(BaseModel):
    id: int
    bbox: List[float]  # [x1, y1, x2, y2]
    helmet: Literal["worn", "missing", "unknown"]
    vest: Literal["worn", "missing", "unknown"]
    gloves: Literal["worn", "missing", "unknown"]
    compliant: bool
    violations: List[str] = []

class VisionDetectionItem(BaseModel):
    class_name: str
    confidence: float
    bbox: List[float]  # [x1, y1, x2, y2]
    kind: Literal["ppe_worn", "ppe_missing", "person", "vehicle", "other"]

class VisionViolationItem(BaseModel):
    type: str
    count: int

class VisionSummary(BaseModel):
    workers_detected: int
    ppe_worn_count: int
    ppe_missing_count: int
    ppe_compliance_pct: Optional[float] = None
    violations: List[VisionViolationItem]
    image_risk_level: Literal["Low", "Moderate", "High"]

class VisionModelMeta(BaseModel):
    name: str
    type: Literal["ppe_custom", "coco_fallback"]
    classes: List[str]
    trained_map50: Optional[float] = None
    model_config = ConfigDict(protected_namespaces=())

class VisionPredictResponse(BaseModel):
    analysis_id: Optional[int] = None
    image_uid: Optional[str] = None
    analysis_session_id: Optional[str] = None
    image_hash: Optional[str] = None
    image_metadata: Optional[Dict[str, Any]] = None
    zone: Optional[str] = None
    orchestration_status: Optional[str] = None
    uploaded_at: Optional[UTCDatetime] = None
    analysis_started_at: Optional[UTCDatetime] = None
    analysis_completed_at: Optional[UTCDatetime] = None
    original_url: str
    annotated_url: Optional[str] = None
    model: VisionModelMeta
    mode: str = "two_stage"
    inference_ms: int
    image_size: Dict[str, int]
    detections: List[VisionDetectionItem]
    persons: List[VisionPersonItem] = []
    summary: VisionSummary
    general_objects: List[Dict[str, Any]] = []
    hazards_created: List[HazardOut] = []
    recommendations: List[str] = []
    message: Optional[str] = None
    risk_score_before: Optional[int] = None
    risk_score_after: Optional[int] = None
    safety_events: List[SafetyEventOut] = []
    alerts: List[AlertOut] = []
    orchestration_summary: Optional[Dict[str, Any]] = None
    model_config = ConfigDict(protected_namespaces=())

class VisionModelInfoResponse(BaseModel):
    model_name: str
    model_type: Literal["ppe_custom", "coco_fallback"]
    status: Literal["loaded", "missing", "fallback"]
    device: str
    classes: List[str]
    mode: Optional[str] = "two_stage"
    trained_map50: Optional[float] = None
    metrics: Optional[Dict[str, Any]] = None
    dataset_counts: Optional[Dict[str, Any]] = None
    class_conf: Optional[Dict[str, float]] = None
    message: Optional[str] = None
    model_config = ConfigDict(protected_namespaces=())

class VisionAnalysisOut(BaseModel):
    id: int
    project_id: Optional[int] = None
    image_uid: Optional[str] = None
    analysis_session_id: Optional[str] = None
    original_path: str
    annotated_path: Optional[str] = None
    model_type: str
    detections: List[Dict[str, Any]]
    summary: Dict[str, Any]
    inference_ms: int
    image_hash: Optional[str] = None
    image_metadata: Optional[Dict[str, Any]] = None
    zone: Optional[str] = None
    orchestration_status: Optional[str] = "pending"
    uploaded_by_user_id: Optional[int] = None
    uploaded_at: Optional[UTCDatetime] = None
    analysis_started_at: Optional[UTCDatetime] = None
    analysis_completed_at: Optional[UTCDatetime] = None
    created_at: UTCDatetime
    safety_events: List[SafetyEventOut] = []
    alerts: List[AlertOut] = []
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    @field_validator("original_path", "annotated_path", mode="before")
    @classmethod
    def normalize_web_path(cls, v: Optional[str]) -> Optional[str]:
        if not v:
            return v
        v_str = str(v).replace("\\", "/")
        idx = v_str.find("/uploads/")
        if idx != -1:
            return v_str[idx:]
        if v_str.startswith("uploads/"):
            return "/" + v_str
        if not v_str.startswith("/") and not v_str.startswith("http://") and not v_str.startswith("https://"):
            return f"/uploads/{v_str.split('/')[-1]}"
        return v_str


# Multi-Agent Platform Schemas
class AgentRunExtendedOut(BaseModel):
    id: int
    project_id: int
    vision_analysis_id: Optional[int] = None
    analysis_session_id: Optional[str] = None
    agent_name: str
    parent_run_id: Optional[int] = None
    started_at: UTCDatetime
    finished_at: Optional[UTCDatetime] = None
    agent_started_at: Optional[UTCDatetime] = None
    agent_completed_at: Optional[UTCDatetime] = None
    duration_ms: int = 0
    status: str
    summary: Optional[str] = None
    risk_score: int = 0
    hazards_found: int = 0
    error_message: Optional[str] = None
    output_payload: Optional[Dict[str, Any]] = None
    retry_count: int = 0
    model_config = ConfigDict(from_attributes=True)


class AgentFindingOut(BaseModel):
    id: int
    agent_run_id: int
    agent_name: str
    project_id: int
    vision_analysis_id: Optional[int] = None
    analysis_session_id: Optional[str] = None
    safety_event_id: Optional[str] = None
    finding_type: str
    title: str
    severity: str
    confidence: Optional[float] = None
    bbox: Optional[List[float]] = None
    summary: str
    details: Optional[Dict[str, Any]] = None
    created_at: UTCDatetime
    model_config = ConfigDict(from_attributes=True)


class ComplianceAssessmentOut(BaseModel):
    id: int
    project_id: int
    vision_analysis_id: Optional[int] = None
    analysis_session_id: Optional[str] = None
    safety_event_id: Optional[str] = None
    agent_run_id: Optional[int] = None
    requirement: str
    standard_code: str
    jurisdiction: str
    observed_evidence: str
    status: str
    confidence: Optional[float] = None
    corrective_action: Optional[str] = None
    created_at: UTCDatetime
    model_config = ConfigDict(from_attributes=True)


class InsuranceAssessmentOut(BaseModel):
    id: int
    project_id: int
    vision_analysis_id: Optional[int] = None
    analysis_session_id: Optional[str] = None
    safety_event_id: Optional[str] = None
    agent_run_id: Optional[int] = None
    exposure_category: str
    exposure_level: str
    risk_indicators: List[str]
    repeat_condition_flag: bool
    policy_status: str
    reasoning: str
    preventive_measures: List[str]
    created_at: UTCDatetime
    model_config = ConfigDict(from_attributes=True)


class RecommendationOut(BaseModel):
    id: int
    project_id: int
    vision_analysis_id: Optional[int] = None
    analysis_session_id: Optional[str] = None
    safety_event_id: Optional[str] = None
    source_agent: str
    priority: str
    action_title: str
    rationale: str
    responsible_role: str
    status: str
    created_at: UTCDatetime
    model_config = ConfigDict(from_attributes=True)


class CorrectiveActionOut(BaseModel):
    id: int
    recommendation_id: Optional[int] = None
    safety_event_id: Optional[str] = None
    vision_analysis_id: Optional[int] = None
    analysis_session_id: Optional[str] = None
    project_id: int
    assigned_to_role: str
    title: str
    description: Optional[str] = None
    status: str
    verified_by: Optional[str] = None
    verified_at: Optional[UTCDatetime] = None
    created_at: UTCDatetime
    model_config = ConfigDict(from_attributes=True)


class CorrectiveActionUpdate(BaseModel):
    status: Literal["Pending", "In Progress", "Verified"]


class GeneratedReportOut(BaseModel):
    id: int
    report_uid: str
    report_type: str
    project_id: int
    safety_event_id: Optional[str] = None
    vision_analysis_id: Optional[int] = None
    analysis_session_id: Optional[str] = None
    report_generated_at: Optional[UTCDatetime] = None
    created_at: UTCDatetime
    model_config = ConfigDict(from_attributes=True)


