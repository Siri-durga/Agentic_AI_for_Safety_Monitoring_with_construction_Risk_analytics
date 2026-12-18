import time
import logging
from datetime import datetime
from typing import TypedDict, List, Dict, Any, Optional
from sqlalchemy.orm import Session
from langgraph.graph import StateGraph, END

from app.models import Project, VisionAnalysis, AnalysisSession, AgentRun
from app.agents.base import execute_agent_with_tracking
from app.agents.incident_intelligence_agent import run_incident_intelligence_agent
from app.agents.site_monitoring_agent import run_site_monitoring_agent
from app.agents.risk_assessment_agent import run_risk_assessment_agent
from app.agents.safety_compliance_agent import run_safety_compliance_agent
from app.agents.worker_safety_agent import run_worker_safety_agent
from app.agents.insurance_risk_agent import run_insurance_risk_agent
from app.agents.recommendation_agent import run_recommendation_agent

logger = logging.getLogger("central_orchestrator")

AGENT_RUNNERS = {
    "incident_intelligence": run_incident_intelligence_agent,
    "site_monitoring": run_site_monitoring_agent,
    "risk_assessment": run_risk_assessment_agent,
    "safety_compliance": run_safety_compliance_agent,
    "worker_safety": run_worker_safety_agent,
    "insurance_risk": run_insurance_risk_agent,
    "recommendation": run_recommendation_agent,
}

ORDERED_AGENTS = [
    "incident_intelligence",
    "site_monitoring",
    "risk_assessment",
    "safety_compliance",
    "worker_safety",
    "insurance_risk",
    "recommendation",
]


class OrchestratorState(TypedDict):
    project_id: int
    vision_analysis_id: Optional[int]
    analysis_session_id: Optional[str]
    db_session: Any
    parent_run_id: Optional[int]
    agents_to_run: List[str]
    simulate_failure_agent: Optional[str]
    agent_results: Dict[str, Dict[str, Any]]
    completed_agents: List[str]
    failed_agents: List[str]
    overall_status: str
    unified_risk_score: int
    summary: str
    start_ts: float


def _node_prepare(state: OrchestratorState) -> Dict[str, Any]:
    db: Session = state["db_session"]
    project_id = state["project_id"]
    vision_analysis_id = state.get("vision_analysis_id")
    analysis_session_id = state.get("analysis_session_id")

    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    analysis = None
    if vision_analysis_id is not None:
        analysis = db.query(VisionAnalysis).filter(
            VisionAnalysis.id == vision_analysis_id,
            VisionAnalysis.project_id == project_id
        ).first()
        if not analysis:
            raise ValueError(f"VisionAnalysis #{vision_analysis_id} does not belong to Project #{project_id}.")
    elif analysis_session_id:
        analysis = db.query(VisionAnalysis).filter(
            VisionAnalysis.analysis_session_id == analysis_session_id,
            VisionAnalysis.project_id == project_id
        ).first()
        if not analysis:
            raise ValueError(f"Session '{analysis_session_id}' does not belong to Project #{project_id}.")
        vision_analysis_id = analysis.id

    if analysis:
        analysis_session_id = analysis.analysis_session_id
        analysis.orchestration_status = "running"
        if not analysis.analysis_started_at:
            analysis.analysis_started_at = datetime.utcnow()
        sess = db.query(AnalysisSession).filter(AnalysisSession.vision_analysis_id == analysis.id).first()
        if sess:
            sess.status = "running"
            if not sess.analysis_started_at:
                sess.analysis_started_at = analysis.analysis_started_at
        db.commit()

    parent_run = AgentRun(
        project_id=project_id,
        vision_analysis_id=vision_analysis_id,
        analysis_session_id=analysis_session_id,
        agent_name="central_orchestrator",
        started_at=datetime.utcnow(),
        status="running",
        risk_score=0,
        hazards_found=0
    )
    db.add(parent_run)
    db.commit()
    db.refresh(parent_run)

    return {
        "vision_analysis_id": vision_analysis_id,
        "analysis_session_id": analysis_session_id,
        "parent_run_id": parent_run.id,
        "agent_results": {},
        "completed_agents": [],
        "failed_agents": [],
        "start_ts": time.perf_counter(),
    }


def _make_agent_node(agent_name: str):
    def _node(state: OrchestratorState) -> Dict[str, Any]:
        agents_to_run = state.get("agents_to_run") or ORDERED_AGENTS
        if agent_name not in agents_to_run:
            return {}

        db: Session = state["db_session"]
        project_id = state["project_id"]
        vision_analysis_id = state.get("vision_analysis_id")
        parent_run_id = state.get("parent_run_id")
        results = dict(state.get("agent_results") or {})
        completed = list(state.get("completed_agents") or [])
        failed = list(state.get("failed_agents") or [])

        def _runner(session, pid, vaid, run_id):
            if state.get("simulate_failure_agent") == agent_name:
                raise RuntimeError(f"Simulated fault in {agent_name} for resilience testing")
            return AGENT_RUNNERS[agent_name](session, pid, vaid, run_id)

        res = execute_agent_with_tracking(
            db=db,
            agent_name=agent_name,
            project_id=project_id,
            vision_analysis_id=vision_analysis_id,
            runner_fn=_runner,
            parent_run_id=parent_run_id
        )

        results[agent_name] = {
            "run_id": res["agent_run"].id,
            "status": res["status"],
            "duration_ms": res["agent_run"].duration_ms,
            "summary": res["agent_run"].summary,
            "error": res["error"],
            "output": res["output"],
        }
        if res["status"] == "completed":
            completed.append(agent_name)
        else:
            failed.append(agent_name)

        return {
            "agent_results": results,
            "completed_agents": completed,
            "failed_agents": failed,
        }

    return _node


def _node_finalize(state: OrchestratorState) -> Dict[str, Any]:
    db: Session = state["db_session"]
    parent_run_id = state["parent_run_id"]
    vision_analysis_id = state.get("vision_analysis_id")
    completed = state.get("completed_agents") or []
    failed = state.get("failed_agents") or []
    results = state.get("agent_results") or {}

    if not failed and completed:
        overall_status = "completed"
    elif completed and failed:
        overall_status = "partial_failure"
    else:
        overall_status = "failed"

    risk_out = results.get("risk_assessment", {}).get("output", {})
    unified_score = int(risk_out.get("risk_score", 0) or 0)
    total_findings = sum(
        int((r.get("output") or {}).get("findings_count", 0) or 0)
        for r in results.values()
    )

    summary = (
        f"Orchestration {overall_status}: {len(completed)} agent(s) completed, "
        f"{len(failed)} failed. Unified project risk score: {unified_score}/100."
    )

    duration_ms = int((time.perf_counter() - state["start_ts"]) * 1000)

    parent_run = db.query(AgentRun).filter(AgentRun.id == parent_run_id).first()
    if parent_run:
        parent_run.finished_at = datetime.utcnow()
        parent_run.duration_ms = duration_ms
        parent_run.status = overall_status
        parent_run.summary = summary
        parent_run.risk_score = unified_score
        parent_run.hazards_found = total_findings
        parent_run.output_payload = {
            "completed_agents": completed,
            "failed_agents": failed,
            "agent_results": {
                k: {
                    "run_id": v["run_id"],
                    "status": v["status"],
                    "duration_ms": v["duration_ms"],
                    "summary": v["summary"],
                    "error": v["error"],
                }
                for k, v in results.items()
            },
        }
        if failed:
            parent_run.error_message = f"Failed agents: {', '.join(failed)}"

    completed_at = datetime.utcnow()
    if vision_analysis_id:
        analysis = db.query(VisionAnalysis).filter(VisionAnalysis.id == vision_analysis_id).first()
        if analysis:
            analysis.orchestration_status = overall_status
            analysis.analysis_completed_at = completed_at
        sess = db.query(AnalysisSession).filter(AnalysisSession.vision_analysis_id == vision_analysis_id).first()
        if sess:
            sess.status = overall_status
            sess.analysis_completed_at = completed_at
            sess.summary = summary

    db.commit()

    return {
        "overall_status": overall_status,
        "unified_risk_score": unified_score,
        "summary": summary,
    }


def build_orchestrator_graph():
    graph = StateGraph(OrchestratorState)
    graph.add_node("prepare", _node_prepare)
    for agent_name in ORDERED_AGENTS:
        graph.add_node(agent_name, _make_agent_node(agent_name))
    graph.add_node("finalize", _node_finalize)

    graph.set_entry_point("prepare")
    prev = "prepare"
    for agent_name in ORDERED_AGENTS:
        graph.add_edge(prev, agent_name)
        prev = agent_name
    graph.add_edge(prev, "finalize")
    graph.add_edge("finalize", END)

    return graph.compile()


orchestrator_app = build_orchestrator_graph()


def run_central_orchestration(
    db: Session,
    project_id: int,
    vision_analysis_id: Optional[int] = None,
    analysis_session_id: Optional[str] = None,
    agents_to_run: Optional[List[str]] = None,
    simulate_failure_agent: Optional[str] = None
) -> Dict[str, Any]:
    """Executes the full LangGraph multi-agent orchestration pipeline strictly scoped to a project & image session."""
    initial: OrchestratorState = {
        "project_id": project_id,
        "vision_analysis_id": vision_analysis_id,
        "analysis_session_id": analysis_session_id,
        "db_session": db,
        "parent_run_id": None,
        "agents_to_run": agents_to_run or ORDERED_AGENTS,
        "simulate_failure_agent": simulate_failure_agent,
        "agent_results": {},
        "completed_agents": [],
        "failed_agents": [],
        "overall_status": "running",
        "unified_risk_score": 0,
        "summary": "",
        "start_ts": time.perf_counter(),
    }
    return orchestrator_app.invoke(initial)


def retry_single_agent(
    db: Session,
    agent_name: str,
    project_id: int,
    vision_analysis_id: Optional[int] = None
) -> Dict[str, Any]:
    """Retries a single named agent on a specific project & image without duplicating prior events or changing uploaded_at."""
    if agent_name not in AGENT_RUNNERS:
        raise ValueError(f"Unknown agent '{agent_name}'.")

    last_run_q = db.query(AgentRun).filter(
        AgentRun.project_id == project_id,
        AgentRun.agent_name == agent_name
    )
    if vision_analysis_id is not None:
        last_run_q = last_run_q.filter(AgentRun.vision_analysis_id == vision_analysis_id)
    last_run = last_run_q.order_by(AgentRun.started_at.desc()).first()
    next_retry = (last_run.retry_count + 1) if last_run else 1

    res = execute_agent_with_tracking(
        db=db,
        agent_name=agent_name,
        project_id=project_id,
        vision_analysis_id=vision_analysis_id,
        runner_fn=AGENT_RUNNERS[agent_name],
        retry_count=next_retry
    )

    # Refresh VisionAnalysis & AnalysisSession orchestration_status if all latest agents succeeded
    if vision_analysis_id and res["status"] == "completed":
        analysis = db.query(VisionAnalysis).filter(VisionAnalysis.id == vision_analysis_id).first()
        if analysis:
            still_failed = False
            for a_name in ORDERED_AGENTS:
                latest_a = db.query(AgentRun).filter(
                    AgentRun.vision_analysis_id == vision_analysis_id,
                    AgentRun.agent_name == a_name
                ).order_by(AgentRun.started_at.desc()).first()
                if latest_a and latest_a.status == "failed":
                    still_failed = True
                    break
            if not still_failed:
                completed_at = datetime.utcnow()
                analysis.orchestration_status = "completed"
                analysis.analysis_completed_at = completed_at
                sess = db.query(AnalysisSession).filter(AnalysisSession.vision_analysis_id == vision_analysis_id).first()
                if sess:
                    sess.status = "completed"
                    sess.analysis_completed_at = completed_at
                db.commit()

    return res
