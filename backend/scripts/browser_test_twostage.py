import os
import sys
import time
import shutil
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
import urllib.request

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
FRONTEND_DIR = PROJECT_ROOT / "frontend"
UPLOADS_DIR = BACKEND_DIR / "uploads"
ARTIFACT_DIR = Path(r"C:\Users\SIRI\.gemini\antigravity\brain\d9c7df73-361a-4637-b3e5-5c27ef2bbc6d")

BACKEND_PORT = 8001
FRONTEND_PORT = 5173

def is_server_listening(url):
    try:
        req = urllib.request.urlopen(url, timeout=3)
        return req.getcode() == 200
    except Exception:
        return False

def run_twostage_browser_test():
    print("=" * 70)
    print(" Running BuildSure AI - Two-Stage Browser Test & Proof Capture ")
    print("=" * 70)

    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)

    backend_proc = None
    frontend_proc = None

    # 1. Start backend on port 8001
    backend_url = f"http://127.0.0.1:{BACKEND_PORT}/api/health"
    if not is_server_listening(backend_url):
        print(f"Starting backend server on port {BACKEND_PORT}...")
        env = os.environ.copy()
        env["PYTHONPATH"] = str(BACKEND_DIR)
        python_exe = sys.executable
        backend_proc = subprocess.Popen(
            [python_exe, "-m", "uvicorn", "app.main:app", "--port", str(BACKEND_PORT)],
            cwd=str(BACKEND_DIR),
            env=env
        )

        for attempt in range(20):
            time.sleep(1)
            if is_server_listening(backend_url):
                print(f"[OK] Backend active and responding on port {BACKEND_PORT}!")
                break
        else:
            raise RuntimeError(f"Backend failed to respond on port {BACKEND_PORT}")

    # 2. Check frontend
    frontend_url = f"http://127.0.0.1:{FRONTEND_PORT}/"
    if not is_server_listening(frontend_url):
        print(f"Starting frontend Vite server on port {FRONTEND_PORT}...")
        npm_cmd = "npm.cmd" if sys.platform.startswith("win") else "npm"
        frontend_proc = subprocess.Popen(
            [npm_cmd, "run", "dev", "--", "--port", str(FRONTEND_PORT), "--host"],
            cwd=str(FRONTEND_DIR),
            shell=True
        )
        for attempt in range(15):
            time.sleep(1)
            if is_server_listening(frontend_url):
                print(f"[OK] Frontend active and responding on port {FRONTEND_PORT}!")
                break

    test_images = [
        PROJECT_ROOT / "test" / "images" / "000005_jpg.rf.c613c066b79795d219855aca269760e6.jpg",
        PROJECT_ROOT / "test" / "images" / "002551_jpg.rf.b09484b130c1587abfa8365c3d774bf1.jpg",
        PROJECT_ROOT / "test" / "images" / "004063_jpg.rf.6ecc587c20a87ec176841aea39b8f5db.jpg"
    ]

    for p in test_images:
        if not p.exists():
            raise FileNotFoundError(f"Test image not found: {p}")

    screenshots = []

    try:
        with sync_playwright() as p:
            print("\nLaunching headless Edge browser...")
            browser = p.chromium.launch(channel="msedge", headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 1080})
            page = context.new_page()

            # 1. Login
            print("[Step 1] Navigating to login page...")
            page.goto(f"http://127.0.0.1:{FRONTEND_PORT}/login", wait_until="networkidle")
            page.wait_for_selector('input[type="email"]', timeout=15000)

            print("Entering credentials...")
            page.fill('input[type="email"]', "demo@buildsure.ai")
            page.fill('input[type="password"]', "Demo@12345")
            page.click('button[type="submit"]')

            print("Waiting for workspace navigation...")
            page.wait_for_url("**/app**", timeout=15000)
            print("Successfully authenticated!")

            # 2. Go to AI Vision
            print("\n[Step 2] Navigating to AI Vision page...")
            page.goto(f"http://127.0.0.1:{FRONTEND_PORT}/app/vision", wait_until="networkidle")
            page.wait_for_selector('text=AI Vision Intelligence', timeout=15000)

            # 3. Upload & verify 3 test images
            for idx, img_path in enumerate(test_images, 1):
                print(f"\n[Test Image {idx}/3] Uploading {img_path.name}...")

                file_input = page.locator('input[type="file"]')
                file_input.set_input_files(str(img_path))
                time.sleep(1)

                analyze_btn = page.locator('button:has-text("Analyze Site Image")')
                analyze_btn.click()

                print(f"Waiting for two-stage inference on Image {idx}...")
                page.wait_for_selector('text=Visual Inspection Analysis', timeout=45000)
                time.sleep(2)

                shot_name = f"twostage_browser_test_{idx}.png"
                shot_path = UPLOADS_DIR / shot_name
                page.screenshot(path=str(shot_path), full_page=True)
                print(f"[OK] Captured full-page screenshot: {shot_path}")

                # Copy to artifact directory
                art_shot = ARTIFACT_DIR / shot_name
                shutil.copy2(shot_path, art_shot)
                screenshots.append(art_shot)

            print("\nAll 3 test images verified with Two-Stage visual detection!")

    finally:
        if backend_proc:
            backend_proc.terminate()
        if frontend_proc:
            frontend_proc.terminate()

    print("\n" + "=" * 70)
    print(" Completed Browser Test! Saved Artifacts:")
    for s in screenshots:
        print(f"  - {s}")
    print("=" * 70)

if __name__ == "__main__":
    run_twostage_browser_test()
