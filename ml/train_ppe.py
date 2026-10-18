import os
import sys
import shutil
import json
import argparse
import datetime
from pathlib import Path
import yaml
import torch
from ultralytics import YOLO

def train_ppe(
    epochs: int = None,
    imgsz: int = None,
    batch: int = None,
    quick: bool = False,
    model_name: str = "yolov8s.pt",
    data: str = None,
    resume: bool = False
):
    print("=" * 70)
    print(" BuildSure AI - Construction-PPE Advanced YOLO Training Pipeline ")
    print("=" * 70)

    project_root = Path(__file__).resolve().parent.parent

    # Locate data_resolved.yaml
    if data:
        data_yaml_path = Path(data).resolve()
    else:
        data_yaml_path = project_root / "ml" / "dataset" / "data_resolved.yaml"
        if not data_yaml_path.exists():
            from ml.prepare_dataset import prepare_dataset
            data_yaml_path = prepare_dataset()

    if not data_yaml_path.exists():
        raise FileNotFoundError(f"Resolved dataset yaml not found at: {data_yaml_path}")

    print(f"Dataset config: {data_yaml_path}")
    with open(data_yaml_path, "r", encoding="utf-8") as f:
        data_cfg = yaml.safe_load(f)
    class_names = data_cfg.get("names", [])
    if isinstance(class_names, dict):
        class_names = [class_names[i] for i in range(len(class_names))]
    print(f"Classes ({len(class_names)}): {class_names}")

    # Device detection
    has_cuda = torch.cuda.is_available()
    device = "0" if has_cuda else "cpu"
    print(f"Compute Device detected: {device} (CUDA available: {has_cuda})")

    # Set parameters according to hardware / flags
    if quick:
        print("\n[INFO] --quick flag activated! Running fast smoke-training...")
        actual_epochs = epochs or 8
        actual_imgsz = imgsz or 416
        actual_batch = batch or 8
        fraction = 0.3
        cache = False
    elif has_cuda:
        print("\n[INFO] GPU detected. Configuring full training with advanced augmentations...")
        actual_epochs = epochs or 100
        actual_imgsz = imgsz or 640
        actual_batch = batch or 16
        fraction = 1.0
        cache = True
    else:
        print("\n[WARNING] No CUDA GPU detected on this system.")
        print("Running a 100-epoch full training on CPU would take 15-20+ hours.")
        print("Please use free Google Colab with T4 GPU (see ml/TRAIN_PPE_COLAB.md).")
        actual_epochs = epochs or 30
        actual_imgsz = imgsz or 512
        actual_batch = batch or 8
        fraction = 1.0
        cache = False

    # Multi-processing safety on Windows
    workers = 0 if sys.platform.startswith("win") else 4

    runs_dir = project_root / "ml" / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)

    print("-" * 70)
    print(f"Training Parameters:")
    print(f"  Base Model: {model_name}")
    print(f"  Epochs:     {actual_epochs}")
    print(f"  Image Sz:   {actual_imgsz}")
    print(f"  Batch:      {actual_batch}")
    print(f"  Fraction:   {fraction}")
    print(f"  Workers:    {workers}")
    print(f"  Device:     {device}")
    print(f"  Resume:     {resume}")
    print(f"  Runs Dir:   {runs_dir}")
    print("-" * 70)

    # Initialize model
    model = YOLO(model_name)

    # Advanced Training Hyperparameters
    train_args = {
        "data": str(data_yaml_path).replace("\\", "/"),
        "epochs": actual_epochs,
        "imgsz": actual_imgsz,
        "batch": actual_batch,
        "device": device,
        "workers": workers,
        "project": str(runs_dir).replace("\\", "/"),
        "name": "ppe",
        "exist_ok": True,
        "patience": 30,
        "save": True,
        "verbose": True,
        "resume": resume,
        "cos_lr": True,
        "close_mosaic": 10,
        "degrees": 5.0,
        "hsv_h": 0.015,
        "hsv_s": 0.7,
        "hsv_v": 0.4,
        "mosaic": 1.0,
        "fliplr": 0.5,
        "scale": 0.5,
        "cache": cache
    }
    if quick:
        train_args["fraction"] = fraction

    print("\nBeginning training execution...")
    results = model.train(**train_args)

    # Locate best.pt
    best_pt = runs_dir / "ppe" / "weights" / "best.pt"
    if not best_pt.exists():
        best_pt = runs_dir / "ppe" / "weights" / "last.pt"

    if not best_pt.exists():
        raise RuntimeError(f"Training completed but weights not found at {best_pt}!")

    print(f"\n[OK] Training completed successfully. Trained weights: {best_pt}")

    # Validation
    print("\nRunning comprehensive model validation...")
    val_model = YOLO(str(best_pt))
    val_results = val_model.val(
        data=str(data_yaml_path).replace("\\", "/"),
        imgsz=actual_imgsz,
        batch=actual_batch,
        device=device,
        workers=workers,
        verbose=False
    )

    mp = float(val_results.box.mp)
    mr = float(val_results.box.mr)
    map50 = float(val_results.box.map50)
    map50_95 = float(val_results.box.map)

    # Collect per-class AP
    per_class_ap = {}
    for idx, (ap50_val, ap_val) in enumerate(zip(val_results.box.ap50, val_results.box.ap)):
        cname = class_names[idx] if idx < len(class_names) else f"class_{idx}"
        per_class_ap[cname] = {
            "ap50": round(float(ap50_val), 4),
            "ap50_95": round(float(ap_val), 4)
        }

    print("\n" + "=" * 50)
    print("          VALIDATION METRICS SUMMARY          ")
    print("=" * 50)
    print(f"  Precision (B):  {mp:.4f}")
    print(f"  Recall (B):     {mr:.4f}")
    print(f"  mAP50 (B):      {map50:.4f}")
    print(f"  mAP50-95 (B):   {map50_95:.4f}")
    print("=" * 50 + "\n")

    # Destination in backend/models
    backend_models = project_root / "backend" / "models"
    backend_models.mkdir(parents=True, exist_ok=True)

    dest_weights = backend_models / "ppe_best.pt"
    shutil.copy2(best_pt, dest_weights)
    print(f"Copied weights to: {dest_weights}")

    def count_imgs(key):
        p_str = data_cfg.get(key)
        if not p_str:
            return 0
        p = Path(p_str)
        if not p.exists():
            return 0
        return len([f for f in p.iterdir() if f.is_file() and f.suffix.lower() in {'.jpg', '.jpeg', '.png', '.webp'}])

    meta = {
        "model_name": model_name,
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "device": device,
        "epochs": actual_epochs,
        "imgsz": actual_imgsz,
        "batch": actual_batch,
        "quick_smoke_train": quick,
        "classes": class_names,
        "metrics": {
            "precision": round(float(mp), 4),
            "recall": round(float(mr), 4),
            "map50": round(float(map50), 4),
            "map50_95": round(float(map50_95), 4)
        },
        "per_class_ap": per_class_ap,
        "dataset_counts": {
            "train": count_imgs("train"),
            "val": count_imgs("val"),
            "test": count_imgs("test")
        }
    }

    meta_path = backend_models / "ppe_meta.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    print(f"Wrote metadata to: {meta_path}")
    print("\n[SUCCESS] AI Vision model metadata updated successfully!")
    return dest_weights, meta

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train BuildSure AI Construction PPE Model")
    parser.add_argument("--model", "--base", dest="model", type=str, default="yolov8s.pt", help="Pretrained base model (e.g. yolov8s.pt, yolov8m.pt)")
    parser.add_argument("--epochs", type=int, default=None, help="Number of training epochs")
    parser.add_argument("--imgsz", type=int, default=None, help="Image resolution (640, 800, 960)")
    parser.add_argument("--batch", type=int, default=None, help="Batch size")
    parser.add_argument("--quick", action="store_true", help="Quick smoke training mode (8 epochs, fraction=0.3)")
    parser.add_argument("--data", type=str, default=None, help="Path to data_resolved.yaml")
    parser.add_argument("--resume", action="store_true", help="Resume from previous checkpoint")
    args = parser.parse_args()

    train_ppe(
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        quick=args.quick,
        model_name=args.model,
        data=args.data,
        resume=args.resume
    )
