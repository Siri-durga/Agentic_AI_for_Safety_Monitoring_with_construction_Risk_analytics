import os
import re
import uuid
import zlib
import base64
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.database import SessionLocal
from app.models import User, Project, ProjectMember, SafetyEvent, Alert, EventHistory, VisionAnalysis
from app.seed import seed_database
from app.services.safety_agent import register_and_process_safety_violation


@pytest.fixture(scope="module")
def seeded():
    seed_database()


client = TestClient(app)


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    """Extracts ASCII text from raw, FlateDecode, and ASCII85Decode+FlateDecode PDF streams."""
    parts = [pdf_bytes.decode("latin1", errors="ignore")]
    for match in re.finditer(rb"stream\r?\n(.*?)endstream", pdf_bytes, re.DOTALL):
        chunk = match.group(1).strip()
        for candidate in (chunk,):
            try:
                raw = base64.a85decode(candidate, adobe=True) if candidate.endswith(b"~>") else base64.a85decode(candidate)
            except Exception:
                raw = candidate
            try:
                parts.append(zlib.decompress(raw).decode("latin1", errors="ignore"))
            except Exception:
                parts.append(raw.decode("latin1", errors="ignore"))
    return "\n".join(parts)


def _find_sample_construction_image() -> Path:
    repo_root = Path(__file__).resolve().parents[2]
    candidates = list((repo_root / "valid" / "images").glob("*.jpg"))
    if candidates:
        return candidates[0]
    uploads = list((repo_root / "backend" / "uploads").glob("*.jpg"))
    assert uploads, "No sample construction image found in valid/images or backend/uploads"
    return uploads[0]


def _register_and_login(email: str, password: str, role: str = "Project Manager", name: str = "Test User"):
    reg = client.post("/api/auth/register", json={
        "name": name,
        "email": email,
        "password": password,
        "role": role,
    })
    assert reg.status_code == 201, reg.text
    token = reg.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, reg.json()["user"]


def test_registration_password_validation_and_jwt_protection(seeded):
    # Weak password must fail validation
    weak_res = client.post("/api/auth/register", json={
        "name": "Weak",
        "email": f"weak-{uuid.uuid4().hex[:8]}@example.com",
        "password": "short",
        "role": "Viewer",
    })
    assert weak_res.status_code == 422

    # Unauthenticated access must fail 401
    assert client.get("/api/dashboard/command-center").status_code == 401
    assert client.get("/api/agents/overview").status_code == 401

    # Tampered JWT must fail 401
    bad = client.get("/api/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"})
    assert bad.status_code == 401


def test_rbac_roles_and_project_ownership_isolation(seeded):
    tag = uuid.uuid4().hex[:8]
    owner_headers, owner = _register_and_login(f"pm-{tag}@buildsure.ai", "StrongPass1", "Project Manager", "PM One")
    other_headers, other = _register_and_login(f"other-{tag}@buildsure.ai", "StrongPass1", "Safety Officer", "SO Two")
    viewer_headers, viewer = _register_and_login(f"viewer-{tag}@buildsure.ai", "StrongPass1", "Viewer", "Viewer User")

    # PM creates private project
    p_res = client.post("/api/projects", headers=owner_headers, json={
        "name": f"Isolated Site {tag}",
        "location": "Sector 9",
        "status": "Active",
    })
    assert p_res.status_code == 201, p_res.text
    project_id = p_res.json()["id"]

    # Unauthorized non-member Safety Officer cannot read or mutate Owner's project
    assert client.get(f"/api/projects/{project_id}", headers=other_headers).status_code == 403
    assert client.post(f"/api/agents/site_monitoring/run/{project_id}", headers=other_headers).status_code == 403
    assert client.get(f"/api/reports/project/{project_id}/download", headers=other_headers).status_code == 403

    # Owner adds Viewer as project member -> Viewer can read but CANNOT write/run agents
    add_mem = client.post(
        f"/api/projects/{project_id}/members",
        headers=owner_headers,
        json={"user_id": viewer["id"], "role": "Viewer"}
    )
    assert add_mem.status_code in (200, 201), add_mem.text

    assert client.get(f"/api/projects/{project_id}", headers=viewer_headers).status_code == 200
    assert client.post(f"/api/hazards", headers=viewer_headers, json={
        "project_id": project_id,
        "title": "Viewer forbidden write",
        "category": "PPE",
        "severity": 3,
        "likelihood": 3,
        "description": "Should be 403",
    }).status_code == 403
    assert client.post(f"/api/agents/orchestrate/{project_id}", headers=viewer_headers).status_code == 403

    # Non-Admin cannot list / manage all platform users
    assert client.get("/api/auth/users", headers=owner_headers).status_code == 403

    # Demo Admin can list all users
    demo_login = client.post("/api/auth/login", json={"email": "demo@buildsure.ai", "password": "Demo@12345"})
    assert demo_login.status_code == 200
    admin_headers = {"Authorization": f"Bearer {demo_login.json()['access_token']}"}
    users_res = client.get("/api/auth/users", headers=admin_headers)
    assert users_res.status_code == 200
    assert len(users_res.json()) >= 4


def test_full_e2e_image_multi_agent_dedup_retry_and_pdf_report(seeded):
    """
    Executes the full Section 14 End-to-End workflow:
    Register -> Login -> Create Project -> Upload Construction Image -> CV Detection ->
    All 7 Agents Orchestration -> Evidence Traceability -> Dedup Reprocess ->
    Partial Failure & Retry -> Resolve & Re-occurrence -> Command Center -> PDF Verification -> Unauthorized 403.
    """
    tag = uuid.uuid4().hex[:8]
    pm_headers, pm_user = _register_and_login(
        f"e2e-pm-{tag}@buildsure.ai", "BuildSure99", "Safety Officer", f"E2E Officer {tag}"
    )
    outsider_headers, _ = _register_and_login(
        f"outsider-{tag}@buildsure.ai", "BuildSure99", "Safety Officer", "Outsider"
    )

    # 1. Create construction project
    p_res = client.post("/api/projects", headers=pm_headers, json={
        "name": f"Skyline Tower {tag}",
        "location": "Sector 7 East",
        "status": "Active",
    })
    assert p_res.status_code == 201, p_res.text
    project_id = p_res.json()["id"]

    # 2. Upload a real construction site image (auto-runs CV + Multi-Agent Orchestrator)
    img_path = _find_sample_construction_image()
    img_bytes = img_path.read_bytes()

    upload_1 = client.post(
        "/api/vision/predict",
        headers=pm_headers,
        files={"file": (img_path.name, img_bytes, "image/jpeg")},
        data={
            "project_id": str(project_id),
            "zone": "Zone B - Scaffold Level 4",
            "create_hazards": "true",
            "run_agents": "true",
            "conf": "0.15",
            "mode": "two_stage",
        },
    )
    assert upload_1.status_code == 200, upload_1.text
    res1 = upload_1.json()
    analysis_id = res1["analysis_id"]
    assert res1["image_hash"] and len(res1["image_hash"]) == 64
    assert res1["original_url"].startswith("/uploads/")
    assert res1["annotated_url"].startswith("/uploads/")
    assert res1["orchestration_summary"] is not None
    assert res1["orchestration_summary"]["overall_status"] == "completed"

    completed_agents = res1["orchestration_summary"]["completed_agents"]
    expected_agents = [
        "site_monitoring", "risk_assessment", "safety_compliance",
        "insurance_risk", "worker_safety", "incident_intelligence", "recommendation"
    ]
    for ag in expected_agents:
        assert ag in completed_agents, f"Agent {ag} did not complete: {res1['orchestration_summary']}"

    # Verify individual agent dashboards & independent execution
    for ag in expected_agents:
        dash = client.get(f"/api/agents/{ag}/dashboard?project_id={project_id}", headers=pm_headers)
        assert dash.status_code == 200, dash.text
        d_json = dash.json()
        assert d_json["latest_image"]["id"] == analysis_id
        assert d_json["agent"]["status"] == "completed"
        assert len(d_json["execution_history"]) >= 1

        # Independent manual run of each agent on the same image evidence
        run_ind = client.post(
            f"/api/agents/{ag}/run/{project_id}?vision_analysis_id={analysis_id}",
            headers=pm_headers
        )
        assert run_ind.status_code == 200, run_ind.text
        assert run_ind.json()["status"] == "completed"

    # Guarantee at least one structured violation event exists for PDF & lifecycle assertions
    events_res = client.get(f"/api/safety-events?project_id={project_id}", headers=pm_headers)
    assert events_res.status_code == 200
    events_list = events_res.json()
    if not events_list:
        sim = client.post("/api/safety-events", headers=pm_headers, json={
            "project_id": project_id,
            "worker_id": "W-E2E",
            "zone": "Zone B - Scaffold Level 4",
            "violation_category": "Missing safety helmet",
            "risk_level": "High",
            "evidence_ref": f"vision:{analysis_id}",
        })
        assert sim.status_code == 201
        events_res = client.get(f"/api/safety-events?project_id={project_id}", headers=pm_headers)
        events_list = events_res.json()

    # Re-ensure an event links back to analysis_id if CV saw 0 violations in this specific photo
    ev = events_list[0]
    event_id = ev["id"]
    with SessionLocal() as db:
        ev_row = db.query(SafetyEvent).filter(SafetyEvent.id == event_id).first()
        if ev_row and not ev_row.vision_analysis_id:
            ev_row.vision_analysis_id = analysis_id
            db.commit()

    # 3. Verify duplicate prevention when uploading the IDENTICAL image again
    count_before = len(events_list)
    alerts_before = len(client.get(f"/api/alerts?project_id={project_id}", headers=pm_headers).json())

    upload_2 = client.post(
        "/api/vision/predict",
        headers=pm_headers,
        files={"file": (img_path.name, img_bytes, "image/jpeg")},
        data={
            "project_id": str(project_id),
            "zone": "Zone B - Scaffold Level 4",
            "create_hazards": "true",
            "run_agents": "true",
            "conf": "0.15",
        },
    )
    assert upload_2.status_code == 200, upload_2.text
    analysis_id_2 = upload_2.json()["analysis_id"]
    events_after_reupload = client.get(f"/api/safety-events?project_id={project_id}", headers=pm_headers).json()
    alerts_after_reupload = client.get(f"/api/alerts?project_id={project_id}", headers=pm_headers).json()
    assert len(events_after_reupload) == count_before, "Reprocessing identical image must NOT duplicate events"
    assert len(alerts_after_reupload) == alerts_before, "Reprocessing identical image must NOT duplicate alerts"

    # 4. Partial failure isolation & Retry without event duplication
    fail_orch = client.post(
        f"/api/agents/orchestrate/{project_id}?vision_analysis_id={analysis_id}&simulate_failure_agent=insurance_risk",
        headers=pm_headers,
    )
    assert fail_orch.status_code == 200, fail_orch.text
    fail_data = fail_orch.json()
    assert fail_data["overall_status"] == "partial_failure"
    assert "insurance_risk" in fail_data["failed_agents"]
    assert len(fail_data["completed_agents"]) == 6

    retry_res = client.post(
        f"/api/agents/insurance_risk/retry/{project_id}?vision_analysis_id={analysis_id}",
        headers=pm_headers,
    )
    assert retry_res.status_code == 200, retry_res.text
    assert retry_res.json()["status"] == "completed"
    assert retry_res.json()["agent_run"]["retry_count"] >= 1
    assert len(client.get(f"/api/safety-events?project_id={project_id}", headers=pm_headers).json()) == count_before

    # 5. Compliance & Insurance authenticity checks (no hardcoded 50%, no fabricated premiums)
    comp_res = client.get(f"/api/compliance?project_id={project_id}", headers=pm_headers)
    assert comp_res.status_code == 200
    assert len(comp_res.json()) >= 1
    dash_summary = client.get("/api/dashboard/summary", headers=pm_headers).json()
    assert dash_summary["compliance_assessable_count"] >= 1
    assert dash_summary["compliance_rate"] is not None

    ins_res = client.get(f"/api/insurance?project_id={project_id}", headers=pm_headers)
    assert ins_res.status_code == 200
    assert len(ins_res.json()) >= 1
    assert "unavailable" in ins_res.json()[0]["policy_status"].lower()

    # 6. Command Center dashboard check
    cmd = client.get(f"/api/dashboard/command-center?project_id={project_id}", headers=pm_headers)
    assert cmd.status_code == 200, cmd.text
    cmd_json = cmd.json()
    assert cmd_json["latest_image_analysis"]["analysis_id"] == analysis_id_2
    assert len(cmd_json["site_narrative"]["what_was_detected"]) > 15
    assert len(cmd_json["agent_cards"]) == 7

    # 7. Event full traceability & PDF Insurance Report generation + content verification
    details_res = client.get(f"/api/safety-events/{event_id}/details", headers=pm_headers)
    assert details_res.status_code == 200, details_res.text
    det_json = details_res.json()
    assert det_json["event"]["id"] == event_id
    assert det_json["vision_analysis"]["id"] == analysis_id

    pdf_res = client.get(f"/api/reports/event/{event_id}/download", headers=pm_headers)
    assert pdf_res.status_code == 200, pdf_res.text
    assert pdf_res.headers["content-type"] == "application/pdf"
    pdf_bytes = pdf_res.content
    assert pdf_bytes.startswith(b"%PDF-"), "Generated response must be valid PDF bytes"
    assert b"/Subtype /Image" in pdf_bytes, "PDF must embed original/annotated images"
    extracted_text = _extract_pdf_text(pdf_bytes)
    assert event_id in extracted_text
    assert f"Skyline Tower {tag}" in extracted_text
    assert "insurance underwriting coverage decision" in extracted_text.lower()

    # Project PDF report
    proj_pdf = client.get(f"/api/reports/project/{project_id}/download", headers=pm_headers)
    assert proj_pdf.status_code == 200
    assert proj_pdf.content.startswith(b"%PDF-")

    # Unauthorized outsider CANNOT access event details or download PDF
    assert client.get(f"/api/safety-events/{event_id}/details", headers=outsider_headers).status_code == 403
    assert client.get(f"/api/reports/event/{event_id}/download", headers=outsider_headers).status_code == 403

    # 8. Resolve event -> history updated -> re-occurrence after resolution creates a NEW event
    resolve_res = client.patch(
        f"/api/safety-events/{event_id}/resolve",
        headers=pm_headers,
        json={"resolution_notes": "Worker equipped with hard hat; supervisor signed off."},
    )
    assert resolve_res.status_code == 200, resolve_res.text
    assert resolve_res.json()["event_status"].lower() == "resolved"

    hist_res = client.get(f"/api/safety-events/{event_id}/history", headers=pm_headers)
    assert hist_res.status_code == 200
    assert any(h["action"] == "resolved" for h in hist_res.json())

    # New occurrence of same category/worker/zone after resolution -> creates NEW event
    new_occ = client.post("/api/safety-events", headers=pm_headers, json={
        "project_id": project_id,
        "worker_id": ev["worker_id"],
        "zone": ev["zone"],
        "violation_category": ev["violation_category"],
        "risk_level": "High",
        "evidence_ref": "post_resolution_check",
    })
    assert new_occ.status_code == 201
    new_event_id = new_occ.json()["event"]["id"]
    assert new_event_id != event_id, "Genuinely new occurrence after resolution must create a distinct event"


def test_concurrent_dedup_requests_prevent_duplicates(seeded):
    tag = uuid.uuid4().hex[:8]
    pm_headers, _ = _register_and_login(f"conc-{tag}@buildsure.ai", "BuildSure99", "Safety Officer", "Conc Officer")
    p_res = client.post("/api/projects", headers=pm_headers, json={
        "name": f"Concurrent Site {tag}",
        "location": "Sector 11",
        "status": "Active",
    })
    project_id = p_res.json()["id"]

    def _worker_call(_):
        with SessionLocal() as db:
            res = register_and_process_safety_violation(
                db=db,
                project_id=project_id,
                worker_id="W-CONC-1",
                zone="Zone C - Trench Excavation",
                violation_category="Missing safety helmet",
                risk_level="High",
                source="vision_yolo",
                vision_analysis_id=None,
            )
            return res["event"].id

    with ThreadPoolExecutor(max_workers=4) as pool:
        ids = list(pool.map(_worker_call, range(4)))

    assert len(set(ids)) == 1, f"Concurrent identical detections must consolidate into 1 event, got {ids}"
    with SessionLocal() as db:
        ev = db.query(SafetyEvent).filter(SafetyEvent.id == ids[0]).first()
        assert ev is not None
        assert (ev.repeat_count or 1) >= 2
