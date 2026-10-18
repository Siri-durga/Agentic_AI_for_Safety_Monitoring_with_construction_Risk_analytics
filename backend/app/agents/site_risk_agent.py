import os
import logging
from datetime import datetime
from typing import TypedDict, List, Dict, Any, Optional
from sqlalchemy.orm import Session
from langgraph.graph import StateGraph, END

from app.config import settings
from app.models import (
    Project, Hazard, Incident, SiteObservation, SiteImage, Alert, AgentRun
)
from app.services.scoring import calculate_project_risk_score, calculate_hazard_score
from app.services.rules import evaluate_observation_rules
from app.services.vision import classify_detections
from app.services.benchmarks import get_top_n_osha_categories

logger = logging.getLogger(__name__)

# Category templates for deterministic fallback recommendations
CATEGORY_TEMPLATES = {
    "Working at Height": "Enforce 100% tie-off with certified harnesses and inspect perimeter guardrails daily.",
    "PPE": "Require mandatory PPE compliance verification at all site access gates.",
    "Equipment": "Establish physical buffer zones between heavy mobile equipment and pedestrian paths.",
    "Excavation": "Ensure trench protective systems and benching meet OSHA soil classification standards.",
    "Electrical": "Inspect GFCI protection and lockout/tagout compliance on all temporary power distribution boards.",
    "Housekeeping": "Clear walking-working surfaces of scrap materials, tripping hazards, and protruding nails immediately.",
    "Environmental": "Implement scheduled hydration breaks, shade shelters, and wet-cutting dust control protocols.",
    "Other": "Conduct immediate safety stand-down and review job hazard analysis with site supervisors."
}

OSHA_INSIGHTS = {
    "Working at Height": "Fall protection is among the most frequently cited OSHA construction standards (1926.501).",
    "PPE": "Head and face protection is among the most frequently cited OSHA construction standards (1926.100).",
    "Equipment": "Machinery inspection is among the top frequently cited OSHA equipment violations (1926.20).",
    "Excavation": "Trenching cave-in protective systems is among the top cited OSHA standards (1926.652).",
    "Electrical": "Wiring methods and general electrical is among the top cited OSHA standards (1926.405)."
}

class AgentStepLog(TypedDict):
    node: str
    status: str
    message: str
    timestamp: str

class SiteRiskState(TypedDict):
    project_id: int
    db_session: Any
    start_time: str
    observation: Optional[Dict[str, Any]]
    open_hazards: List[Dict[str, Any]]
    recent_incidents: List[Dict[str, Any]]
    recent_images: List[Dict[str, Any]]
    new_hazards: List[Dict[str, Any]]
    new_incidents: List[Dict[str, Any]]
    risk_score: int
    risk_band: str
    new_alerts: List[Dict[str, Any]]
    summary: str
    top_osha_categories: List[str]
    steps: List[AgentStepLog]
    run_id: Optional[int]

def get_llm_recommendation(hazard_title: str, category: str, severity: int) -> Optional[str]:
    """Tries LLM if configured, otherwise returns None to trigger fallback."""
    try:
        if settings.LLM_PROVIDER == "anthropic" and settings.ANTHROPIC_API_KEY:
            from langchain_anthropic import ChatAnthropic
            llm = ChatAnthropic(
                api_key=settings.ANTHROPIC_API_KEY,
                model_name="claude-3-haiku-20240307",
                temperature=0.2
            )
            prompt = (
                f"You are a construction site safety expert. Provide a concise, actionable one-sentence mitigation "
                f"for this hazard: '{hazard_title}' in category '{category}' with severity {severity}/5."
            )
            response = llm.invoke(prompt)
            return response.content.strip()

        elif settings.LLM_PROVIDER == "openai" and settings.OPENAI_API_KEY:
            from langchain_openai import ChatOpenAI
            llm = ChatOpenAI(
                api_key=settings.OPENAI_API_KEY,
                model_name="gpt-4o-mini",
                temperature=0.2
            )
            prompt = (
                f"You are a construction site safety expert. Provide a concise, actionable one-sentence mitigation "
                f"for this hazard: '{hazard_title}' in category '{category}' with severity {severity}/5."
            )
            response = llm.invoke(prompt)
            return response.content.strip()
    except Exception as e:
        logger.warning(f"[Agent] LLM call failed, falling back to deterministic template: {e}")
        return None
    return None

# Node 1: load_data
def node_load_data(state: SiteRiskState) -> Dict[str, Any]:
    db: Session = state["db_session"]
    project_id = state["project_id"]

    # 1. Latest observation
    obs = db.query(SiteObservation).filter(
        SiteObservation.project_id == project_id
    ).order_by(SiteObservation.observed_at.desc()).first()

    obs_dict = None
    if obs:
        obs_dict = {
            "id": obs.id,
            "project_id": obs.project_id,
            "weather": obs.weather,
            "wind_speed_kmh": obs.wind_speed_kmh,
            "temperature_c": obs.temperature_c,
            "workers_on_site": obs.workers_on_site,
            "equipment_inspection_overdue_count": obs.equipment_inspection_overdue_count,
            "scaffold_inspection_status": obs.scaffold_inspection_status,
        }

    # 2. Existing open/in-progress hazards
    hazards = db.query(Hazard).filter(
        Hazard.project_id == project_id,
        Hazard.status != "Resolved"
    ).all()
    hazards_list = [
        {
            "id": h.id,
            "title": h.title,
            "category": h.category,
            "severity": h.severity,
            "likelihood": h.likelihood,
            "hazard_score": h.hazard_score,
            "status": h.status,
            "recommendation": h.recommendation
        }
        for h in hazards
    ]

    # 3. Recent incidents
    incidents = db.query(Incident).filter(
        Incident.project_id == project_id
    ).order_by(Incident.created_at.desc()).limit(5).all()
    incidents_list = [
        {"id": i.id, "title": i.title, "incident_type": i.incident_type, "severity": i.severity}
        for i in incidents
    ]

    # 4. Recent images
    images = db.query(SiteImage).filter(
        SiteImage.project_id == project_id
    ).order_by(SiteImage.created_at.desc()).limit(3).all()
    images_list = [
        {"id": img.id, "file_path": img.file_path, "detections": img.detections}
        for img in images
    ]

    # 5. OSHA top categories
    top_osha = get_top_n_osha_categories(db, n=3)

    step: AgentStepLog = {
        "node": "load_data",
        "status": "completed",
        "message": f"Loaded latest observation, {len(hazards_list)} active hazards, {len(incidents_list)} incidents, and {len(images_list)} images.",
        "timestamp": datetime.utcnow().isoformat()
    }

    return {
        "observation": obs_dict,
        "open_hazards": hazards_list,
        "recent_incidents": incidents_list,
        "recent_images": images_list,
        "top_osha_categories": top_osha,
        "steps": state.get("steps", []) + [step]
    }

# Node 2: detect_hazards
def node_detect_hazards(state: SiteRiskState) -> Dict[str, Any]:
    existing_titles = {h["title"] for h in state.get("open_hazards", [])}
    new_hazards: List[Dict[str, Any]] = []
    new_incidents: List[Dict[str, Any]] = []

    # 1. Run rules on latest observation
    obs_data = state.get("observation")
    if obs_data:
        # Create temporary observation model instance
        mock_obs = SiteObservation(**obs_data)
        rule_hazards = evaluate_observation_rules(mock_obs, existing_titles)
        for rh in rule_hazards:
            rh["source"] = "agent"
            new_hazards.append(rh)
            existing_titles.add(rh["title"])

    # 2. Check recent image detections if not already flagged
    recent_images = state.get("recent_images", [])
    for img in recent_images:
        dets = img.get("detections", [])
        if dets:
            vh, vi = classify_detections(dets, state["project_id"], existing_titles)
            for h in vh:
                h["source"] = "agent"
                new_hazards.append(h)
                existing_titles.add(h["title"])
            new_incidents.extend(vi)

    step: AgentStepLog = {
        "node": "detect_hazards",
        "status": "completed",
        "message": f"Identified {len(new_hazards)} new hazard(s) and {len(new_incidents)} incident event(s) across site telemetry.",
        "timestamp": datetime.utcnow().isoformat()
    }

    return {
        "new_hazards": new_hazards,
        "new_incidents": new_incidents,
        "steps": state.get("steps", []) + [step]
    }

# Node 3: score_risk
def node_score_risk(state: SiteRiskState) -> Dict[str, Any]:
    all_hazards = []
    # Existing active hazards
    for h in state.get("open_hazards", []):
        all_hazards.append(Hazard(
            severity=h["severity"],
            likelihood=h["likelihood"],
            hazard_score=h["hazard_score"],
            status=h["status"],
            category=h["category"]
        ))
    # New hazards
    for nh in state.get("new_hazards", []):
        all_hazards.append(Hazard(
            severity=nh["severity"],
            likelihood=nh["likelihood"],
            hazard_score=nh["hazard_score"],
            status="Open",
            category=nh["category"]
        ))

    score_result = calculate_project_risk_score(all_hazards)

    step: AgentStepLog = {
        "node": "score_risk",
        "status": "completed",
        "message": f"Calculated site risk score of {score_result['score']}/100 ({score_result['band']} band).",
        "timestamp": datetime.utcnow().isoformat()
    }

    return {
        "risk_score": score_result["score"],
        "risk_band": score_result["band"],
        "steps": state.get("steps", []) + [step]
    }

# Node 4: recommend
def node_recommend(state: SiteRiskState) -> Dict[str, Any]:
    top_osha = state.get("top_osha_categories", [])
    updated_new_hazards = []

    for h in state.get("new_hazards", []):
        h_copy = dict(h)
        cat = h_copy.get("category", "Other")

        # Try LLM or fallback template
        rec = get_llm_recommendation(h_copy["title"], cat, h_copy["severity"])
        if not rec:
            rec = CATEGORY_TEMPLATES.get(cat, CATEGORY_TEMPLATES["Other"])

        # OSHA benchmark context insight if category in top 3
        if cat in top_osha:
            osha_sentence = OSHA_INSIGHTS.get(cat, f"{cat} is among the top 3 frequently cited OSHA construction standards.")
            rec = f"{rec} {osha_sentence}"

        h_copy["recommendation"] = rec
        updated_new_hazards.append(h_copy)

    step: AgentStepLog = {
        "node": "recommend",
        "status": "completed",
        "message": f"Generated actionable mitigations and benchmark comparisons for {len(updated_new_hazards)} hazard(s).",
        "timestamp": datetime.utcnow().isoformat()
    }

    return {
        "new_hazards": updated_new_hazards,
        "steps": state.get("steps", []) + [step]
    }

# Node 5: decide_and_act
def node_decide_and_act(state: SiteRiskState) -> Dict[str, Any]:
    new_alerts: List[Dict[str, Any]] = []
    risk_band = state.get("risk_band", "Low")
    risk_score = state.get("risk_score", 0)
    project_id = state["project_id"]

    # 1. Band-level escalation alert
    if risk_band in ["Elevated", "Critical"]:
        level = "critical" if risk_band == "Critical" else "warning"
        new_alerts.append({
            "project_id": project_id,
            "message": f"Site Risk Agent Alert: Project elevated to {risk_band} risk band (Score: {risk_score}/100).",
            "level": level,
            "is_read": False
        })

    # 2. Critical individual hazards (severity >= 4)
    for h in state.get("new_hazards", []):
        if h.get("severity", 1) >= 4:
            new_alerts.append({
                "project_id": project_id,
                "message": f"CRITICAL HAZARD DETECTED: {h['title']} ({h['category']}, Severity {h['severity']}/5). Immediate corrective action required.",
                "level": "critical",
                "is_read": False
            })

    step: AgentStepLog = {
        "node": "decide_and_act",
        "status": "completed",
        "message": f"Evaluated safety triggers: issued {len(new_alerts)} proactive safety alert(s).",
        "timestamp": datetime.utcnow().isoformat()
    }

    return {
        "new_alerts": new_alerts,
        "steps": state.get("steps", []) + [step]
    }

# Node 6: persist_run
def node_persist_run(state: SiteRiskState) -> Dict[str, Any]:
    db: Session = state["db_session"]
    project_id = state["project_id"]
    new_hazards = state.get("new_hazards", [])
    new_incidents = state.get("new_incidents", [])
    new_alerts = state.get("new_alerts", [])
    risk_score = state.get("risk_score", 0)

    # 1. Insert new hazards
    persisted_hazards = []
    for nh in new_hazards:
        h = Hazard(
            project_id=project_id,
            title=nh["title"],
            category=nh["category"],
            severity=nh["severity"],
            likelihood=nh["likelihood"],
            status=nh.get("status", "Open"),
            description=nh.get("description"),
            source=nh.get("source", "agent"),
            hazard_score=nh["hazard_score"],
            recommendation=nh.get("recommendation")
        )
        db.add(h)
        persisted_hazards.append(h)

    # 2. Insert new incidents
    for ni in new_incidents:
        inc = Incident(
            project_id=project_id,
            title=ni["title"],
            incident_type=ni["incident_type"],
            severity=ni["severity"],
            status=ni.get("status", "Open")
        )
        db.add(inc)

    # 3. Insert new alerts
    persisted_alerts = []
    for na in new_alerts:
        alt = Alert(
            project_id=na.get("project_id"),
            message=na["message"],
            level=na["level"],
            is_read=False
        )
        db.add(alt)
        persisted_alerts.append(alt)

    summary = (
        f"Site Risk Agent completed analysis. Risk Score: {risk_score}/100 ({state.get('risk_band')}). "
        f"Found {len(new_hazards)} new hazard(s), created {len(new_alerts)} alert(s)."
    )

    agent_run = AgentRun(
        project_id=project_id,
        started_at=datetime.fromisoformat(state["start_time"]),
        finished_at=datetime.utcnow(),
        status="completed",
        summary=summary,
        risk_score=risk_score,
        hazards_found=len(new_hazards)
    )
    db.add(agent_run)
    db.commit()
    db.refresh(agent_run)

    for h in persisted_hazards:
        db.refresh(h)
    for a in persisted_alerts:
        db.refresh(a)

    step: AgentStepLog = {
        "node": "persist_run",
        "status": "completed",
        "message": f"Successfully persisted AgentRun #{agent_run.id} and updated database state.",
        "timestamp": datetime.utcnow().isoformat()
    }

    return {
        "run_id": agent_run.id,
        "summary": summary,
        "steps": state.get("steps", []) + [step]
    }

def build_site_risk_graph():
    """Builds the 6-node LangGraph StateGraph workflow."""
    workflow = StateGraph(SiteRiskState)

    workflow.add_node("load_data", node_load_data)
    workflow.add_node("detect_hazards", node_detect_hazards)
    workflow.add_node("score_risk", node_score_risk)
    workflow.add_node("recommend", node_recommend)
    workflow.add_node("decide_and_act", node_decide_and_act)
    workflow.add_node("persist_run", node_persist_run)

    workflow.set_entry_point("load_data")
    workflow.add_edge("load_data", "detect_hazards")
    workflow.add_edge("detect_hazards", "score_risk")
    workflow.add_edge("score_risk", "recommend")
    workflow.add_edge("recommend", "decide_and_act")
    workflow.add_edge("decide_and_act", "persist_run")
    workflow.add_edge("persist_run", END)

    return workflow.compile()

site_risk_agent_app = build_site_risk_graph()

def run_site_risk_agent(project_id: int, db: Session) -> Dict[str, Any]:
    """Executes the Site Risk Agent end-to-end on a project."""
    initial_state: SiteRiskState = {
        "project_id": project_id,
        "db_session": db,
        "start_time": datetime.utcnow().isoformat(),
        "observation": None,
        "open_hazards": [],
        "recent_incidents": [],
        "recent_images": [],
        "new_hazards": [],
        "new_incidents": [],
        "risk_score": 0,
        "risk_band": "Low",
        "new_alerts": [],
        "summary": "",
        "top_osha_categories": [],
        "steps": [],
        "run_id": None
    }

    final_state = site_risk_agent_app.invoke(initial_state)
    return final_state
