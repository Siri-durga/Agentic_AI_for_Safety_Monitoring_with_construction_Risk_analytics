import os
import io
import json
import uuid
import hashlib
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Set
from datetime import datetime

# Ensure ultralytics writes config inside workspace rather than restricted AppData
_BASE_DIR_TMP = Path(__file__).resolve().parent.parent.parent
_YOLO_CFG_DIR = _BASE_DIR_TMP / ".ultralytics"
_YOLO_CFG_DIR.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("YOLO_CONFIG_DIR", str(_YOLO_CFG_DIR))

import cv2
import numpy as np
from PIL import Image, ImageOps, ImageDraw, ImageFont
from starlette.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.config import settings, BASE_DIR
from app.services.scoring import calculate_hazard_score, calculate_project_risk_score

logger = logging.getLogger("vision_service")

# Global model caches (loaded once at startup)
_ppe_model = None
_person_model = None
_fallback_model = None
_model_meta: Optional[Dict[str, Any]] = None
_class_mapping: Dict[str, str] = {}
_class_conf: Dict[str, float] = {}
_is_initialized = False

# Environment configuration
VISION_MODE = os.getenv("VISION_MODE", "two_stage").lower().strip()
VISION_CONF = float(os.getenv("VISION_CONF", "0.20"))

# Dynamic classification keywords
PPE_MISSING_KEYWORDS = ["no_", "no-", "missing", "without", "none", "no hardhat", "no safety vest", "no mask"]
PPE_WORN_KEYWORDS = [
    "helmet", "hardhat", "hard_hat", "vest", "safety vest", "glove", "gloves",
    "boot", "boots", "shoe", "shoes", "goggle", "goggles", "glass", "glasses",
    "mask", "ppe", "face shield", "ear protection"
]
PERSON_KEYWORDS = ["person", "worker", "pedestrian", "human"]
VEHICLE_KEYWORDS = [
    "car", "truck", "bus", "excavator", "suv", "van", "sedan", "semi",
    "trailer", "wheel loader", "loader", "machinery", "dump truck",
    "vehicle", "truck and trailer"
]

def classify_class_name(class_name: str) -> str:
    """Classifies any YOLO class dynamically."""
    low = class_name.lower().strip()
    if any(prefix in low for prefix in ["no_", "no-", "missing", "without"]):
        return "ppe_missing"
    if low in PERSON_KEYWORDS:
        return "person"
    if any(v == low or v in low for v in VEHICLE_KEYWORDS):
        return "vehicle"
    if any(k in low for k in PPE_WORN_KEYWORDS):
        return "ppe_worn"
    return "other"

def compute_box_iou(box1: List[float], box2: List[float]) -> float:
    """Computes IoU between two [x1, y1, x2, y2] boxes."""
    x1 = max(box1[0], box2[0])
    y1 = max(box1[1], box2[1])
    x2 = min(box1[2], box2[2])
    y2 = min(box1[3], box2[3])
    intersection = max(0, x2 - x1) * max(0, y2 - y1)
    area1 = max(0, box1[2] - box1[0]) * max(0, box1[3] - box1[1])
    area2 = max(0, box2[2] - box2[0]) * max(0, box2[3] - box2[1])
    union = area1 + area2 - intersection
    return intersection / union if union > 0 else 0.0

def apply_nms(boxes: List[Dict[str, Any]], iou_threshold: float = 0.45, class_agnostic: bool = False) -> List[Dict[str, Any]]:
    """Non-Maximum Suppression on detection dictionaries."""
    if not boxes:
        return []
    # Sort descending by confidence
    sorted_boxes = sorted(boxes, key=lambda b: b.get("confidence", 0.0), reverse=True)
    kept = []
    while sorted_boxes:
        best = sorted_boxes.pop(0)
        kept.append(best)
        remaining = []
        for cand in sorted_boxes:
            if not class_agnostic and cand.get("class_name") != best.get("class_name"):
                remaining.append(cand)
                continue
            iou = compute_box_iou(best.get("bbox", [0,0,0,0]), cand.get("bbox", [0,0,0,0]))
            if iou < iou_threshold:
                remaining.append(cand)
        sorted_boxes = remaining
    return kept

def init_vision_models():
    """
    Loads models ONCE at application startup and caches them.
    Never reloads weights per request.
    """
    global _ppe_model, _person_model, _fallback_model, _model_meta, _class_mapping, _class_conf, _is_initialized
    if _is_initialized:
        return

    _is_initialized = True
    logger.info("Initializing BuildSure AI Vision Intelligence System...")

    try:
        from ultralytics import YOLO
    except Exception as e:
        logger.error(f"ultralytics package failed to load ({e}). Vision features will run in fallback error mode.")
        return

    # 1. Load custom fine-tuned PPE model
    ppe_path = settings.ppe_model_path
    if ppe_path.exists():
        try:
            logger.info(f"[Vision] Loading custom PPE model from: {ppe_path}")
            _ppe_model = YOLO(str(ppe_path))
            logger.info(f"[Vision] Custom PPE model active with {len(_ppe_model.names)} classes.")
            _class_mapping = {
                name: classify_class_name(name) for name in _ppe_model.names.values()
            }
        except Exception as e:
            logger.exception(f"[Vision] Failed to load custom PPE model: {e}")
            _ppe_model = None
    else:
        logger.info(f"[Vision] Custom PPE model not found at {ppe_path}.")

    # 2. Load Stage 1 General Person Model (yolov8m.pt or yolov8s.pt or fallback)
    person_cand = BASE_DIR / "models" / "yolov8m.pt"
    if not person_cand.exists():
        person_cand = BASE_DIR.parent / "yolov8m.pt"
    if not person_cand.exists():
        person_cand = Path("yolov8m.pt")

    try:
        logger.info(f"[Vision] Loading Stage 1 Person detector from: {person_cand}")
        _person_model = YOLO(str(person_cand))
        logger.info(f"[Vision] Stage 1 Person detector loaded successfully.")
    except Exception as e:
        logger.warning(f"[Vision] Could not load yolov8m.pt for person detector ({e}), falling back to yolov8n.pt")
        try:
            _person_model = YOLO("yolov8n.pt")
        except Exception:
            _person_model = None

    # 3. Load COCO fallback model
    fallback_cand = Path(settings.YOLO_FALLBACK_MODEL)
    if not fallback_cand.is_absolute():
        fallback_cand = BASE_DIR / fallback_cand
        if not fallback_cand.exists():
            fallback_cand = BASE_DIR.parent / settings.YOLO_FALLBACK_MODEL
    if fallback_cand.exists():
        try:
            _fallback_model = YOLO(str(fallback_cand))
            logger.info(f"[Vision] Fallback stock model loaded ({len(_fallback_model.names)} COCO classes).")
        except Exception:
            _fallback_model = None

    # 4. Load metadata & tuned thresholds
    meta_path = BASE_DIR / "models" / "ppe_meta.json"
    if meta_path.exists():
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                _model_meta = json.load(f)
                _class_conf = _model_meta.get("class_conf", {})
                logger.info(f"[Vision] Loaded tuned thresholds for {len(_class_conf)} classes.")
        except Exception as e:
            logger.warning(f"[Vision] Could not read ppe_meta.json: {e}")

def get_loaded_models():
    """Returns cached models."""
    if not _is_initialized:
        init_vision_models()
    return _ppe_model, _person_model, _fallback_model

def get_vision_health_status() -> Tuple[str, str]:
    ppe, person, fallback = get_loaded_models()
    ppe_status = "loaded" if ppe is not None else "missing"
    fallback_status = "loaded" if fallback is not None else "unavailable"
    return ppe_status, fallback_status

def get_vision_model_info() -> Dict[str, Any]:
    ppe_model, person_model, fallback_model = get_loaded_models()

    if ppe_model is not None:
        model_name = "YOLOv8-PPE-TwoStage" if VISION_MODE == "two_stage" else "YOLOv8-PPE-Custom"
        model_type = "ppe_custom"
        status = "loaded"
        classes = list(ppe_model.names.values())
        device = str(getattr(ppe_model, "device", "cpu"))
        trained_map50 = None
        metrics = None
        dataset_counts = None
        class_conf = _class_conf
        if _model_meta:
            metrics = _model_meta.get("metrics")
            if metrics:
                trained_map50 = metrics.get("map50")
            dataset_counts = _model_meta.get("dataset_counts")
        msg = f"Two-Stage PPE Vision active ({len(classes)} PPE classes + Stage 1 Worker detector)."
    elif fallback_model is not None:
        model_name = "YOLOv8n-COCO-Fallback"
        model_type = "coco_fallback"
        status = "fallback"
        classes = list(fallback_model.names.values())
        device = str(getattr(fallback_model, "device", "cpu"))
        trained_map50 = None
        metrics = None
        dataset_counts = None
        class_conf = {}
        msg = "Using stock COCO fallback model."
    else:
        model_name = "None"
        model_type = "coco_fallback"
        status = "missing"
        classes = []
        device = "none"
        trained_map50 = None
        metrics = None
        dataset_counts = None
        class_conf = {}
        msg = "No vision model could be loaded."

    return {
        "model_name": model_name,
        "model_type": model_type,
        "status": status,
        "device": device,
        "classes": classes,
        "mode": VISION_MODE,
        "trained_map50": trained_map50,
        "metrics": metrics,
        "dataset_counts": dataset_counts,
        "class_conf": class_conf,
        "message": msg
    }

# ---------------------------------------------------------
# INFERENCE LOGIC: TWO-STAGE & SINGLE-STAGE
# ---------------------------------------------------------

def _predict_raw_yolo(model, image: Image.Image, conf: float, imgsz: int, augment: bool = False) -> List[Dict[str, Any]]:
    """Runs YOLO prediction and returns parsed detections."""
    results = model.predict(
        source=image,
        conf=conf,
        imgsz=imgsz,
        augment=augment,
        verbose=False
    )
    detections = []
    if len(results) > 0 and len(results[0].boxes) > 0:
        for b in results[0].boxes:
            cls_id = int(b.cls[0].item())
            c_conf = float(b.conf[0].item())
            xyxy = [round(float(v), 1) for v in b.xyxy[0].tolist()]
            cname = model.names.get(cls_id, f"class_{cls_id}")
            kind = classify_class_name(cname)
            detections.append({
                "class_name": cname,
                "confidence": round(c_conf, 3),
                "bbox": xyxy,
                "kind": kind
            })
    return detections

def _run_two_stage_inference(
    pil_image: Image.Image,
    ppe_model,
    person_model,
    user_conf: Optional[float] = None,
    high_accuracy: bool = False
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Executes Two-Stage Inference:
    Stage 1: Detect persons using high-capacity model (imgsz 960) + PPE model worker boxes.
    Stage 2: Crop, upscale (>= 320px), and run focused PPE model on each worker.
    Also merges full-image detections for non-worker equipment/cones/vehicles.
    Returns (all_detections, persons_list).
    """
    img_w, img_h = pil_image.size
    full_imgsz = 960 if high_accuracy else 640
    crop_imgsz = 640

    # 1. Stage 1: Detect Persons
    person_detector = person_model or ppe_model
    stage1_conf = user_conf or 0.20
    s1_preds = _predict_raw_yolo(person_detector, pil_image, conf=stage1_conf, imgsz=full_imgsz, augment=high_accuracy)

    candidate_worker_boxes = []
    for d in s1_preds:
        cname = d["class_name"].lower()
        if cname in PERSON_KEYWORDS or d["kind"] == "person":
            candidate_worker_boxes.append(d["bbox"])

    # Also detect with PPE model on full image to catch workers and ambient items
    full_ppe_preds = _predict_raw_yolo(ppe_model, pil_image, conf=0.10, imgsz=full_imgsz, augment=high_accuracy)
    for d in full_ppe_preds:
        if d["kind"] == "person" or d["class_name"].lower() in PERSON_KEYWORDS:
            candidate_worker_boxes.append(d["bbox"])

    # Merge candidate worker boxes with class-agnostic NMS
    worker_dicts = [{"bbox": b, "confidence": 1.0, "class_name": "Person"} for b in candidate_worker_boxes]
    merged_workers = apply_nms(worker_dicts, iou_threshold=0.45, class_agnostic=True)
    person_boxes = [w["bbox"] for w in merged_workers]

    # Filter full-image PPE detections using per-class thresholds
    filtered_full_ppe = []
    for d in full_ppe_preds:
        cname = d["class_name"]
        min_th = _class_conf.get(cname, VISION_CONF)
        if user_conf is not None:
            min_th = user_conf
        if d["confidence"] >= min_th:
            filtered_full_ppe.append(d)

    # 2. Stage 2: For each person box, expand, crop, upscale, and predict PPE
    crop_ppe_detections = []

    for p_box in person_boxes:
        px1, py1, px2, py2 = p_box
        pw = px2 - px1
        ph = py2 - py1

        if pw <= 4 or ph <= 4:
            continue

        # Expand box by 15%
        pad_x = pw * 0.15
        pad_y = ph * 0.15
        crop_x1 = max(0, int(px1 - pad_x))
        crop_y1 = max(0, int(py1 - pad_y))
        crop_x2 = min(img_w, int(px2 + pad_x))
        crop_y2 = min(img_h, int(py2 + pad_y))

        crop_w = crop_x2 - crop_x1
        crop_h = crop_y2 - crop_y1
        if crop_w <= 4 or crop_h <= 4:
            continue

        crop_img = pil_image.crop((crop_x1, crop_y1, crop_x2, crop_y2))

        # Upscale crop so shorter side is >= 320 px
        shorter = min(crop_w, crop_h)
        scale_factor = 1.0
        if shorter < 320:
            scale_factor = 320.0 / max(1, shorter)
            new_w = int(crop_w * scale_factor)
            new_h = int(crop_h * scale_factor)
            crop_img = crop_img.resize((new_w, new_h), Image.Resampling.LANCZOS)

        # Run PPE model on crop
        crop_preds = _predict_raw_yolo(ppe_model, crop_img, conf=0.08, imgsz=crop_imgsz, augment=False)

        # Map back to full-image coordinates and filter by per-class threshold
        for cd in crop_preds:
            cname = cd["class_name"]
            min_th = _class_conf.get(cname, VISION_CONF)
            if user_conf is not None:
                min_th = user_conf
            if cd["confidence"] < min_th:
                continue

            cx1, cy1, cx2, cy2 = cd["bbox"]
            orig_cx1 = crop_x1 + (cx1 / scale_factor)
            orig_cy1 = crop_y1 + (cy1 / scale_factor)
            orig_cx2 = crop_x1 + (cx2 / scale_factor)
            orig_cy2 = crop_y1 + (cy2 / scale_factor)

            crop_ppe_detections.append({
                "class_name": cname,
                "confidence": cd["confidence"],
                "bbox": [round(orig_cx1, 1), round(orig_cy1, 1), round(orig_cx2, 1), round(orig_cy2, 1)],
                "kind": cd["kind"]
            })

    # Merge full image detections with crop detections using class-wise NMS
    all_raw_detections = filtered_full_ppe + crop_ppe_detections
    # Also add person boxes if not already present in detections
    for pb in person_boxes:
        all_raw_detections.append({
            "class_name": "Person",
            "confidence": 0.85,
            "bbox": pb,
            "kind": "person"
        })

    merged_detections = apply_nms(all_raw_detections, iou_threshold=0.45, class_agnostic=False)

    # 3. Per-Person Compliance Determination
    persons_output = _compute_per_person_compliance(person_boxes, merged_detections, ppe_model.names.values())

    return merged_detections, persons_output

def _compute_per_person_compliance(
    person_boxes: List[List[float]],
    detections: List[Dict[str, Any]],
    known_classes: Any
) -> List[Dict[str, Any]]:
    """
    Determines helmet, vest, and gloves compliance for each detected worker.
    Uses head-region (top 35%), torso-region (15%-75%), and box height (>80px).
    """
    known_classes_lower = {str(c).lower() for c in known_classes}
    has_hardhat_class = any("hardhat" in c or "helmet" in c for c in known_classes_lower)
    has_vest_class = any("vest" in c for c in known_classes_lower)
    has_gloves_class = any("glove" in c for c in known_classes_lower)

    persons = []

    for idx, p_box in enumerate(person_boxes, 1):
        px1, py1, px2, py2 = p_box
        pw = px2 - px1
        ph = py2 - py1

        # Region limits
        is_tiny = ph < 80

        head_bottom = py1 + 0.35 * ph
        torso_top = py1 + 0.15 * ph
        torso_bottom = py1 + 0.75 * ph

        # Find PPE items whose center lies within this person box
        person_items = []
        for d in detections:
            if d.get("kind") == "person":
                continue
            bx1, by1, bx2, by2 = d["bbox"]
            bcx = (bx1 + bx2) / 2
            bcy = (by1 + by2) / 2
            if (px1 - pw * 0.1) <= bcx <= (px2 + pw * 0.1) and (py1 - ph * 0.1) <= bcy <= (py2 + ph * 0.1):
                person_items.append((d, bcx, bcy))

        # 1. Helmet evaluation
        helmet_status = "unknown"
        if not is_tiny and has_hardhat_class:
            head_items = [d for d, bcx, bcy in person_items if bcy <= head_bottom]
            has_worn_helmet = any(d["kind"] == "ppe_worn" and any(k in d["class_name"].lower() for k in ["hardhat", "helmet"]) for d in head_items)
            has_no_helmet = any(d["kind"] == "ppe_missing" and any(k in d["class_name"].lower() for k in ["hardhat", "helmet"]) for d in head_items)

            if has_worn_helmet:
                helmet_status = "worn"
            elif has_no_helmet:
                helmet_status = "missing"
            else:
                # If neither detected, check if whole person has no-hardhat anywhere
                any_no_helmet = any(d["kind"] == "ppe_missing" and any(k in d["class_name"].lower() for k in ["hardhat", "helmet"]) for d, _, _ in person_items)
                helmet_status = "missing" if any_no_helmet else "unknown"

        # 2. Vest evaluation
        vest_status = "unknown"
        if not is_tiny and has_vest_class:
            torso_items = [d for d, bcx, bcy in person_items if torso_top <= bcy <= torso_bottom]
            has_worn_vest = any(d["kind"] == "ppe_worn" and "vest" in d["class_name"].lower() for d in torso_items)
            has_no_vest = any(d["kind"] == "ppe_missing" and "vest" in d["class_name"].lower() for d in torso_items)

            if has_worn_vest:
                vest_status = "worn"
            elif has_no_vest:
                vest_status = "missing"
            else:
                any_no_vest = any(d["kind"] == "ppe_missing" and "vest" in d["class_name"].lower() for d, _, _ in person_items)
                vest_status = "missing" if any_no_vest else "unknown"

        # 3. Gloves evaluation
        gloves_status = "unknown"
        if not is_tiny and has_gloves_class:
            has_worn_gloves = any(d["kind"] == "ppe_worn" and "glove" in d["class_name"].lower() for d, _, _ in person_items)
            has_no_gloves = any(d["kind"] == "ppe_missing" and "glove" in d["class_name"].lower() for d, _, _ in person_items)
            if has_worn_gloves:
                gloves_status = "worn"
            elif has_no_gloves:
                gloves_status = "missing"
            else:
                gloves_status = "unknown"  # Don't invent glove violations

        # Compliance determination
        violations = []
        if helmet_status == "missing":
            violations.append("Missing Hardhat")
        if vest_status == "missing":
            violations.append("Missing Safety Vest")
        if gloves_status == "missing":
            violations.append("Missing Gloves")

        is_compliant = len(violations) == 0

        persons.append({
            "id": idx,
            "bbox": [round(px1, 1), round(py1, 1), round(px2, 1), round(py2, 1)],
            "helmet": helmet_status,
            "vest": vest_status,
            "gloves": gloves_status,
            "compliant": is_compliant,
            "violations": violations
        })

    return persons

def _run_single_stage_inference(
    pil_image: Image.Image,
    model,
    user_conf: Optional[float] = None,
    high_accuracy: bool = False
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Single-stage fallback inference."""
    imgsz = 960 if high_accuracy else 640
    raw_preds = _predict_raw_yolo(model, pil_image, conf=user_conf or VISION_CONF, imgsz=imgsz, augment=high_accuracy)

    person_boxes = [d["bbox"] for d in raw_preds if d["kind"] == "person" or d["class_name"].lower() in PERSON_KEYWORDS]
    persons_output = _compute_per_person_compliance(person_boxes, raw_preds, model.names.values())

    return raw_preds, persons_output

# ---------------------------------------------------------
# ANNOTATION & RENDERING
# ---------------------------------------------------------

def render_annotated_image(
    image: Image.Image,
    detections: List[Dict[str, Any]],
    persons: List[Dict[str, Any]] = None
) -> Image.Image:
    """Renders visual bounding boxes, colored legends, and numbered worker badges."""
    annotated = image.copy()
    draw = ImageDraw.Draw(annotated)
    w, h = annotated.size

    # Load default font
    try:
        font = ImageFont.load_default()
    except Exception:
        font = None

    # 1. Draw Persons first (with wide semi-transparent or colored outline)
    if persons:
        for p in persons:
            bx1, by1, bx2, by2 = p["bbox"]
            is_comp = p["compliant"]
            outline_color = "#10B981" if is_comp else "#EF4444" # Green vs Red
            draw.rectangle([bx1, by1, bx2, by2], outline=outline_color, width=3)

            badge_text = f"Worker #{p['id']} [{ 'COMPLIANT' if is_comp else 'VIOLATION' }]"
            tw = len(badge_text) * 7
            th = 16
            draw.rectangle([bx1, max(0, by1 - th - 4), bx1 + tw, by1], fill=outline_color)
            draw.text((bx1 + 3, max(0, by1 - th - 2)), badge_text, fill="#FFFFFF", font=font)

    # 2. Draw PPE Items
    for det in detections:
        if det.get("kind") == "person":
            continue

        bx1, by1, bx2, by2 = det["bbox"]
        cname = det["class_name"]
        conf = det["confidence"]
        kind = det["kind"]

        if kind == "ppe_missing":
            color = "#EF4444" # Red
        elif kind == "ppe_worn":
            color = "#10B981" # Green
        elif kind == "vehicle":
            color = "#F59E0B" # Amber
        else:
            color = "#3B82F6" # Blue

        draw.rectangle([bx1, by1, bx2, by2], outline=color, width=2)
        label_text = f"{cname} {conf:.2f}"
        tw = len(label_text) * 6
        th = 14
        draw.rectangle([bx1, max(0, by1 - th - 2), bx1 + tw, by1], fill=color)
        draw.text((bx1 + 2, max(0, by1 - th - 1)), label_text, fill="#FFFFFF", font=font)

    return annotated

# ---------------------------------------------------------
# CORE PIPELINE ENTRYPOINT
# ---------------------------------------------------------

async def process_image_upload(
    image_bytes: bytes,
    filename: str,
    project_id: Optional[int],
    create_hazards: bool,
    db: Session,
    user_conf: Optional[float] = None,
    high_accuracy: bool = False,
    mode: Optional[str] = None,
    zone: Optional[str] = None,
    uploaded_by_user_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Main asynchronous non-blocking worker for AI Vision analysis.
    Executes in starlette threadpool.
    """
    return await run_in_threadpool(
        _process_image_upload_sync,
        image_bytes,
        filename,
        project_id,
        create_hazards,
        db,
        user_conf,
        high_accuracy,
        mode,
        zone,
        uploaded_by_user_id
    )

def _process_image_upload_sync(
    image_bytes: bytes,
    filename: str,
    project_id: Optional[int],
    create_hazards: bool,
    db: Session,
    user_conf: Optional[float] = None,
    high_accuracy: bool = False,
    mode: Optional[str] = None,
    zone: Optional[str] = None,
    uploaded_by_user_id: Optional[int] = None
) -> Dict[str, Any]:
    # 1. Server accepts upload & generates unique IDs and UTC upload timestamp immediately
    uploaded_at = datetime.utcnow()
    image_hash = hashlib.sha256(image_bytes).hexdigest()
    image_uid = f"IMG-{uploaded_at.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
    analysis_session_id = f"SESSION-{uploaded_at.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"

    # Open and transpose image
    try:
        pil_image = Image.open(io.BytesIO(image_bytes))
        orig_format = pil_image.format or "JPEG"
        pil_image = ImageOps.exif_transpose(pil_image)
        pil_image = pil_image.convert("RGB")
    except Exception as e:
        raise ValueError(f"Corrupt or unreadable image file: {e}")

    orig_w, orig_h = pil_image.size
    image_metadata = {
        "original_filename": filename,
        "format": orig_format,
        "width": orig_w,
        "height": orig_h,
        "size_bytes": len(image_bytes),
    }

    # Resize if excessive
    max_dim = 1920
    if max(orig_w, orig_h) > max_dim:
        scale = max_dim / max(orig_w, orig_h)
        pil_image = pil_image.resize((int(orig_w * scale), int(orig_h * scale)), Image.Resampling.LANCZOS)

    # 2. Save original image to disk
    upload_dir = settings.upload_path
    upload_dir.mkdir(parents=True, exist_ok=True)
    file_id = uuid.uuid4().hex
    orig_filename = f"{file_id}.jpg"
    orig_path = upload_dir / orig_filename
    pil_image.save(orig_path, format="JPEG", quality=92)
    original_url = f"/uploads/{orig_filename}"

    # 3. Record analysis start timestamp & execute Model Inference
    analysis_started_at = datetime.utcnow()
    start_time = analysis_started_at
    ppe_model, person_model, fallback_model = get_loaded_models()
    effective_mode = (mode or VISION_MODE).lower().strip()

    model_meta_resp = {
        "name": "YOLOv8-PPE-TwoStage" if effective_mode == "two_stage" else "YOLOv8-PPE-Custom",
        "type": "ppe_custom" if ppe_model is not None else "coco_fallback",
        "classes": list(ppe_model.names.values()) if ppe_model is not None else (list(fallback_model.names.values()) if fallback_model else []),
        "trained_map50": _model_meta.get("metrics", {}).get("map50") if _model_meta else None
    }

    detections = []
    persons = []

    if ppe_model is not None:
        if effective_mode == "two_stage" and person_model is not None:
            detections, persons = _run_two_stage_inference(pil_image, ppe_model, person_model, user_conf=user_conf, high_accuracy=high_accuracy)
        else:
            detections, persons = _run_single_stage_inference(pil_image, ppe_model, user_conf=user_conf, high_accuracy=high_accuracy)
    elif fallback_model is not None:
        detections, persons = _run_single_stage_inference(pil_image, fallback_model, user_conf=user_conf, high_accuracy=high_accuracy)

    # Secondary pass check if empty
    general_objects = []
    has_ppe_or_worker = any(d["kind"] in {"ppe_worn", "ppe_missing", "person"} for d in detections)
    if not has_ppe_or_worker and fallback_model is not None and fallback_model is not ppe_model:
        coco_preds = _predict_raw_yolo(fallback_model, pil_image, conf=0.30, imgsz=640)
        general_objects = [d for d in coco_preds if d["kind"] not in {"ppe_worn", "ppe_missing"}]

    # 4. Generate Annotations (always produce annotated copy so UI & PDF reports always have both views)
    annotated_img = render_annotated_image(pil_image, detections, persons)
    ann_filename = f"annotated_{file_id}.jpg"
    ann_path = upload_dir / ann_filename
    annotated_img.save(ann_path, format="JPEG", quality=88)
    annotated_url = f"/uploads/{ann_filename}"
    annotated_path = str(ann_path)

    # 5. Calculate Metrics & Risk Level
    workers_count = len(persons) if persons else sum(1 for d in detections if d["kind"] == "person")
    ppe_worn_count = sum(1 for d in detections if d["kind"] == "ppe_worn")
    ppe_missing_count = sum(1 for d in detections if d["kind"] == "ppe_missing")

    compliance_pct = None
    if workers_count > 0:
        if persons:
            compliant_workers = sum(1 for p in persons if p["compliant"])
            compliance_pct = round((compliant_workers / workers_count) * 100.0, 1)
        elif (ppe_worn_count + ppe_missing_count) > 0:
            compliance_pct = round((ppe_worn_count / (ppe_worn_count + ppe_missing_count)) * 100.0, 1)

    # Violations tally
    violations_dict = {}
    for d in detections:
        if d["kind"] == "ppe_missing":
            violations_dict[d["class_name"]] = violations_dict.get(d["class_name"], 0) + 1

    violations_list = [{"type": k, "count": v} for k, v in violations_dict.items()]

    if ppe_missing_count >= 3 or (compliance_pct is not None and compliance_pct < 50.0):
        image_risk_level = "High"
    elif ppe_missing_count > 0 or (compliance_pct is not None and compliance_pct < 80.0):
        image_risk_level = "Moderate"
    else:
        image_risk_level = "Low"

    summary_data = {
        "workers_detected": workers_count,
        "ppe_worn_count": ppe_worn_count,
        "ppe_missing_count": ppe_missing_count,
        "ppe_compliance_pct": compliance_pct,
        "violations": violations_list,
        "image_risk_level": image_risk_level
    }

    # 6. Generate Recommendations
    recommendations = []
    if any("hardhat" in v["type"].lower() or "helmet" in v["type"].lower() for v in violations_list):
        recommendations.append("Stop work in the area until helmets are worn and enforce a strict no-helmet-no-entry rule at the site gate.")
    if any("vest" in v["type"].lower() for v in violations_list):
        recommendations.append("Equip workers with high-visibility reflective safety vests before permitting entry into active machinery transit zones.")
    if any("glove" in v["type"].lower() for v in violations_list):
        recommendations.append("Provide heavy-duty cut-resistant safety gloves for workers handling construction materials.")

    # 7. Hazards & Risk Score Updates
    hazards_created = []
    risk_score_before = None
    risk_score_after = None

    if project_id and create_hazards and db is not None:
        from app.models import Project, Hazard, Incident
        proj = db.query(Project).filter(Project.id == project_id).first()
        if proj:
            risk_score_before = calculate_project_risk_score(proj.hazards)["score"]
            # Image-specific hazard generation (one per violation category for this image)
            h_candidates, inc_candidates = classify_detections(detections, project_id, existing_open_titles=set())

            for cand in h_candidates:
                if zone:
                    cand["zone"] = zone
                cand["analysis_session_id"] = analysis_session_id
                h = Hazard(**cand)
                db.add(h)
                db.flush()
                hazards_created.append(h)

            for inc in inc_candidates:
                i = Incident(**inc)
                db.add(i)

            db.flush()
            db.refresh(proj)
            risk_score_after = calculate_project_risk_score(proj.hazards)["score"]
            db.commit()

    analysis_completed_at = datetime.utcnow()
    inference_ms = int((analysis_completed_at - start_time).total_seconds() * 1000)

    # 8. Record in Database (VisionAnalysis + AnalysisSession + VisionDetection rows)
    analysis_record = None
    if db is not None:
        from app.models import VisionAnalysis, AnalysisSession, VisionDetection
        analysis_record = VisionAnalysis(
            project_id=project_id,
            image_uid=image_uid,
            analysis_session_id=analysis_session_id,
            original_path=original_url,
            annotated_path=annotated_url,
            model_type=model_meta_resp["type"],
            detections=detections,
            summary={**summary_data, "persons": persons, "mode": effective_mode, "general_objects": general_objects},
            inference_ms=inference_ms,
            image_hash=image_hash,
            image_metadata=image_metadata,
            zone=zone,
            orchestration_status="pending",
            uploaded_by_user_id=uploaded_by_user_id,
            uploaded_at=uploaded_at,
            analysis_started_at=analysis_started_at,
            analysis_completed_at=analysis_completed_at
        )
        db.add(analysis_record)
        db.flush()

        db.add(AnalysisSession(
            session_uid=analysis_session_id,
            vision_analysis_id=analysis_record.id,
            project_id=project_id,
            uploaded_by_user_id=uploaded_by_user_id,
            status="pending",
            uploaded_at=uploaded_at,
            analysis_started_at=analysis_started_at,
            analysis_completed_at=analysis_completed_at,
        ))

        # Link created hazards/incidents to this vision_analysis_id & session
        for h in hazards_created:
            h.vision_analysis_id = analysis_record.id
            h.analysis_session_id = analysis_session_id

        # Persist relational VisionDetection records
        for det in detections:
            bx1, by1, bx2, by2 = det.get("bbox", [0, 0, 0, 0])
            bcx, bcy = (bx1 + bx2) / 2.0, (by1 + by2) / 2.0
            matched_worker = None
            for p in persons:
                px1, py1, px2, py2 = p.get("bbox", [0, 0, 0, 0])
                if px1 <= bcx <= px2 and py1 <= bcy <= py2:
                    matched_worker = f"W-CAM-{p.get('id', 1):03d}"
                    break
            db.add(VisionDetection(
                vision_analysis_id=analysis_record.id,
                analysis_session_id=analysis_session_id,
                project_id=project_id,
                class_name=det.get("class_name", "unknown"),
                kind=det.get("kind", "other"),
                confidence=float(det.get("confidence", 0.0)),
                bbox=det.get("bbox", []),
                worker_track_id=matched_worker,
                zone=zone
            ))

        db.commit()
        db.refresh(analysis_record)

    msg = None
    if not detections and not persons and general_objects:
        msg = "No PPE or workers detected. The PPE model is trained on construction-site imagery; try a photo with workers on a site."
    elif not detections and not persons:
        msg = "No objects detected in the uploaded image. Try an image with higher lighting or closer subjects."

    return {
        "analysis_id": analysis_record.id if analysis_record else None,
        "image_uid": image_uid,
        "analysis_session_id": analysis_session_id,
        "image_hash": image_hash,
        "image_metadata": image_metadata,
        "zone": zone,
        "uploaded_at": uploaded_at,
        "analysis_started_at": analysis_started_at,
        "analysis_completed_at": analysis_completed_at,
        "original_url": original_url,
        "annotated_url": annotated_url,
        "model": model_meta_resp,
        "mode": effective_mode,
        "inference_ms": inference_ms,
        "image_size": {"w": orig_w, "h": orig_h},
        "detections": detections,
        "persons": persons,
        "summary": summary_data,
        "general_objects": general_objects,
        "hazards_created": hazards_created,
        "recommendations": recommendations,
        "message": msg,
        "risk_score_before": risk_score_before,
        "risk_score_after": risk_score_after
    }

def _generate_hazard_candidates(detections: List[Dict[str, Any]], project_id: int, db: Session):
    """Generates hazard and incident candidates based on violations."""
    from app.models import Hazard
    existing_open = db.query(Hazard).filter(Hazard.project_id == project_id, Hazard.status == "Open").all()
    existing_titles = {h.title for h in existing_open}

    hazard_candidates = []
    incident_candidates = []
    created_titles = set()

    for d in detections:
        cname = d.get("class_name", "")
        conf = d.get("confidence", 0.0)
        kind = d.get("kind", "")
        low = cname.lower()

        if kind == "ppe_missing" and ("hardhat" in low or "helmet" in low):
            title = "Worker without helmet"
            if title not in existing_titles and title not in created_titles:
                created_titles.add(title)
                hazard_candidates.append({
                    "project_id": project_id,
                    "title": title,
                    "category": "PPE",
                    "severity": 4,
                    "likelihood": 4,
                    "hazard_score": calculate_hazard_score(4, 4),
                    "source": "vision",
                    "description": f"Worker detected without safety hardhat (confidence {conf:.2f}).",
                    "status": "Open",
                    "recommendation": "Enforce mandatory helmet policy on active site."
                })
                incident_candidates.append({
                    "project_id": project_id,
                    "title": "Missing hard hat violation detected by vision system",
                    "incident_type": "PPE Violation",
                    "severity": "High",
                    "status": "Open"
                })

        elif kind == "ppe_missing" and "vest" in low:
            title = "Worker without high-visibility vest"
            if title not in existing_titles and title not in created_titles:
                created_titles.add(title)
                hazard_candidates.append({
                    "project_id": project_id,
                    "title": title,
                    "category": "PPE",
                    "severity": 3,
                    "likelihood": 4,
                    "hazard_score": calculate_hazard_score(3, 4),
                    "source": "vision",
                    "description": f"Worker detected without reflective safety vest (confidence {conf:.2f}).",
                    "status": "Open",
                    "recommendation": "Issue reflective safety vest before entry into vehicular transit areas."
                })

        elif kind == "ppe_missing" and "glove" in low:
            title = "Worker without safety gloves"
            if title not in existing_titles and title not in created_titles:
                created_titles.add(title)
                hazard_candidates.append({
                    "project_id": project_id,
                    "title": title,
                    "category": "PPE",
                    "severity": 3,
                    "likelihood": 3,
                    "hazard_score": calculate_hazard_score(3, 3),
                    "source": "vision",
                    "description": f"Worker detected handling materials without protective gloves (confidence {conf:.2f}).",
                    "status": "Open",
                    "recommendation": "Provide cut-resistant task-specific safety gloves."
                })

    return hazard_candidates, incident_candidates

# Backwards compatibility functions for tests and images.py
def is_missing_ppe_class(name: str) -> bool:
    return classify_class_name(name) == "ppe_missing"

def is_ppe_item(name: str) -> bool:
    return classify_class_name(name) in {"ppe_worn", "ppe_missing"}

def boxes_are_near_or_overlapping(box1: List[float], box2: List[float], max_distance: float = 100.0) -> bool:
    """Checks if two boxes are within proximity or overlapping."""
    x1_min, y1_min, x1_max, y1_max = box1
    x2_min, y2_min, x2_max, y2_max = box2

    # Edge-to-edge distance
    dx = max(0.0, max(x1_min - x2_max, x2_min - x1_max))
    dy = max(0.0, max(y1_min - y2_max, y2_min - y1_max))
    edge_dist = (dx ** 2 + dy ** 2) ** 0.5
    if edge_dist <= max_distance:
        return True

    # Center distance
    c1 = ((x1_min + x1_max) / 2, (y1_min + y1_max) / 2)
    c2 = ((x2_min + x2_max) / 2, (y2_min + y2_max) / 2)
    dist = ((c1[0] - c2[0]) ** 2 + (c1[1] - c2[1]) ** 2) ** 0.5
    return dist <= 150.0

def calculate_compliance(worn_count: int, missing_count: int) -> Optional[float]:
    total = worn_count + missing_count
    if total == 0:
        return None
    return round((worn_count / total) * 100.0, 1)

def determine_risk_level(compliance: Optional[float], has_missing_helmet: bool = False, missing_count: int = 0) -> str:
    if has_missing_helmet or (compliance is not None and compliance < 60.0):
        return "High"
    if missing_count > 0 or (compliance is not None and compliance < 85.0):
        return "Moderate"
    return "Low"

def generate_recommendations(violations: List[Dict[str, Any]], has_conflict: bool = False) -> List[str]:
    recs = []
    types = [v.get("type", "").lower() for v in violations]
    if any("hardhat" in t or "helmet" in t for t in types):
        recs.append("Stop work in the area until helmets are worn and enforce a strict no-helmet-no-entry rule at the site gate.")
    if any("vest" in t for t in types):
        recs.append("Equip workers with high-visibility reflective safety vests before permitting entry into active machinery transit zones.")
    if any("glove" in t for t in types):
        recs.append("Provide task-appropriate cut-resistant safety gloves.")
    if has_conflict:
        recs.append("Erect physical jersey barriers separating pedestrian walkways from mobile equipment paths.")
    return recs

def classify_detections(
    detections: List[Dict[str, Any]],
    project_id: Optional[int] = None,
    existing_open_titles: Optional[Set[str]] = None
) -> Any:
    """Supports both test-suite rule generator signature and summary dictionary signature."""
    if project_id is not None or existing_open_titles is not None:
        existing = existing_open_titles or set()
        hazards = []
        incidents = []
        has_helmet_violation = False

        for d in detections:
            cname = d.get("class_name", "")
            low = cname.lower()
            conf = d.get("confidence", 0.0)
            is_miss = d.get("is_missing_ppe", False) or classify_class_name(cname) == "ppe_missing"

            if is_miss and any(k in low for k in ["hardhat", "helmet", "head"]):
                has_helmet_violation = True
                title = "Worker without helmet"
                if title not in existing and not any(h["title"] == title for h in hazards):
                    hazards.append({
                        "project_id": project_id,
                        "title": title,
                        "category": "PPE",
                        "severity": 4,
                        "likelihood": 4,
                        "hazard_score": calculate_hazard_score(4, 4),
                        "source": "vision"
                    })

            elif is_miss and any(k in low for k in ["vest", "hi_vis", "hivis"]):
                title = "Worker without high-visibility vest"
                if title not in existing and not any(h["title"] == title for h in hazards):
                    hazards.append({
                        "project_id": project_id,
                        "title": title,
                        "category": "PPE",
                        "severity": 3,
                        "likelihood": 4,
                        "hazard_score": calculate_hazard_score(3, 4),
                        "source": "vision"
                    })

        # Incident on missing helmet
        if has_helmet_violation:
            incidents.append({
                "project_id": project_id,
                "title": "Missing hard hat violation detected by vision system",
                "incident_type": "PPE Violation",
                "severity": "High",
                "status": "Open"
            })

        # Check vehicle-pedestrian conflict
        persons = [d for d in detections if d.get("class_name", "").lower() in PERSON_KEYWORDS or d.get("kind") == "person"]
        vehicles = [d for d in detections if any(v in d.get("class_name", "").lower() for v in VEHICLE_KEYWORDS) or d.get("kind") == "vehicle"]
        for p in persons:
            p_b = p.get("bbox") or p.get("box", [0, 0, 0, 0])
            for v in vehicles:
                v_b = v.get("bbox") or v.get("box", [0, 0, 0, 0])
                if boxes_are_near_or_overlapping(p_b, v_b):
                    title = "Pedestrian-vehicle conflict"
                    if title not in existing and not any(h["title"] == title for h in hazards):
                        hazards.append({
                            "project_id": project_id,
                            "title": title,
                            "category": "Equipment",
                            "severity": 4,
                            "likelihood": 3,
                            "hazard_score": calculate_hazard_score(4, 3),
                            "source": "vision"
                        })
                    break

        return hazards, incidents

    worn = sum(1 for d in detections if d.get("kind") == "ppe_worn")
    missing = sum(1 for d in detections if d.get("kind") == "ppe_missing")
    persons = sum(1 for d in detections if d.get("kind") == "person")
    return {
        "worn": worn,
        "missing": missing,
        "persons": persons,
        "compliance_pct": calculate_compliance(worn, missing)
    }

def analyze_image_file(image_path: Path, model_path: Optional[str] = None) -> Tuple[List[Dict[str, Any]], Optional[Path], str]:
    """
    Analyzes a saved image file using PPE model or fallback COCO model,
    renders an annotated copy alongside the original, and returns (detections, annotated_path, note).
    """
    image_path = Path(image_path)
    ppe_model, person_model, fallback_model = get_loaded_models()
    active_model = ppe_model or fallback_model
    if not active_model:
        return [], None, "vision model unavailable"

    try:
        with Image.open(image_path) as im:
            im_rgb = ImageOps.exif_transpose(im).convert("RGB")
            if ppe_model is not None and person_model is not None and VISION_MODE == "two_stage":
                detections, persons = _run_two_stage_inference(im_rgb, ppe_model, person_model)
            else:
                detections, persons = _run_single_stage_inference(im_rgb, active_model)

            annotated_path = None
            if detections or persons:
                annotated_img = render_annotated_image(im_rgb, detections, persons)
                annotated_path = image_path.parent / f"annotated_{image_path.name}"
                annotated_img.save(annotated_path, format="JPEG", quality=88)

            note = "analyzed with PPE model" if active_model == ppe_model else "analyzed with fallback COCO model"
            return detections, annotated_path, note
    except Exception as e:
        logger.warning(f"[Vision] analyze_image_file error: {e}")
        return [], None, f"vision inference error: {str(e)}"

