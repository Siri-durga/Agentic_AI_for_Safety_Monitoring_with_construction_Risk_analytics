# Google Colab (Free T4 GPU) Training Guide for BuildSure AI PPE Model

This guide provides exact copy-paste cells to train the high-accuracy **BuildSure AI Construction-PPE** model on a free Google Colab T4 GPU.

---

## Cell 1: Select T4 GPU Runtime & Verify CUDA
Navigate to **Runtime** > **Change runtime type**, select **T4 GPU**, then run:

```python
import torch
print("CUDA Available:", torch.cuda.is_available())
if torch.cuda.is_available():
    print("Device Name:", torch.cuda.get_device_name(0))
    print("Memory:", round(torch.cuda.get_device_properties(0).total_memory / 1e9, 2), "GB")
else:
    raise RuntimeError("GPU not detected! Please go to Runtime -> Change runtime type -> T4 GPU.")
```

---

## Cell 2: Install Pinned Dependencies
Run:

```bash
!pip install --upgrade pip
!pip install ultralytics==8.3.197 opencv-python-headless==4.10.0.84 "numpy<2" pyyaml pillow
```

---

## Cell 3: Mount Google Drive & Extract Dataset
Zip your dataset (`train`, `valid`, `test` folders) as `dataset.zip` and upload to your Google Drive root (or Colab session):

```python
from google.colab import drive
import os

drive.mount('/content/drive')

# Make workspace directory
!mkdir -p /content/buildsure_ml
%cd /content/buildsure_ml

# Unzip dataset from Google Drive (or change path to uploaded zip)
!unzip -q /content/drive/MyDrive/dataset.zip -d /content/buildsure_ml/
```

---

## Cell 4: Download / Create Preparation & Training Scripts
If you haven't uploaded `ml/prepare_dataset.py` and `ml/train_ppe.py`, create the `ml` folder and place them there:

```bash
!mkdir -p /content/buildsure_ml/ml
```

Upload `prepare_dataset.py` and `train_ppe.py` into `/content/buildsure_ml/ml/`, then run:

```bash
!python /content/buildsure_ml/ml/prepare_dataset.py --src /content/buildsure_ml
```

---

## Cell 5: Run Full Production Training (YOLOv8s, 100 Epochs, 640px)
Run the training script with advanced augmentation and cosine learning rate:

```bash
!python /content/buildsure_ml/ml/train_ppe.py --model yolov8s.pt --epochs 100 --imgsz 640 --batch 16
```

> **Estimated Duration:** ~20–30 minutes on a free T4 GPU.  
> **Target Metrics:** mAP50 ~70–85%, with high recall on hardhats, vests, masks, and workers.

---

## Cell 6: Download Trained Weights & Results Ledger
Run this cell to download the final weights and training metrics:

```python
from google.colab import files

# Download best model weights
files.download('/content/buildsure_ml/ml/runs/ppe/weights/best.pt')

# Download training logs
files.download('/content/buildsure_ml/ml/runs/ppe/results.csv')
```

---

## Cell 7: Install in BuildSure AI
1. Copy the downloaded `best.pt` file into your local project directory:
   ```
   D:\Ai_Risk_Management\backend\models\ppe_best.pt
   ```
2. Restart the backend:
   ```powershell
   # Local:
   cd D:\Ai_Risk_Management\backend
   ..\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
   ```
3. Open `http://localhost:5173/app/vision`. The top banner will immediately update with the new high-accuracy model status and mAP50 score.
