import sys
import os
import cv2
import numpy as np
from pathlib import Path
from PIL import Image, ImageOps

def smoke_test():
    print("=" * 60)
    print(" BuildSure AI - PPE Model Inference Smoke Test ")
    print("=" * 60)

    project_root = Path(__file__).resolve().parent.parent
    model_path = project_root / "backend" / "models" / "ppe_best.pt"

    if not model_path.exists():
        print(f"[FAIL] Trained model weights not found at {model_path}!")
        sys.exit(1)

    try:
        from ultralytics import YOLO
    except ImportError:
        print("[FAIL] ultralytics package is not installed!")
        sys.exit(1)

    print(f"Loading trained weights: {model_path}...")
    try:
        model = YOLO(str(model_path))
    except Exception as e:
        print(f"[FAIL] Could not load YOLO model from {model_path}: {e}")
        sys.exit(1)

    print(f"Model loaded successfully. Model classes count: {len(model.names)}")
    print(f"Classes: {model.names}")

    # Find 3 sample images from train/images or valid/images
    candidate_dirs = [
        project_root / "train" / "images",
        project_root / "valid" / "images",
        project_root / "test" / "images",
        project_root / "ml" / "dataset" / "train" / "images"
    ]
    sample_images = []
    for c_dir in candidate_dirs:
        if c_dir.exists():
            for img_file in c_dir.iterdir():
                if img_file.is_file() and img_file.suffix.lower() in [".jpg", ".jpeg", ".png", ".webp"]:
                    sample_images.append(img_file)
                    if len(sample_images) == 3:
                        break
        if len(sample_images) == 3:
            break

    if len(sample_images) < 3:
        print(f"[FAIL] Could not find 3 dataset images for smoke testing. Found {len(sample_images)}")
        sys.exit(1)

    smoke_runs_dir = project_root / "ml" / "runs" / "smoke"
    smoke_runs_dir.mkdir(parents=True, exist_ok=True)

    total_detections = 0
    class_detections = {}

    print(f"\nRunning test predictions on 3 images with conf=0.10...")
    for idx, img_path in enumerate(sample_images, 1):
        print(f"\n[{idx}/3] Testing: {img_path.name}")
        
        # Load image via PIL to match service handling (RGB + EXIF)
        with Image.open(img_path) as pil_img:
            pil_img = ImageOps.exif_transpose(pil_img)
            rgb_img = pil_img.convert("RGB")
            np_img = np.array(rgb_img)

        # Run inference
        results = model.predict(source=np_img, conf=0.10, imgsz=416, verbose=False)
        result = results[0]
        boxes = result.boxes

        count = len(boxes) if boxes is not None else 0
        total_detections += count
        print(f"  Detections found: {count}")

        if count > 0:
            for b in boxes:
                cls_id = int(b.cls[0].item())
                cname = model.names.get(cls_id, str(cls_id))
                conf = float(b.conf[0].item())
                class_detections[cname] = class_detections.get(cname, 0) + 1
                print(f"    - {cname} (conf: {conf:.2f})")

        # Save annotated image
        annotated_bgr = result.plot()
        out_file = smoke_runs_dir / f"smoke_test_{idx}_{img_path.name}"
        cv2.imwrite(str(out_file), annotated_bgr)
        print(f"  Saved annotated output: {out_file}")

    print("\n" + "=" * 50)
    print("             SMOKE TEST RESULTS SUMMARY             ")
    print("=" * 50)
    print(f"Total Detections across 3 images: {total_detections}")
    print(f"Detection counts by class:")
    for cname, cnt in sorted(class_detections.items(), key=lambda x: -x[1]):
        print(f"  {cname:<25}: {cnt}")
    print("=" * 50)

    if total_detections == 0:
        print("\n[CRITICAL FAILURE] Zero detections found across all 3 training images!")
        print("Pipeline is broken (check dataset paths, labels, or training weights).")
        sys.exit(1)

    print("\n[PASS] Smoke test passed successfully! Model is generating real predictions.\n")

if __name__ == "__main__":
    smoke_test()
