import os
import sys
import shutil
import argparse
import logging
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any
import yaml

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("prepare_dataset")

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}

def find_dataset_root(candidate_paths: List[Path]) -> Optional[Path]:
    """Finds the first directory containing train/val splits or data.yaml."""
    for p in candidate_paths:
        if not p.exists():
            continue
        # Check if train split exists here
        if (p / "train").exists() or (p / "images" / "train").exists():
            return p
        if (p / "data.yaml").exists() or (p / "dataset.yaml").exists():
            return p
    return None

def find_yaml_file(search_dirs: List[Path]) -> Optional[Path]:
    """Search for data.yaml or dataset.yaml in given dirs and their parents."""
    for d in search_dirs:
        if not d.exists():
            continue
        for name in ["data.yaml", "dataset.yaml", "data.yml", "dataset.yml"]:
            cand = d / name
            if cand.is_file():
                return cand
        # Also check parent
        parent = d.parent
        for name in ["data.yaml", "dataset.yaml", "data.yml", "dataset.yml"]:
            cand = parent / name
            if cand.is_file():
                return cand
    return None

def extract_class_names(yaml_path: Optional[Path], dataset_root: Path) -> List[str]:
    """Extracts class names from YAML, classes.txt, or obj.names."""
    if yaml_path and yaml_path.exists():
        try:
            with open(yaml_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
            if data and "names" in data:
                names = data["names"]
                if isinstance(names, list):
                    return [str(n).strip() for n in names]
                elif isinstance(names, dict):
                    # Sort by integer keys
                    sorted_items = sorted([(int(k), str(v).strip()) for k, v in names.items()])
                    return [v for _, v in sorted_items]
        except Exception as e:
            logger.warning(f"Could not parse class names from {yaml_path}: {e}")

    # Check classes.txt or obj.names
    for cand in [dataset_root / "classes.txt", dataset_root / "obj.names", dataset_root.parent / "classes.txt"]:
        if cand.is_file():
            with open(cand, "r", encoding="utf-8") as f:
                lines = [line.strip() for line in f if line.strip()]
                if lines:
                    return lines

    # Check ml/dataset_classes.txt if provided by user
    ml_classes = dataset_root.parent / "ml" / "dataset_classes.txt"
    if ml_classes.is_file():
        with open(ml_classes, "r", encoding="utf-8") as f:
            lines = [line.strip() for line in f if line.strip()]
            if lines:
                return lines

    return []

def detect_split_dirs(root: Path) -> Dict[str, Tuple[Optional[Path], Optional[Path]]]:
    """
    Detect train, val/valid, test splits in layouts:
    Layout A: <root>/<split>/images and <root>/<split>/labels
    Layout B: <root>/images/<split> and <root>/labels/<split>
    Layout C: <root>/<split> (where images and labels might be co-located or under subfolders)
    """
    splits = {"train": (None, None), "val": (None, None), "test": (None, None)}

    val_aliases = ["valid", "val", "validation"]

    # Check Layout A: <root>/<split>/images & <root>/<split>/labels
    for split_key in ["train", "val", "test"]:
        names_to_try = [split_key] if split_key != "val" else val_aliases
        for sname in names_to_try:
            img_dir = root / sname / "images"
            lbl_dir = root / sname / "labels"
            if img_dir.is_dir():
                splits[split_key] = (img_dir, lbl_dir if lbl_dir.is_dir() else None)
                break

    # If not found, check Layout B: <root>/images/<split> & <root>/labels/<split>
    for split_key in ["train", "val", "test"]:
        if splits[split_key][0] is None:
            names_to_try = [split_key] if split_key != "val" else val_aliases
            for sname in names_to_try:
                img_dir = root / "images" / sname
                lbl_dir = root / "labels" / sname
                if img_dir.is_dir():
                    splits[split_key] = (img_dir, lbl_dir if lbl_dir.is_dir() else None)
                    break

    # If still not found, check if <root>/<split> directly has images
    for split_key in ["train", "val", "test"]:
        if splits[split_key][0] is None:
            names_to_try = [split_key] if split_key != "val" else val_aliases
            for sname in names_to_try:
                cand_dir = root / sname
                if cand_dir.is_dir():
                    # Check if there are image files directly in cand_dir
                    has_imgs = any(f.suffix.lower() in IMAGE_EXTENSIONS for f in cand_dir.iterdir() if f.is_file())
                    if has_imgs:
                        lbl_dir = root / f"{sname}_labels"
                        if not lbl_dir.is_dir():
                            lbl_dir = cand_dir
                        splits[split_key] = (cand_dir, lbl_dir)
                        break

    return splits

def convert_voc_or_coco_if_needed(img_dir: Path, lbl_dir: Path):
    """Fallback converter if labels are Pascal VOC XML or COCO JSON."""
    if not lbl_dir.exists():
        lbl_dir.mkdir(parents=True, exist_ok=True)

    xml_files = list(lbl_dir.glob("*.xml")) + list(img_dir.glob("*.xml"))
    if xml_files:
        try:
            import xml.etree.ElementTree as ET
            from PIL import Image
            logger.info(f"Converting {len(xml_files)} Pascal VOC XML labels to YOLO txt in {lbl_dir}...")
            for xml_path in xml_files:
                tree = ET.parse(xml_path)
                root = tree.getroot()
                size = root.find("size")
                if size is not None:
                    w = float(size.find("width").text)
                    h = float(size.find("height").text)
                else:
                    img_match = img_dir / f"{xml_path.stem}.jpg"
                    if not img_match.exists():
                        continue
                    with Image.open(img_match) as im:
                        w, h = im.size
                if w <= 0 or h <= 0:
                    continue

                yolo_lines = []
                for obj in root.findall("object"):
                    bndbox = obj.find("bndbox")
                    if bndbox is None:
                        continue
                    xmin = float(bndbox.find("xmin").text)
                    ymin = float(bndbox.find("ymin").text)
                    xmax = float(bndbox.find("xmax").text)
                    ymax = float(bndbox.find("ymax").text)
                    
                    x_center = ((xmin + xmax) / 2.0) / w
                    y_center = ((ymin + ymax) / 2.0) / h
                    bw = (xmax - xmin) / w
                    bh = (ymax - ymin) / h
                    yolo_lines.append(f"0 {x_center:.6f} {y_center:.6f} {bw:.6f} {bh:.6f}")

                target_txt = lbl_dir / f"{xml_path.stem}.txt"
                with open(target_txt, "w", encoding="utf-8") as out_f:
                    out_f.write("\n".join(yolo_lines))
        except Exception as e:
            logger.warning(f"Error during VOC XML conversion: {e}")

def count_and_verify_split(
    img_dir: Path,
    lbl_dir: Optional[Path],
    class_names: List[str]
) -> Tuple[int, int, Dict[int, int], List[str]]:
    """
    Verifies image-label pairs, counts images, labels, instances per class,
    and returns (valid_img_count, valid_lbl_count, class_counts, warnings).
    """
    warnings = []
    class_counts: Dict[int, int] = {}
    valid_images = 0
    valid_labels = 0

    if not img_dir or not img_dir.exists():
        return 0, 0, class_counts, [f"Image directory {img_dir} does not exist."]

    if lbl_dir is None or not lbl_dir.exists():
        warnings.append(f"Label directory for {img_dir.name} does not exist.")
        return 0, 0, class_counts, warnings

    convert_voc_or_coco_if_needed(img_dir, lbl_dir)

    img_files = [f for f in img_dir.iterdir() if f.is_file() and f.suffix.lower() in IMAGE_EXTENSIONS]
    for img_path in img_files:
        valid_images += 1
        lbl_path = lbl_dir / f"{img_path.stem}.txt"
        if not lbl_path.exists():
            warnings.append(f"Missing label file: {lbl_path.name} for image {img_path.name}")
            continue

        valid_labels += 1
        try:
            with open(lbl_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            for line_idx, line in enumerate(lines):
                line = line.strip()
                if not line:
                    continue
                parts = line.split()
                if len(parts) < 5:
                    warnings.append(f"Corrupt label line in {lbl_path.name}:{line_idx+1}: '{line}'")
                    continue
                try:
                    cls_id = int(parts[0])
                    class_counts[cls_id] = class_counts.get(cls_id, 0) + 1
                except ValueError:
                    warnings.append(f"Non-integer class id in {lbl_path.name}:{line_idx+1}: '{parts[0]}'")
        except Exception as e:
            warnings.append(f"Failed to read label {lbl_path.name}: {e}")

    return valid_images, valid_labels, class_counts, warnings

def prepare_dataset(src: Optional[str] = None) -> Path:
    logger.info("==================================================")
    logger.info(" BuildSure AI - Dataset Inspection & Preparation ")
    logger.info("==================================================")

    project_root = Path(__file__).resolve().parent.parent

    # Candidate roots
    candidates = []
    if src:
        candidates.append(Path(src).resolve())
    candidates.extend([
        project_root / "ml" / "dataset",
        project_root,
        Path("D:/Ai_Risk_Management"),
        Path.cwd()
    ])

    dataset_root = find_dataset_root(candidates)
    if not dataset_root:
        raise SystemExit(
            "ERROR: Could not locate dataset source folders ('train', 'valid', 'test' or data.yaml). "
            f"Searched: {[str(c) for c in candidates]}"
        )

    logger.info(f"Dataset root identified at: {dataset_root}")

    # Find existing YAML
    yaml_path = find_yaml_file([dataset_root, dataset_root.parent, project_root])
    if yaml_path:
        logger.info(f"Found source YAML: {yaml_path}")
    else:
        logger.info("No source YAML found. Will scan labels or classes file.")

    # Class names
    class_names = extract_class_names(yaml_path, dataset_root)
    if class_names:
        logger.info(f"Loaded {len(class_names)} class names: {class_names}")
    else:
        logger.warning(
            "WARNING: No class names found in data.yaml or classes.txt. "
            "Classes will be inferred from label IDs as class_0, class_1, etc. "
            "To provide real names, write one name per line into ml/dataset_classes.txt"
        )

    # Detect splits
    splits = detect_split_dirs(dataset_root)
    train_imgs, train_lbls = splits["train"]
    val_imgs, val_lbls = splits["val"]
    test_imgs, test_lbls = splits["test"]

    logger.info(f"Detected splits:")
    logger.info(f"  Train: images={train_imgs}, labels={train_lbls}")
    logger.info(f"  Val:   images={val_imgs}, labels={val_lbls}")
    logger.info(f"  Test:  images={test_imgs}, labels={test_lbls}")

    if not train_imgs or not train_imgs.exists():
        raise SystemExit(f"ERROR: Train images folder could not be found under {dataset_root}!")

    # Check if validation split exists; if not, create an 80/20 train/val split
    if not val_imgs or not val_imgs.exists():
        logger.warning("No validation split detected. Creating an 80/20 train/val split in ml/dataset/...")
        val_dir = project_root / "ml" / "dataset" / "valid"
        val_imgs = val_dir / "images"
        val_lbls = val_dir / "labels"
        val_imgs.mkdir(parents=True, exist_ok=True)
        val_lbls.mkdir(parents=True, exist_ok=True)

        all_train_imgs = [f for f in train_imgs.iterdir() if f.is_file() and f.suffix.lower() in IMAGE_EXTENSIONS]
        val_count = max(1, int(len(all_train_imgs) * 0.2))
        logger.info(f"Copying {val_count} images to validation split...")
        for img_f in all_train_imgs[:val_count]:
            shutil.copy2(img_f, val_imgs / img_f.name)
            lbl_f = train_lbls / f"{img_f.stem}.txt" if train_lbls else None
            if lbl_f and lbl_f.exists():
                shutil.copy2(lbl_f, val_lbls / lbl_f.name)

    # Count and verify each split
    split_stats = {}
    all_class_counts: Dict[int, Dict[str, int]] = {}
    all_warnings = []

    for s_name, (i_dir, l_dir) in [("train", (train_imgs, train_lbls)),
                                   ("val", (val_imgs, val_lbls)),
                                   ("test", (test_imgs, test_lbls))]:
        if i_dir and i_dir.exists():
            n_imgs, n_lbls, c_counts, warns = count_and_verify_split(i_dir, l_dir, class_names)
            split_stats[s_name] = (n_imgs, n_lbls)
            all_warnings.extend(warns)
            for cid, cnt in c_counts.items():
                if cid not in all_class_counts:
                    all_class_counts[cid] = {"train": 0, "val": 0, "test": 0, "total": 0}
                all_class_counts[cid][s_name] = cnt
                all_class_counts[cid]["total"] += cnt
        else:
            split_stats[s_name] = (0, 0)

    # Verify we have valid pairs
    total_valid_pairs = sum(s[1] for s in split_stats.values())
    if total_valid_pairs == 0:
        raise SystemExit(
            "ERROR: Zero valid image-label pairs found across all splits! "
            "Please check that label files match image stems."
        )

    # Inferred class names if missing
    max_cid = max(all_class_counts.keys()) if all_class_counts else -1
    if not class_names:
        class_names = [f"class_{i}" for i in range(max_cid + 1)]
    elif len(class_names) <= max_cid:
        for i in range(len(class_names), max_cid + 1):
            class_names.append(f"class_{i}")

    # Print summary table
    print("\n" + "=" * 80)
    print(f"{'SPLIT SUMMARY':^80}")
    print("=" * 80)
    print(f"{'Split':<12} | {'Images Found':<15} | {'Labels Matched':<15} | {'Status':<15}")
    print("-" * 80)
    for s_name in ["train", "val", "test"]:
        n_img, n_lbl = split_stats.get(s_name, (0, 0))
        status = "OK" if n_img > 0 and n_img == n_lbl else ("Empty" if n_img == 0 else f"{n_img-n_lbl} unlabelled")
        print(f"{s_name:<12} | {n_img:<15} | {n_lbl:<15} | {status:<15}")
    print("=" * 80)

    print("\n" + "=" * 80)
    print(f"{'CLASS INSTANCE DISTRIBUTION':^80}")
    print("=" * 80)
    print(f"{'ID':<4} | {'Class Name':<25} | {'Train':<8} | {'Val':<8} | {'Test':<8} | {'Total':<8}")
    print("-" * 80)
    for cid in sorted(all_class_counts.keys()):
        cname = class_names[cid] if cid < len(class_names) else f"class_{cid}"
        counts = all_class_counts[cid]
        print(f"{cid:<4} | {cname:<25} | {counts['train']:<8} | {counts['val']:<8} | {counts['test']:<8} | {counts['total']:<8}")
    print("=" * 80 + "\n")

    if all_warnings:
        logger.warning(f"Recorded {len(all_warnings)} warnings during inspection (first 5):")
        for w in all_warnings[:5]:
            logger.warning(f"  - {w}")

    # Generate data_resolved.yaml
    output_dir = project_root / "ml" / "dataset"
    output_dir.mkdir(parents=True, exist_ok=True)
    resolved_yaml_path = output_dir / "data_resolved.yaml"

    # Forward slash absolute paths
    train_abs = str(train_imgs.resolve()).replace("\\", "/")
    val_abs = str(val_imgs.resolve()).replace("\\", "/")
    test_abs = str(test_imgs.resolve()).replace("\\", "/") if test_imgs and test_imgs.exists() else None

    yaml_data: Dict[str, Any] = {
        "train": train_abs,
        "val": val_abs,
        "nc": len(class_names),
        "names": class_names
    }
    if test_abs:
        yaml_data["test"] = test_abs

    with open(resolved_yaml_path, "w", encoding="utf-8") as f:
        yaml.dump(yaml_data, f, sort_keys=False, default_flow_style=None)

    logger.info(f"Successfully generated resolved dataset configuration: {resolved_yaml_path}")

    # Double-check by loading the yaml and counting files
    with open(resolved_yaml_path, "r", encoding="utf-8") as f:
        loaded = yaml.safe_load(f)

    for key in ["train", "val"]:
        p = Path(loaded[key])
        cnt = len([f for f in p.iterdir() if f.is_file() and f.suffix.lower() in IMAGE_EXTENSIONS])
        logger.info(f"Verified YAML path '{key}': {p} contains {cnt} images.")
        assert cnt > 0, f"Error: Verified path for {key} has 0 images!"

    print(f"\n[DONE] Dataset preparation complete! Use '{resolved_yaml_path}' for training.\n")
    return resolved_yaml_path

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="BuildSure AI Dataset Inspector & Preparer")
    parser.add_argument("--src", type=str, default=None, help="Path to dataset root folder containing train/valid/test")
    args = parser.parse_args()
    prepare_dataset(args.src)
