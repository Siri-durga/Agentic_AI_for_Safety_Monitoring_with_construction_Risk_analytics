"""
BuildSure AI — Extra Dataset Merger Tool
Merges an extra YOLO-format dataset from ml/extra_datasets/<name>/ into the main training set
by remapping class names to the primary dataset's class list via a YAML mapping file.
"""

import os
import sys
import shutil
import argparse
import yaml
from pathlib import Path
from collections import defaultdict

CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CURRENT_DIR.parent

def load_yaml(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def merge_extra_dataset(
    extra_dataset_dir: Path,
    mapping_yaml_path: Path = None,
    main_dataset_yaml: Path = None,
    split_target: str = "train"
):
    print("=" * 70)
    print(" BuildSure AI - Extra Dataset Merger Tool")
    print(f" Source Extra Dataset: {extra_dataset_dir}")
    print("=" * 70)

    if not main_dataset_yaml:
        main_dataset_yaml = PROJECT_ROOT / "ml" / "dataset" / "data_resolved.yaml"

    if not main_dataset_yaml.exists():
        raise FileNotFoundError(f"Main dataset yaml not found at: {main_dataset_yaml}")

    main_cfg = load_yaml(main_dataset_yaml)
    main_classes = main_cfg.get("names", [])
    if isinstance(main_classes, dict):
        main_classes = [main_classes[i] for i in range(len(main_classes))]
    main_class_to_id = {name: i for i, name in enumerate(main_classes)}

    print(f"Main Dataset Target Classes ({len(main_classes)}): {main_classes}")

    # Load mapping file if provided, otherwise look for mapping.yaml in extra dataset
    if not mapping_yaml_path:
        mapping_yaml_path = extra_dataset_dir / "mapping.yaml"

    remap_dict = {}
    if mapping_yaml_path.exists():
        print(f"Loading class mapping from: {mapping_yaml_path}")
        map_cfg = load_yaml(mapping_yaml_path)
        remap_dict = map_cfg.get("mapping", map_cfg)
    else:
        print("[INFO] No mapping.yaml found. Attempting 1-to-1 exact string matching.")

    # Locate images and labels in extra dataset
    extra_img_dir = None
    extra_lbl_dir = None

    for sub in [extra_dataset_dir / "images", extra_dataset_dir / split_target / "images", extra_dataset_dir]:
        if sub.exists() and any(f.suffix.lower() in {".jpg", ".png", ".jpeg"} for f in sub.iterdir() if f.is_file()):
            extra_img_dir = sub
            break

    if not extra_img_dir:
        raise FileNotFoundError(f"Could not locate image files in {extra_dataset_dir}")

    # Locate labels
    if (extra_img_dir.parent / "labels").exists():
        extra_lbl_dir = extra_img_dir.parent / "labels"
    elif (extra_dataset_dir / "labels").exists():
        extra_lbl_dir = extra_dataset_dir / "labels"
    else:
        extra_lbl_dir = extra_img_dir

    # Source extra class names
    extra_classes = []
    extra_yaml = extra_dataset_dir / "data.yaml"
    if extra_yaml.exists():
        e_cfg = load_yaml(extra_yaml)
        extra_classes = e_cfg.get("names", [])
        if isinstance(extra_classes, dict):
            extra_classes = [extra_classes[i] for i in range(len(extra_classes))]

    print(f"Extra Dataset Classes ({len(extra_classes)}): {extra_classes}")

    # Destination paths in main dataset
    target_img_dir = Path(main_cfg.get(split_target, ""))
    if not target_img_dir.exists():
        raise FileNotFoundError(f"Target split directory not found: {target_img_dir}")
    target_lbl_dir = target_img_dir.parent / "labels" if target_img_dir.parent.joinpath("labels").exists() else target_img_dir.parent / "labels" / target_img_dir.name
    target_lbl_dir.mkdir(parents=True, exist_ok=True)

    img_files = [f for f in extra_img_dir.iterdir() if f.is_file() and f.suffix.lower() in {".jpg", ".jpeg", ".png"}]
    print(f"Found {len(img_files)} candidate images in extra dataset.")

    imported_images = 0
    imported_instances = defaultdict(int)
    skipped_instances = defaultdict(int)

    dataset_tag = extra_dataset_dir.name

    for img_p in img_files:
        lbl_p = extra_lbl_dir / f"{img_p.stem}.txt"
        if not lbl_p.exists():
            continue

        valid_lines = []
        with open(lbl_p, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split()
                if len(parts) >= 5:
                    src_cls_id = int(parts[0])
                    src_name = extra_classes[src_cls_id] if src_cls_id < len(extra_classes) else str(src_cls_id)
                    
                    # Remap
                    target_name = remap_dict.get(src_name, src_name)
                    if target_name in main_class_to_id:
                        new_cls_id = main_class_to_id[target_name]
                        valid_lines.append(f"{new_cls_id} {parts[1]} {parts[2]} {parts[3]} {parts[4]}\n")
                        imported_instances[target_name] += 1
                    else:
                        skipped_instances[src_name] += 1

        if not valid_lines:
            continue

        # Copy image with unique prefixed name
        new_stem = f"extra_{dataset_tag}_{img_p.stem}"
        dest_img_p = target_img_dir / f"{new_stem}{img_p.suffix}"
        dest_lbl_p = target_lbl_dir / f"{new_stem}.txt"

        shutil.copy2(img_p, dest_img_p)
        with open(dest_lbl_p, "w", encoding="utf-8") as f:
            f.writelines(valid_lines)

        imported_images += 1

    print("\n" + "=" * 50)
    print("           IMPORT RESULTS SUMMARY             ")
    print("=" * 50)
    print(f"  Successfully Added Images : {imported_images}")
    print(f"  Imported Target Instances : {sum(imported_instances.values())}")
    for cname, cnt in sorted(imported_instances.items(), key=lambda x: x[1], reverse=True):
        print(f"    - {cname:<20}: +{cnt}")
    if skipped_instances:
        print(f"\n  Skipped Unmapped Instances: {sum(skipped_instances.values())}")
        for sname, cnt in sorted(skipped_instances.items(), key=lambda x: x[1], reverse=True):
            print(f"    - {sname:<20}: {cnt} skipped")
    print("=" * 50)

    print("\n[OK] Extra dataset merge complete. Retrain with ml/train_ppe.py to include new images.")

def main():
    parser = argparse.ArgumentParser(description="Merge extra YOLO dataset into BuildSure AI.")
    parser.add_argument("extra_dataset", type=str, help="Directory name inside ml/extra_datasets/ or full path.")
    parser.add_argument("--mapping", type=str, default=None, help="Path to mapping.yaml")
    parser.add_argument("--split", type=str, default="train", choices=["train", "valid", "val"], help="Target split")
    args = parser.parse_args()

    extra_p = Path(args.extra_dataset)
    if not extra_p.is_absolute():
        extra_p = PROJECT_ROOT / "ml" / "extra_datasets" / args.extra_dataset

    mapping_p = Path(args.mapping) if args.mapping else None
    if mapping_p and not mapping_p.is_absolute():
        mapping_p = PROJECT_ROOT / mapping_p

    merge_extra_dataset(extra_p, mapping_p, split_target=args.split)

if __name__ == "__main__":
    main()
