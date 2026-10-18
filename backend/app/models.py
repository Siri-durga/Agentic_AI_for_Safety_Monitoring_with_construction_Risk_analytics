from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Float, Text, Boolean, DateTime, ForeignKey, JSON
)
from sqlalchemy.orm import relationship
from app.database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(50), default="user", nullable=False)  # "admin" | "user"
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

class Project(Base):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    location = Column(String(255), nullable=False)
    status = Column(String(50), default="Active", nullable=False)  # "Active", "Planning", "Completed", etc.
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    hazards = relationship("Hazard", back_populates="project", cascade="all, delete-orphan")
    incidents = relationship("Incident", back_populates="project", cascade="all, delete-orphan")
    observations = relationship("SiteObservation", back_populates="project", cascade="all, delete-orphan")
    images = relationship("SiteImage", back_populates="project", cascade="all, delete-orphan")
    vision_analyses = relationship("VisionAnalysis", back_populates="project")
    alerts = relationship("Alert", back_populates="project")
    agent_runs = relationship("AgentRun", back_populates="project")

class Hazard(Base):
    __tablename__ = "hazards"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    category = Column(String(100), nullable=False, index=True)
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
    detections = Column(JSON, default=list, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    project = relationship("Project", back_populates="images")

class VisionAnalysis(Base):
    __tablename__ = "vision_analyses"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    original_path = Column(String(500), nullable=False)
    annotated_path = Column(String(500), nullable=True)
    model_type = Column(String(50), nullable=False)  # "ppe_custom" | "coco_fallback"
    detections = Column(JSON, default=list, nullable=False)
    summary = Column(JSON, default=dict, nullable=False)
    inference_ms = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    project = relationship("Project", back_populates="vision_analyses")

class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    message = Column(Text, nullable=False)
    level = Column(String(50), default="info", nullable=False)  # "info" | "warning" | "critical"
    is_read = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    project = relationship("Project", back_populates="alerts")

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
    started_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    finished_at = Column(DateTime, nullable=True)
    status = Column(String(50), default="running", nullable=False)  # "running" | "completed" | "failed"
    summary = Column(Text, nullable=True)
    risk_score = Column(Integer, default=0, nullable=False)
    hazards_found = Column(Integer, default=0, nullable=False)

    project = relationship("Project", back_populates="agent_runs")
