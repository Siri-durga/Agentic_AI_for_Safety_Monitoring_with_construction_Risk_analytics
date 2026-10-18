"""
BuildSure AI — Comparative Benchmark: Single-Stage vs Two-Stage Inference
Evaluates 30 images from the test split + ml/hard_examples/.
Compares:
1. Persons found & recall against ground truth
2. PPE items found & recall against ground truth
3. Per-person compliance counts
4. Precision / Recall improvements
"""

import os
import sys
import json
import argparse
import yaml
from pathlib import Path
from collections import defaultdict
from PIL import Image

CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CURRENT_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(PROJECT_ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.services.vision import (
    init_vision_models,
    get_loaded_models,
    _run_single_stage_inference,
    _run_two_stage_inference,
    compute_box_iou,
    PERSON_KEYWORDS
)

def run_benchmark(sample_size: int = 30):
    print("=" * 75)
    print(" BuildSure AI - Single-Stage vs Two-Stage Comparative Benchmark")
    print("=" * 75)

    init_vision_models()
    ppe_model, person_model, fallback = get_loaded_models()
    if ppe_model is None:
        raise RuntimeError("PPE model could not be loaded!")

    class_names = ppe_model.names

    # Locate test dataset
    data_yaml_path = PROJECT_ROOT / "ml" / "dataset" / "data_resolved.yaml"
    with open(data_yaml_path, "r", encoding="utf-8") as f:
        data_cfg = yaml.safe_load(f)

    test_img_dir = Path(data_cfg.get("test", ""))
    test_lbl_dir = test_img_dir.parent / "labels" if test_img_dir.parent.joinpath("labels").exists() else test_img_dir.parent / "labels" / test_img_dir.name

    test_images = [p for p in test_img_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"}][:sample_size]

    # Include any hard examples
    hard_dir = PROJECT_ROOT / "ml" / "hard_examples"
    hard_images = []
    if hard_dir.exists():
        hard_images = [p for p in hard_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"}]

    all_images = test_images + hard_images
    print(f"\nBenchmarking on {len(all_images)} total images ({len(test_images)} test split + {len(hard_images)} hard examples)...")

    # Metrics containers
    stats = {
        "single": {
            "persons_detected": 0,
            "ppe_detected": defaultdict(int),
            "compliant_workers": 0,
            "non_compliant_workers": 0,
            "gt_matches": defaultdict(int),
            "fp": defaultdict(int)
        },
        "two_stage": {
            "persons_detected": 0,
            "ppe_detected": defaultdict(int),
            "compliant_workers": 0,
            "non_compliant_workers": 0,
            "gt_matches": defaultdict(int),
            "fp": defaultdict(int)
        }
    }

    gt_totals = defaultdict(int)

    for idx, img_p in enumerate(all_images, 1):
        with Image.open(img_p) as im:
            pil_img = im.convert("RGB")
            w, h = pil_img.size

        # Load ground truth if in test split
        lbl_p = test_lbl_dir / f"{img_p.stem}.txt"
        gt_boxes = []
        if lbl_p.exists():
            with open(lbl_p, "r", encoding="utf-8") as f:
                for line in f:
                    parts = line.strip().split()
                    if len(parts) >= 5:
                        cid = int(parts[0])
                        cx, cy, bw, bh = float(parts[1]), float(parts[2]), float(parts[3]), float(parts[4])
                        x1 = (cx - bw / 2) * w
                        y1 = (cy - bh / 2) * h
                        x2 = (cx + bw / 2) * w
                        y2 = (cy + bh / 2) * h
                        cname = class_names[cid] if cid in class_names else str(cid)
                        gt_boxes.append((cname, [x1, y1, x2, y2]))
                        gt_totals[cname] += 1

        # 1. Run Single-Stage
        s_dets, s_persons = _run_single_stage_inference(pil_img, ppe_model, user_conf=0.20, high_accuracy=False)
        stats["single"]["persons_detected"] += len(s_persons)
        for p in s_persons:
            if p["compliant"]:
                stats["single"]["compliant_workers"] += 1
            else:
                stats["single"]["non_compliant_workers"] += 1

        for d in s_dets:
            stats["single"]["ppe_detected"][d["class_name"]] += 1

        # Match single-stage with GT
        if gt_boxes:
            _evaluate_matches(gt_boxes, s_dets, stats["single"])

        # 2. Run Two-Stage
        t_dets, t_persons = _run_two_stage_inference(pil_img, ppe_model, person_model, user_conf=0.20, high_accuracy=False)
        stats["two_stage"]["persons_detected"] += len(t_persons)
        for p in t_persons:
            if p["compliant"]:
                stats["two_stage"]["compliant_workers"] += 1
            else:
                stats["two_stage"]["non_compliant_workers"] += 1

        for d in t_dets:
            stats["two_stage"]["ppe_detected"][d["class_name"]] += 1

        # Match two-stage with GT
        if gt_boxes:
            _evaluate_matches(gt_boxes, t_dets, stats["two_stage"])

    _print_results(stats, gt_totals, len(all_images))

def _evaluate_matches(gt_boxes, preds, container):
    matched_gt = set()
    for d in preds:
        p_cname = d["class_name"].lower()
        p_box = d["bbox"]
        matched = False
        for g_idx, (g_cname, g_box) in enumerate(gt_boxes):
            if g_idx not in matched_gt:
                # Match class family (e.g. hardhat or no-hardhat, vest or no-vest, person)
                if p_cname == g_cname.lower() or (p_cname in PERSON_KEYWORDS and g_cname.lower() in PERSON_KEYWORDS):
                    if compute_box_iou(p_box, g_box) >= 0.35:
                        matched_gt.add(g_idx)
                        matched = True
                        container["gt_matches"][g_cname] += 1
                        break
        if not matched:
            container["fp"][d["class_name"]] += 1

def _print_results(stats, gt_totals, total_images):
    print("\n" + "=" * 75)
    print("                      BENCHMARK COMPARISON TABLE                      ")
    print("=" * 75)
    print(f" {'Metric / Category':<25} | {'Single-Stage':<18} | {'Two-Stage':<18} | {'Gain / Change'}")
    print(" " + "-" * 73)

    # 1. Person localization
    s_pers = stats["single"]["persons_detected"]
    t_pers = stats["two_stage"]["persons_detected"]
    pers_diff = t_pers - s_pers
    gain_pct = (pers_diff / max(1, s_pers)) * 100
    print(f" {'Persons Localized':<25} | {s_pers:<18} | {t_pers:<18} | {pers_diff:+d} ({gain_pct:+.1f}%)")

    # 2. Worker Compliance breakdown
    s_comp = stats["single"]["compliant_workers"]
    t_comp = stats["two_stage"]["compliant_workers"]
    s_noncomp = stats["single"]["non_compliant_workers"]
    t_noncomp = stats["two_stage"]["non_compliant_workers"]
    print(f" {'Compliant Workers':<25} | {s_comp:<18} | {t_comp:<18} | {t_comp - s_comp:+d}")
    print(f" {'Violations Flagged':<25} | {s_noncomp:<18} | {t_noncomp:<18} | {t_noncomp - s_noncomp:+d}")

    # 3. PPE Detections
    s_ppe_tot = sum(stats["single"]["ppe_detected"].values())
    t_ppe_tot = sum(stats["two_stage"]["ppe_detected"].values())
    ppe_gain = t_ppe_tot - s_ppe_tot
    ppe_gain_pct = (ppe_gain / max(1, s_ppe_tot)) * 100
    print(f" {'Total Gear Detections':<25} | {s_ppe_tot:<18} | {t_ppe_tot:<18} | {ppe_gain:+d} ({ppe_gain_pct:+.1f}%)")

    # 4. Key target classes
    print(" " + "-" * 73)
    target_classes = ["Person", "Hardhat", "NO-Hardhat", "Safety Vest", "NO-Safety Vest", "Mask", "Gloves"]
    for tc in target_classes:
        s_cnt = stats["single"]["ppe_detected"].get(tc, 0)
        t_cnt = stats["two_stage"]["ppe_detected"].get(tc, 0)
        gt_cnt = gt_totals.get(tc, 0)

        s_recall = (stats["single"]["gt_matches"].get(tc, 0) / gt_cnt * 100) if gt_cnt > 0 else 0.0
        t_recall = (stats["two_stage"]["gt_matches"].get(tc, 0) / gt_cnt * 100) if gt_cnt > 0 else 0.0

        diff_rec = t_recall - s_recall
        print(f" {tc + ' Recall':<25} | {s_recall:>6.1f}% (cnt: {s_cnt:>2})  | {t_recall:>6.1f}% (cnt: {t_cnt:>2})  | {diff_rec:+6.1f}% recall")

    print("=" * 75)

    # Save to JSON
    out_path = PROJECT_ROOT / "ml" / "runs" / "eval" / "benchmark_comparison.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)
    print(f"\n[OK] Comparative benchmark saved to: {out_path}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Benchmark Single vs Two-Stage inference.")
    parser.add_argument("--samples", type=int, default=30)
    args = parser.parse_args()
    run_benchmark(sample_size=args.samples)
