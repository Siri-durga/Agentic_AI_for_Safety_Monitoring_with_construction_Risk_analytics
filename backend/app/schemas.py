from datetime import datetime
from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel, EmailStr, Field, ConfigDict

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
    password: str = Field(..., min_length=6)
    role: Optional[Literal["admin", "user"]] = "user"

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserOut(BaseModel):
    id: int
    name: str
    email: EmailStr
    role: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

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

class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    location: Optional[str] = None
    status: Optional[str] = None

class ProjectOut(BaseModel):
    id: int
    name: str
    location: str
    status: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class ProjectWithScore(ProjectOut):
    risk_score: int
    band: str
    open_hazards: int
    top_category: Optional[str] = None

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
    title: str
    category: str
    severity: int
    likelihood: int
    status: str
    description: Optional[str] = None
    source: str
    hazard_score: int
    recommendation: Optional[str] = None
    created_at: datetime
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
    message: str
    level: str
    is_read: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class AlertUpdate(BaseModel):
    is_read: bool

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
    compliance_rate: float  # illustrative constant 50.0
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
    original_path: str
    annotated_path: Optional[str] = None
    model_type: str
    detections: List[Dict[str, Any]]
    summary: Dict[str, Any]
    inference_ms: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

