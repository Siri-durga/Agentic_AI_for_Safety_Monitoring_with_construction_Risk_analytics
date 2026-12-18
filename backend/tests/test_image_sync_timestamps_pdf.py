import re
import uuid
import zlib
import base64
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.database import SessionLocal
from app.models import (
    AgentRun, AgentFinding, SafetyEvent, ComplianceAssessment,
    InsuranceAssessment, Recommendation, VisionAnalysis
)
from app.seed import seed_database


@pytest.fixture(scope="module")
def seeded():
    seed_database()


client = TestClient(app)


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    parts = [pdf_bytes.decode("latin1", errors="ignore")]
    for match in re.finditer(rb"stream\r?\n(.*?)endstream", pdf_bytes, re.DOTALL):
        chunk = match.group(1).strip()
        try:
            raw = base64.a85decode(chunk, adobe=True) if chunk.endswith(b"~>") else base64.a85decode(chunk)
        except Exception:
            raw = chunk
        try:
            parts.append(zlib.decompress(raw).decode("latin1", errors="ignore"))
        except Exception:
            parts.append(raw.decode("latin1", errors="ignore"))
    return "\n".join(parts)


def _sample_images():
    repo_root = Path(__file__).resolve().parents[2]
    imgs = sorted((repo_root / "valid" / "images").glob("*.jpg"))
    assert len(imgs) >= 2, "Expected at least 2 distinct sample images in valid/images"
    return imgs[0], imgs[1]


def _register_user(prefix: str, role: str = "Safety Officer"):
    tag = uuid.uuid4().hex[:8]
    res = client.post("/api/auth/register", json={
        "name": f"{prefix}-{tag}",
        "email": f"{prefix}-{tag}@buildsure.ai",
        "password": "StrongPass99",
        "role": role,
    })
    assert res.status_code == 201, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, res.json()["user"]


def _create_project(headers, name: str):
    res = client.post("/api/projects", headers=headers, json={
        "name": name,
        "location": "Sector 5",
        "status": "Active",
    })
    assert res.status_code == 201, res.text
    return res.json()["id"]


def _upload_image(headers, project_id: int, img_path: Path, zone: str):
    res = client.post(
        "/api/vision/predict",
        headers=headers,
        files={"file": (img_path.name, img_path.read_bytes(), "image/jpeg")},
        data={
            "project_id": str(project_id),
            "zone": zone,
            "create_hazards": "true",
            "run_agents": "true",
            "conf": "0.15",
            "mode": "two_stage",
        },
    )
    assert res.status_code == 200, res.text
    return res.json()


def _ensure_event_for_analysis(headers, project_id: int, analysis_id: int, session_id: str, zone: str, worker_id: str, category: str):
    events = client.get(f"/api/safety-events?project_id={project_id}", headers=headers).json()
    matched = [e for e in events if e.get("vision_analysis_id") == analysis_id]
    if matched:
        return matched[0]
    sim = client.post("/api/safety-events", headers=headers, json={
        "project_id": project_id,
        "worker_id": worker_id,
        "zone": zone,
        "violation_category": category,
        "risk_level": "High",
        "evidence_ref": f"vision:{analysis_id}",
    })
    assert sim.status_code == 201, sim.text
    ev_id = sim.json()["event"]["id"]
    with SessionLocal() as db:
        ev = db.query(SafetyEvent).filter(SafetyEvent.id == ev_id).first()
        ev.vision_analysis_id = analysis_id
        ev.analysis_session_id = session_id
        db.commit()
    return client.get(f"/api/safety-events/{ev_id}", headers=headers).json()


def test_a_and_e_single_image_session_and_timestamp_consistency(seeded):
    """TEST A & TEST E: Single image upload creates 1 session, binds all 7 agents, syncs dashboards & timestamps."""
    headers, _ = _register_user("test-a")
    project_id = _create_project(headers, f"Project Test A {uuid.uuid4().hex[:6]}")
    img_a, _ = _sample_images()

    up_a = _upload_image(headers, project_id, img_a, "Zone A - Crane Bay")
    va_id = up_a["analysis_id"]
    uid_a = up_a["image_uid"]
    sess_a = up_a["analysis_session_id"]
    uploaded_at = up_a["uploaded_at"]

    assert uid_a.startswith("IMG-")
    assert sess_a.startswith("SESSION-")
    assert uploaded_at.endswith("Z")
    assert up_a["analysis_started_at"].endswith("Z")
    assert up_a["analysis_completed_at"].endswith("Z")
    assert len(up_a["orchestration_summary"]["completed_agents"]) == 7

    # Verify DB AgentRuns & Findings share exact vision_analysis_id and analysis_session_id
    with SessionLocal() as db:
        runs = db.query(AgentRun).filter(
            AgentRun.vision_analysis_id == va_id,
            AgentRun.agent_name != "central_orchestrator"
        ).all()
        assert len(runs) == 7
        assert all(r.analysis_session_id == sess_a for r in runs)
        findings = db.query(AgentFinding).filter(AgentFinding.vision_analysis_id == va_id).all()
        assert all(f.analysis_session_id == sess_a for f in findings)

    # Central Dashboard displays Image A
    cc = client.get(f"/api/dashboard/command-center?vision_analysis_id={va_id}", headers=headers).json()
    assert cc["selected_image_analysis"]["analysis_id"] == va_id
    assert cc["selected_image_analysis"]["image_uid"] == uid_a
    assert cc["selected_image_analysis"]["analysis_session_id"] == sess_a
    assert cc["selected_image_analysis"]["uploaded_at"] == uploaded_at

    # TEST E: Compare uploaded_at across Image History, Individual Agent Dashboard, Event Details, Readiness, PDF
    hist = client.get(f"/api/vision/history?project_id={project_id}", headers=headers).json()
    hist_item = next(h for h in hist if h["id"] == va_id)
    assert hist_item["uploaded_at"] == uploaded_at

    mon_dash = client.get(f"/api/agents/site_monitoring/dashboard?vision_analysis_id={va_id}", headers=headers).json()
    assert mon_dash["selected_image"]["uploaded_at"] == uploaded_at
    assert mon_dash["selected_image"]["analysis_session_id"] == sess_a

    ev = _ensure_event_for_analysis(headers, project_id, va_id, sess_a, "Zone A - Crane Bay", "W-TEST-A", "Missing safety helmet")
    ev_det = client.get(f"/api/safety-events/{ev['id']}/details", headers=headers).json()
    assert ev_det["vision_analysis"]["uploaded_at"] == uploaded_at
    assert ev_det["vision_analysis"]["analysis_session_id"] == sess_a

    readiness = client.get(f"/api/reports/event/{ev['id']}/readiness", headers=headers).json()
    assert readiness["is_ready"] is True
    assert readiness["uploaded_at"] == uploaded_at
    assert readiness["analysis_session_id"] == sess_a

    pdf_res = client.get(f"/api/reports/event/{ev['id']}/download", headers=headers)
    assert pdf_res.status_code == 200
    pdf_txt = _extract_pdf_text(pdf_res.content)
    assert uid_a in pdf_txt
    assert sess_a in pdf_txt
    assert uploaded_at in pdf_txt
    assert ev["id"] in pdf_txt


def test_b_multiple_images_strict_isolation(seeded):
    """TEST B: Uploading Image B never contaminates Image A results/dashboards/PDFs and vice versa."""
    headers, _ = _register_user("test-b")
    project_id = _create_project(headers, f"Project Test B {uuid.uuid4().hex[:6]}")
    img_a, img_b = _sample_images()

    up_a = _upload_image(headers, project_id, img_a, "Zone A - North Scaffold")
    va_a, uid_a, sess_a = up_a["analysis_id"], up_a["image_uid"], up_a["analysis_session_id"]
    ev_a = _ensure_event_for_analysis(headers, project_id, va_a, sess_a, "Zone A - North Scaffold", "W-IMG-A", "Missing safety helmet")

    up_b = _upload_image(headers, project_id, img_b, "Zone B - South Excavation")
    va_b, uid_b, sess_b = up_b["analysis_id"], up_b["image_uid"], up_b["analysis_session_id"]
    ev_b = _ensure_event_for_analysis(headers, project_id, va_b, sess_b, "Zone B - South Excavation", "W-IMG-B", "Missing safety vest")

    assert va_a != va_b
    assert sess_a != sess_b
    assert ev_a["id"] != ev_b["id"]

    # Every agent dashboard queried with Image A must show ONLY Image A findings & events
    agents = [
        "site_monitoring", "risk_assessment", "safety_compliance",
        "insurance_risk", "worker_safety", "incident_intelligence", "recommendation"
    ]
    for ag in agents:
        dash_a = client.get(f"/api/agents/{ag}/dashboard?vision_analysis_id={va_a}", headers=headers).json()
        assert dash_a["selected_image"]["id"] == va_a
        assert dash_a["selected_image"]["analysis_session_id"] == sess_a
        assert all(f["vision_analysis_id"] == va_a for f in dash_a["findings"])
        assert all(e["vision_analysis_id"] == va_a for e in dash_a["associated_events"])
        assert all(r["vision_analysis_id"] == va_a for r in dash_a["execution_history"])

        dash_b = client.get(f"/api/agents/{ag}/dashboard?vision_analysis_id={va_b}", headers=headers).json()
        assert dash_b["selected_image"]["id"] == va_b
        assert dash_b["selected_image"]["analysis_session_id"] == sess_b
        assert all(f["vision_analysis_id"] == va_b for f in dash_b["findings"])
        assert all(e["vision_analysis_id"] == va_b for e in dash_b["associated_events"])
        assert all(r["vision_analysis_id"] == va_b for r in dash_b["execution_history"])

    # Separate PDF reports contain ONLY their own session & image IDs and NOT the other image
    pdf_a_txt = _extract_pdf_text(client.get(f"/api/reports/event/{ev_a['id']}/download", headers=headers).content)
    pdf_b_txt = _extract_pdf_text(client.get(f"/api/reports/event/{ev_b['id']}/download", headers=headers).content)

    assert sess_a in pdf_a_txt and uid_a in pdf_a_txt
    assert sess_b not in pdf_a_txt and ev_b["id"] not in pdf_a_txt

    assert sess_b in pdf_b_txt and uid_b in pdf_b_txt
    assert sess_a not in pdf_b_txt and ev_a["id"] not in pdf_b_txt


def test_c_retry_preserves_session_events_and_upload_timestamp(seeded):
    """TEST C: Failed agent retry keeps original session ID, no duplicate events, and unchanged uploaded_at."""
    headers, _ = _register_user("test-c")
    project_id = _create_project(headers, f"Project Test C {uuid.uuid4().hex[:6]}")
    img_a, _ = _sample_images()

    up = _upload_image(headers, project_id, img_a, "Zone C - Staging")
    va_id, sess_id, orig_uploaded_at = up["analysis_id"], up["analysis_session_id"], up["uploaded_at"]
    ev_c = _ensure_event_for_analysis(headers, project_id, va_id, sess_id, "Zone C - Staging", "W-RET-1", "Missing safety helmet")
    events_count_before = len(client.get(f"/api/safety-events?project_id={project_id}", headers=headers).json())

    # Simulate partial failure of insurance_risk
    orch = client.post(
        f"/api/agents/orchestrate/{project_id}?vision_analysis_id={va_id}&simulate_failure_agent=insurance_risk",
        headers=headers
    )
    assert orch.status_code == 200
    assert orch.json()["overall_status"] == "partial_failure"

    # Retry failed agent
    retry = client.post(
        f"/api/agents/insurance_risk/retry/{project_id}?vision_analysis_id={va_id}",
        headers=headers
    )
    assert retry.status_code == 200
    ret_data = retry.json()
    assert ret_data["status"] == "completed"
    assert ret_data["agent_run"]["analysis_session_id"] == sess_id

    # Verify events did not duplicate & uploaded_at remained identical even after PDF regeneration
    events_count_after = len(client.get(f"/api/safety-events?project_id={project_id}", headers=headers).json())
    assert events_count_after == events_count_before

    va_after = client.get(f"/api/vision/{va_id}", headers=headers).json()
    assert va_after["uploaded_at"] == orig_uploaded_at

    _ = client.get(f"/api/reports/event/{ev_c['id']}/download?regenerate=true", headers=headers)
    va_after_pdf = client.get(f"/api/vision/{va_id}", headers=headers).json()
    assert va_after_pdf["uploaded_at"] == orig_uploaded_at


def test_d_cross_user_isolation(seeded):
    """TEST D: User B cannot access User A's image, agent dashboards, events, readiness, or PDF reports."""
    headers_a, _ = _register_user("user-a")
    headers_b, _ = _register_user("user-b")

    project_a = _create_project(headers_a, f"Private Site A {uuid.uuid4().hex[:6]}")
    img_a, _ = _sample_images()
    up_a = _upload_image(headers_a, project_a, img_a, "Zone A - Restricted")
    va_a, sess_a = up_a["analysis_id"], up_a["analysis_session_id"]
    ev_a = _ensure_event_for_analysis(headers_a, project_a, va_a, sess_a, "Zone A - Restricted", "W-SEC-1", "Missing safety helmet")

    # User B must receive 403 Forbidden on every resource belonging to User A
    assert client.get(f"/api/vision/{va_a}", headers=headers_b).status_code == 403
    assert client.get(f"/api/dashboard/command-center?vision_analysis_id={va_a}", headers=headers_b).status_code == 403
    assert client.get(f"/api/agents/site_monitoring/dashboard?vision_analysis_id={va_a}", headers=headers_b).status_code == 403
    assert client.get(f"/api/agents/overview?vision_analysis_id={va_a}", headers=headers_b).status_code == 403
    assert client.get(f"/api/safety-events/{ev_a['id']}/details", headers=headers_b).status_code == 403
    assert client.get(f"/api/reports/event/{ev_a['id']}/readiness", headers=headers_b).status_code == 403
    assert client.get(f"/api/reports/event/{ev_a['id']}/download", headers=headers_b).status_code == 403
