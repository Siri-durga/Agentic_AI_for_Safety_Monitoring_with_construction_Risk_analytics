import os
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

def run_browser_test():
    print("=" * 60)
    print(" Running BuildSure AI - AI Vision End-to-End Browser Test ")
    print("=" * 60)

    project_root = Path(__file__).resolve().parent.parent.parent
    uploads_dir = project_root / "backend" / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)

    screenshot_ppe = uploads_dir / "browser_test_result_ppe.png"
    screenshot_fallback = uploads_dir / "browser_test_result_fallback.png"

    with sync_playwright() as p:
        print("Launching Edge browser...")
        browser = p.chromium.launch(channel="msedge", headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 960})
        page = context.new_page()

        # 1. Login
        print("\n[Step 1] Navigating to http://127.0.0.1:5173/login...")
        page.goto("http://127.0.0.1:5173/login", wait_until="networkidle")
        page.wait_for_selector('input[type="email"]')

        print("Entering credentials...")
        page.fill('input[type="email"]', "demo@buildsure.ai")
        page.fill('input[type="password"]', "Demo@12345")
        page.click('button[type="submit"]')

        # 2. Wait for workspace to load
        print("Waiting for workspace navigation...")
        page.wait_for_url("**/app**", timeout=10000)
        print("Successfully logged in!")

        # 3. Navigate to AI Vision
        print("\n[Step 2] Navigating to AI Vision page...")
        page.goto("http://127.0.0.1:5173/app/vision", wait_until="networkidle")
        page.wait_for_selector("text=AI Vision Intelligence", timeout=10000)
        print("AI Vision page loaded successfully!")

        # Check model status banner
        page.wait_for_selector("text=Custom PPE Model Loaded", timeout=10000)
        print("Confirmed: Top banner displays 'Custom PPE Model Loaded'!")

        # 4. Upload dataset image
        test_img = project_root / "train" / "images" / "-1975-_png_jpg.rf.c52c58310aa9429180e55d02de1ac993.jpg"
        if not test_img.exists():
            test_img = next((project_root / "train" / "images").glob("*.jpg"))
        print(f"\n[Step 3] Uploading site photo: {test_img.name}...")

        file_input = page.locator('input[type="file"]')
        file_input.set_input_files(str(test_img))
        page.wait_for_timeout(1000)

        # Click Analyze
        print("Clicking 'Analyze Image'...")
        analyze_btn = page.locator('button:has-text("Analyze Image")')
        analyze_btn.click()

        # Wait for results
        print("Waiting for inference and results rendering...")
        page.wait_for_selector("text=Visual Inspection Analysis", timeout=20000)
        page.wait_for_timeout(2000)

        # Capture screenshot
        page.screenshot(path=str(screenshot_ppe), full_page=True)
        print(f"Captured results screenshot: {screenshot_ppe}")

        # 5. Upload unrelated image to verify friendly fallback message
        print("\n[Step 4] Testing upload of non-PPE image...")
        blank_img = uploads_dir / "unrelated_test_image.jpg"
        from PIL import Image
        img = Image.new("RGB", (400, 400), color=(120, 140, 160))
        img.save(blank_img, format="JPEG")

        file_input.set_input_files(str(blank_img))
        page.wait_for_timeout(1000)

        print("Clicking 'Analyze Image' for unrelated photo...")
        analyze_btn = page.locator('button:has-text("Analyze Image")')
        analyze_btn.click()

        # Wait for friendly message
        print("Waiting for fallback message...")
        page.wait_for_selector("text=No PPE or workers detected", timeout=20000)
        page.wait_for_timeout(2000)

        # Capture fallback screenshot
        page.screenshot(path=str(screenshot_fallback), full_page=True)
        print(f"Captured fallback screenshot: {screenshot_fallback}")

        browser.close()
        print("\n[PASS] Browser automation test completed successfully with 0 errors!")

if __name__ == "__main__":
    run_browser_test()
