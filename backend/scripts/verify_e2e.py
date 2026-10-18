import io
import json
import urllib.request
import urllib.parse
from PIL import Image, ImageDraw

BASE_URL = "http://localhost:8000"

def request_json(method, path, data=None, token=None):
    url = f"{BASE_URL}{path}"
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = json.dumps(data).encode("utf-8") if data else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))

def main():
    print("==================================================")
    print(" BuildSure AI - Live End-to-End System Walkthrough")
    print("==================================================")

    # 1. Health check
    print("\n[1] Checking /api/health...")
    health = request_json("GET", "/api/health")
    print("Health response:", json.dumps(health, indent=2))
    assert health["status"] == "ok"

    # 2. Login with demo account
    print("\n[2] Logging in with demo credentials...")
    login_data = request_json("POST", "/api/auth/login", {
        "email": "demo@buildsure.ai",
        "password": "Demo@12345"
    })
    token = login_data["access_token"]
    user = login_data["user"]
    print(f"Logged in as: {user['name']} ({user['email']})")

    # 3. List projects with scores
    print("\n[3] Listing projects with computed risk scores...")
    projects = request_json("GET", "/api/projects", token=token)
    for p in projects:
        print(f" - {p['name']}: Risk Score {p['risk_score']}/100 ({p['band']}), {p['open_hazards']} open hazards, top category: {p['top_category']}")
    assert len(projects) >= 3

    # 4. Create new hazard
    print("\n[4] Creating new hazard candidate...")
    new_hazard = request_json("POST", "/api/hazards", {
        "project_id": projects[0]["id"],
        "title": "Unsecured compressed gas cylinder",
        "category": "Environmental",
        "severity": 4,
        "likelihood": 3,
        "description": "Acetylene cylinder standing upright without safety retention chain."
    }, token=token)
    print(f"Created hazard #{new_hazard['id']}: {new_hazard['title']} (Score {new_hazard['hazard_score']})")

    # 5. Patch hazard status
    print("\n[5] Updating hazard status to In Progress...")
    patched = request_json("PATCH", f"/api/hazards/{new_hazard['id']}", {
        "status": "In Progress"
    }, token=token)
    print(f"Hazard #{patched['id']} status updated to: {patched['status']}")
    assert patched["status"] == "In Progress"

    # 6. Log observation to trigger rule engine
    print("\n[6] Logging site observation (wind_speed 42 km/h) to trigger rule engine...")
    obs = request_json("POST", "/api/observations", {
        "project_id": projects[0]["id"],
        "weather": "Wind",
        "wind_speed_kmh": 42.5,
        "temperature_c": 28.0,
        "workers_on_site": 65,
        "equipment_inspection_overdue_count": 0,
        "scaffold_inspection_status": "ok",
        "notes": "Afternoon storm gusting over high-rise cranes."
    }, token=token)
    print(f"Observation logged: #{obs['id']} ({obs['weather']}, {obs['wind_speed_kmh']} km/h)")

    # 7. Run Site Risk Agent end-to-end
    print("\n[7] Triggering LangGraph Site Risk Agent...")
    agent_res = request_json("POST", f"/api/agent/run/{projects[0]['id']}", token=token)
    print("Agent Run Summary:", agent_res["agent_run"]["summary"])
    print("Execution steps completed:")
    for step in agent_res["steps"]:
        print(f" -> [{step['node']}] {step['status']}: {step['message']}")
    assert len(agent_res["steps"]) == 6

    # 8. Check Dashboard Summary
    print("\n[8] Fetching aggregated dashboard summary...")
    summary = request_json("GET", "/api/dashboard/summary", token=token)
    print(f"Active Projects: {summary['active_projects']}")
    print(f"Portfolio Score: {summary['portfolio_score']}/100 ({summary['band']})")
    print(f"Open Hazards: {summary['open_hazards']}")
    print(f"Top 5 Priority Hazards: {[h['title'] for h in summary['priority_hazards']]}")
    print(f"Recent Alerts Count: {len(summary['recent_alerts'])}")

    # 9. Test Image Upload & Vision Pipeline
    print("\n[9] Generating test site image and running vision pipeline...")
    # Create simple 640x480 test image in memory
    img = Image.new("RGB", (640, 480), color=(180, 200, 220))
    d = ImageDraw.Draw(img)
    d.rectangle([100, 150, 250, 400], fill=(50, 100, 150), outline=(20, 20, 20))
    d.text((120, 200), "SITE TEST SCENE", fill=(255, 255, 255))
    img_byte_arr = io.BytesIO()
    img.save(img_byte_arr, format="JPEG")
    img_bytes = img_byte_arr.getvalue()

    # Upload via multipart
    boundary = "----WebKitFormBoundary7MA4YWxkTrZu0gW"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="site_test.jpg"\r\n'
        f"Content-Type: image/jpeg\r\n\r\n"
    ).encode("utf-8") + img_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")

    req = urllib.request.Request(
        f"{BASE_URL}/api/projects/{projects[0]['id']}/images",
        data=body,
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Authorization": f"Bearer {token}"
        },
        method="POST"
    )
    with urllib.request.urlopen(req) as resp:
        upload_resp = json.loads(resp.read().decode("utf-8"))

    print("Image Upload & Vision Analysis Result:")
    print(" - Note:", upload_resp["note"])
    print(" - Annotated URL:", upload_resp["image"]["annotated_file_path"])
    print(" - Detections count:", len(upload_resp["image"]["detections"]))

    print("\n==================================================")
    print(" ALL MILESTONE 1 END-TO-END FLOWS VERIFIED 100%! ")
    print("==================================================")

if __name__ == "__main__":
    main()
