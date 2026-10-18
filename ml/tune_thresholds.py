"""
BuildSure AI — Confidence Threshold Tuning Tool
Sweeps confidence thresholds on the validation dataset to find the F1-maximizing
confidence threshold for each class. Writes optimal thresholds to backend/models/ppe_meta.json
as class_conf.
"""

import os
import sys
import json
import argparse
import yaml
from pathlib import Path
from collections import defaultdict
from PIL import Image
import numpy as np
from ultralytics import YOLO

CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CURRENT_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

def compute_iou(box1, box2):
    x1 = max(box1[0], box2[0])
    y1 = max(box1[1], box2[1])
    x2 = min(box1[2], box2[2])
    y2 = min(box1[3], box2[3])
    intersection = max(0, x2 - x1) * max(0, y2 - y1)
    area1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
    area2 = (box2[2] - box2[0]) * (box2[3] - box2[1])
    union = area1 + area2 - intersection
    return intersection / union if union > 0 else 0.0

def tune_thresholds(
    weights_path: Path,
    data_yaml_path: Path,
    meta_path: Path = None,
    iou_thresh: float = 0.5
):
    print("=" * 70)
    print(" BuildSure AI - Per-Class Confidence Threshold Optimizer (F1 Tuning)")
    print(f" Model weights: {weights_path}")
    print(f" Dataset config: {data_yaml_path}")
    print("=" * 70)

    with open(data_yaml_path, "r", encoding="utf-8") as f:
        data_cfg = yaml.safe_load(f)

    val_img_dir = Path(data_cfg.get("val", ""))
    val_lbl_dir = val_img_dir.parent / "labels" if val_img_dir.parent.joinpath("labels").exists() else val_img_dir.parent / "labels" / val_img_dir.name

    model = YOLO(str(weights_path))
    class_names = model.names
    nc = len(class_names)

    img_files = [p for p in val_img_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"}]
    print(f"\nProcessing {len(img_files)} validation images...")

    # Collect ground truths and low-conf predictions
    all_data = []
    for idx, img_p in enumerate(img_files, 1):
        lbl_p = val_lbl_dir / f"{img_p.stem}.txt"
        gt_boxes = []
        if lbl_p.exists():
            with open(lbl_p, "r", encoding="utf-8") as f:
                for line in f:
                    parts = line.strip().split()
                    if len(parts) >= 5:
                        gt_boxes.append((int(parts[0]), float(parts[1]), float(parts[2]), float(parts[3]), float(parts[4])))

        with Image.open(img_p) as im:
            w, h = im.size

        # Convert GT to xyxy
        gt_xyxy = []
        for cls_id, cx, cy, bw, bh in gt_boxes:
            x1 = (cx - bw / 2) * w
            y1 = (cy - bh / 2) * h
            x2 = (cx + bw / 2) * w
            y2 = (cy + bh / 2) * h
            gt_xyxy.append((cls_id, [x1, y1, x2, y2]))

        # Predict with low threshold conf=0.05
        results = model.predict(source=str(img_p), conf=0.05, verbose=False)
        preds = []
        if len(results) > 0 and len(results[0].boxes) > 0:
            for b in results[0].boxes:
                c_id = int(b.cls[0].item())
                conf = float(b.conf[0].item())
                xyxy = [float(v) for v in b.xyxy[0].tolist()]
                preds.append((c_id, conf, xyxy))

        all_data.append((gt_xyxy, preds))

    print("Completed prediction caching. Sweeping thresholds [0.05 to 0.80]...")

    thresholds = [round(t, 2) for t in np.arange(0.05, 0.85, 0.05)]
    class_best_thresh = {}
    class_best_f1 = {}
    class_best_metrics = {}

    for c_id in range(nc):
        cname = class_names[c_id]
        best_t = 0.20
        max_f1 = 0.0
        best_p = 0.0
        best_r = 0.0

        for t in thresholds:
            tp = 0
            fp = 0
            fn = 0

            for gt_xyxy, preds in all_data:
                gt_c = [b for c, b in gt_xyxy if c == c_id]
                pred_c = [b for c, conf, b in preds if c == c_id and conf >= t]

                matched_gt = set()
                for p_box in pred_c:
                    match_found = False
                    for g_idx, g_box in enumerate(gt_c):
                        if g_idx not in matched_gt and compute_iou(p_box, g_box) >= iou_thresh:
                            matched_gt.add(g_idx)
                            match_found = True
                            tp += 1
                            break
                    if not match_found:
                        fp += 1

                fn += (len(gt_c) - len(matched_gt))

            p = tp / (tp + fp) if (tp + fp) > 0 else 0.0
            r = tp / (tp + fn) if (tp + fn) > 0 else 0.0
            f1 = (2 * p * r) / (p + r) if (p + r) > 0 else 0.0

            if f1 > max_f1:
                max_f1 = f1
                best_t = t
                best_p = p
                best_r = r

        # Defaults if no positive F1 achieved (e.g. rare class in smoke model)
        if max_f1 == 0.0:
            if "NO-" in cname:
                best_t = 0.20
            elif cname.lower() in {"hardhat", "safety vest", "mask", "gloves"}:
                best_t = 0.15
            elif cname.lower() == "person":
                best_t = 0.25
            else:
                best_t = 0.20

        class_best_thresh[cname] = round(best_t, 2)
        class_best_f1[cname] = round(max_f1, 4)
        class_best_metrics[cname] = {
            "optimal_threshold": round(best_t, 2),
            "f1": round(max_f1, 4),
            "precision": round(best_p, 4),
            "recall": round(best_r, 4)
        }

    print("\n" + "=" * 65)
    print(f" {'Class Name':<20} | {'Optimal Conf':<12} | {'Max F1':<8} | {'Precision':<10} | {'Recall':<8}")
    print(" " + "-" * 65)
    for cname, metrics in class_best_metrics.items():
        print(f" {cname:<20} | {metrics['optimal_threshold']:<12.2f} | {metrics['f1']:<8.4f} | {metrics['precision']:<10.4f} | {metrics['recall']:<8.4f}")
    print("=" * 65)

    # Save to ppe_meta.json
    if not meta_path:
        meta_path = weights_path.parent / "ppe_meta.json"

    if meta_path.exists():
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
    else:
        meta = {}

    meta["class_conf"] = class_best_thresh
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    print(f"\n[OK] Updated class_conf in: {meta_path}")

    # Save detailed tuning ledger
    eval_dir = PROJECT_ROOT / "ml" / "runs" / "eval"
    eval_dir.mkdir(parents=True, exist_ok=True)
    tuning_log_path = eval_dir / "tuned_thresholds.json"
    with open(tuning_log_path, "w", encoding="utf-8") as f:
        json.dump(class_best_metrics, f, indent=2)
    print(f"[OK] Full threshold tuning details saved to: {tuning_log_path}")

    return class_best_thresh

def main():
    parser = argparse.ArgumentParser(description="Tune per-class confidence thresholds.")
    parser.add_argument("--weights", type=str, default="backend/models/ppe_best.pt")
    parser.add_argument("--data", type=str, default="ml/dataset/data_resolved.yaml")
    args = parser.parse_args()

    weights_p = Path(args.weights)
    if not weights_p.is_absolute():
        weights_p = PROJECT_ROOT / weights_p

    data_p = Path(args.data)
    if not data_p.is_absolute():
        data_p = PROJECT_ROOT / data_p

    tune_thresholds(weights_p, data_p)

if __name__ == "__main__":
    main()
