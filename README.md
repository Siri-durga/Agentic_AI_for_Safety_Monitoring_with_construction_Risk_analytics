# BuildSure AI — Agentic Construction Risk Intelligence Platform

**BuildSure AI** is an intelligent command center designed to monitor construction site telemetry, detect hazards early, compute dynamic risk indices, formulate actionable agentic mitigations, and present portfolio risk analytics on a modern web dashboard.

Scoped to **Milestone 1: Site Risk Monitoring & Hazard Detection**.

---

## Table of Contents
1. [Product Overview & Architecture](#product-overview--architecture)
2. [Tech Stack](#tech-stack)
3. [Prerequisites](#prerequisites)
4. [Quickstart (Docker Compose)](#quickstart-docker-compose)
5. [Local Development Setup](#local-development-setup)
6. [Demo Credentials](#demo-credentials)
7. [Risk Scoring Formulas](#risk-scoring-formulas)
8. [Site Risk Agent Workflow (LangGraph)](#site-risk-agent-workflow-langgraph)
9. [Computer Vision & PPE Detection](#computer-vision--ppe-detection)
10. [OSHA Benchmark Dataset Guide](#osha-benchmark-dataset-guide)
11. [Google Colab PPE Model Training](#google-colab-ppe-model-training)
12. [API Reference](#api-reference)
13. [Running Tests & Quality Assurance](#running-tests--quality-assurance)
14. [Dataset Sources, Licenses & Known Limitations](#dataset-sources-licenses--known-limitations)

---

## Product Overview & Architecture

Construction sites face delayed incident reporting where hazards are frequently identified only after an accident occurs. BuildSure AI shifts safety management from reactive compliance to proactive early detection.

### High-Level Architecture
```
                                +-----------------------------------+
                                |   BuildSure AI React Dashboard    |
                                |  (Port 5173 - Vite, Tailwind CSS) |
                                +-----------------+-----------------+
                                                  |
                                             REST | JWT Auth
                                                  v
                                +-----------------------------------+
                                |       FastAPI Backend API         |
                                |       (Port 8000 - Python)        |
                                +-----+-------------+-------------+-+
                                      |             |             |
                 +--------------------+             |             +---------------------+
                 |                                  |                                   |
                 v                                  v                                   v
  +-----------------------------+    +-----------------------------+    +-----------------------------+
  |    LangGraph Agent Flow     |    |   Computer Vision Service   |    |    OSHA Ingestion Engine    |
  |  - load_data                |    |  - Ultralytics Construction |    |  - data.dol.gov Open Data   |
  |  - detect_hazards           |    |    PPE Model (ppe_best.pt)  |    |  - Category standard mapper |
  |  - score_risk               |    |  - Fallback YOLOv8n         |    |  - Bundled sample fallback  |
  |  - recommend (LLM/fallback) |    |  - OpenCV annotation engine |    +-----------------------------+
  |  - decide_and_act           |    +-----------------------------+
  |  - persist_run              |
  +-----------------------------+
                 |
                 v
  +-----------------------------+
  |    PostgreSQL 16 Database   |
  | (or SQLite dev fallback)    |
  +-----------------------------+
```

---

## Tech Stack
- **Frontend**: React 18, Vite, Tailwind CSS v3.4 (NOT v4), Recharts, React Router v6, Axios, Lucide-react.
- **Backend**: Python 3.10/3.11, FastAPI, Uvicorn, Pydantic v2, Pydantic-settings, SQLAlchemy 2.0, Psycopg2-binary.
- **Database**: PostgreSQL 16 via Docker Compose; SQLite (`sqlite:///./buildsure.db`) supported as zero-config local fallback.
- **Authentication**: JWT (`pyjwt`) with `passlib[bcrypt]` (`bcrypt==4.0.1`).
- **AI & Automation**: LangGraph for stateful agent execution; Anthropic / OpenAI / deterministic template fallback for mitigations; Ultralytics YOLOv8 for PPE computer vision detection + OpenCV (`opencv-python-headless`).
- **DevOps**: Docker, Docker Compose.

---

## Prerequisites
- [Docker](https://www.docker.com/) & Docker Compose (v2.x) OR
- Local: Python 3.10+ and Node.js v18+ with npm.

---

## Quickstart (Docker Compose)

Clone the repository and spin up all three containers (`db`, `backend`, `frontend`) in one command:

```bash
# 1. Copy environment variable templates
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env

# 2. Build and launch Docker services
docker compose up --build
```

Services will be accessible at:
- **Web Dashboard**: `http://localhost:5173`
- **Backend API & OpenAPI Docs**: `http://localhost:8000/docs`
- **Health Check Endpoint**: `http://localhost:8000/api/health`

The backend container automatically creates tables and runs the idempotent seed script on startup.

---

## Local Development Setup

### 1. Backend Setup
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # On Windows: .\.venv\Scripts\activate

pip install -r requirements.txt
cp .env.example .env

# Run database migration & seed script
python -m app.seed

# Start backend server
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend Setup
```bash
cd frontend
npm install
cp .env.example .env

# Start Vite dev server
npm run dev
```

Visit `http://localhost:5173` to launch the application.

---

## Demo Credentials
Use the pre-seeded safety officer account to sign in immediately:
- **Email**: `demo@buildsure.ai`
- **Password**: `Demo@12345`

*Tip: A "Fill Demo Credentials" button is provided directly on the Login page for convenience.*

---

## Risk Scoring Formulas

Implemented in `backend/app/services/scoring.py`:

### 1. Hazard Score
$$\text{Hazard Score} = \text{Severity} \times \text{Likelihood} \quad (\text{range: } 1 - 25)$$
- $\text{Severity} \in [1, 5]$
- $\text{Likelihood} \in [1, 5]$

### 2. Project Site Risk Score (0–100)
$$\text{Score} = \min\left(100, \text{round}\left( \frac{\sum_{\text{non-Resolved}} \text{Hazard Score}}{\text{open\_count} \times 25} \times 60 + \min(\text{open\_count}, 10) \times 4 \right)\right)$$
If $\text{open\_count} == 0$, the project score is strictly $0$.

### 3. Portfolio Score
$$\text{Portfolio Score} = \text{round}\left(\frac{\sum \text{Project Scores}}{\text{Number of Projects}}\right)$$

### 4. Risk Bands
| Score Range | Risk Band | Color Indicator |
| :--- | :--- | :--- |
| **0 – 24** | **Low** | Emerald Green |
| **25 – 49** | **Moderate** | Amber Yellow |
| **50 – 74** | **Elevated** | Orange |
| **75 – 100** | **Critical** | Crimson Red |

---

## Site Risk Agent Workflow (LangGraph)

The **Site Risk Agent** (`backend/app/agents/site_risk_agent.py`) executes a 6-node deterministic `StateGraph`:

```
[Entry] ──> 1. load_data
                 │ (Fetches latest observation, open hazards, incidents, images)
                 v
            2. detect_hazards
                 │ (Executes rules & checks image PPE detections)
                 v
            3. score_risk
                 │ (Computes formulaic score and risk band)
                 v
            4. recommend
                 │ (LLM or template mitigation + OSHA benchmark insight)
                 v
            5. decide_and_act
                 │ (Issues alerts if band is Elevated/Critical or sev >= 4)
                 v
            6. persist_run
                 │ (Persists AgentRun, new hazards, incidents & alerts to DB)
                 v
               [END]
```

### LLM Resiliency
- If `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` is present, the agent uses the respective LLM API.
- If no key is set or a call times out, the agent seamlessly falls back to vetted safety mitigations per category without failing.

---

## Computer Vision & PPE Detection

### Detection Rules & Model Fallbacks
1. **Primary Model**: Custom PPE model located at `backend/models/ppe_best.pt` (trained on Construction-PPE).
2. **Fallback Model**: Stock COCO model `yolov8n.pt` auto-loaded if `ppe_best.pt` is missing.
3. **Fail-Safe Mechanism**: If YOLO/OpenCV fails entirely or weights are missing, the vision service logs a warning and returns `{"detections": [], "note": "vision model unavailable"}` without crashing.

### Detection Classification Mapping
- **Missing Helmet** (confidence $\ge 0.5$): Creates Hazard `"Worker without helmet"` (PPE, sev 4, lik 4) and logs an Incident of type `"PPE Violation"`.
- **Missing Vest** (confidence $\ge 0.4$): Creates Hazard `"Worker without high-visibility vest"` (PPE, sev 3, lik 4).
- **Missing Gloves / Boots / Goggles**: Creates respective PPE hazard candidates (PPE, sev 3, lik 3).
- **Fallback Pedestrian-Vehicle Conflict**: Detects `person` bounding box overlapping or within 1 box-width of `car`, `truck`, or `bus` $\rightarrow$ `"Pedestrian-vehicle conflict"` (Equipment, sev 4, lik 3).
- **De-duplication**: At most one hazard per hazard type per image, and duplicate Open hazards with identical titles are prevented.

---

## OSHA Benchmark Dataset Guide

### Background
OSHA enforcement data provides historical enforcement violation frequencies across US construction. BuildSure AI uses this data strictly as an **industry benchmark context** card, comparing your site hazard distributions against national violation averages.

### How to Download Real OSHA CSVs
1. Visit the US Department of Labor Open Data Portal: [data.dol.gov](https://data.dol.gov).
2. Locate the **OSHA Enforcement Data** downloads:
   - OSHA Inspection Records (`osha_inspection.csv`)
   - OSHA Violation Records (`osha_violation.csv`)
3. Save the CSV files into:
   ```
   backend/data/osha/
   ```
4. Run the ingestion script:
   ```bash
   python backend/scripts/prepare_osha.py
   ```
   *Note: The script auto-detects column headers case-insensitively, filters NAICS `23*` or SIC `15-17` construction codes, counts citations per standard prefix, and processes in low-memory 10,000-row chunks.*
5. **Fallback**: If real CSVs are not present, the system automatically uses the bundled `backend/data/osha/sample_osha_construction.csv`.

---

## Google Colab PPE Model Training

To train the custom `ppe_best.pt` model without consuming local CPU resources:
1. Open Google Colab and select a **T4 GPU** runtime.
2. Follow the detailed instructions in [`ml/TRAIN_PPE_COLAB.md`](file:///d:/Ai_Risk_Management/ml/TRAIN_PPE_COLAB.md).
3. The training script (`ml/train_ppe.py`) fine-tunes on `construction-ppe.yaml` for 100 epochs at `imgsz 640`.
4. Download the resulting `best.pt` and place it at `backend/models/ppe_best.pt`.
5. Restart BuildSure AI; `GET /api/health` will immediately report `ppe_model: "loaded"`.

---

## API Reference

All protected endpoints require an `Authorization: Bearer <token>` header except `/api/auth/*` and `/api/health`.

### Authentication
- `POST /api/auth/register` — Register new user account.
- `POST /api/auth/login` — Sign in and receive JWT token.
- `GET /api/auth/me` — Get current authenticated user profile.

### Projects
- `GET /api/projects` — List all projects with computed risk scores.
- `POST /api/projects` — Create new project.
- `GET /api/projects/{id}` — Get single project details.
- `PATCH /api/projects/{id}` — Update project name, location or status.
- `DELETE /api/projects/{id}` — Delete project.

### Hazards
- `GET /api/hazards` — List hazards (supports `project_id`, `status`, `category` filters).
- `POST /api/hazards` — Add hazard candidate.
- `PATCH /api/hazards/{id}` — Update hazard status (`Open`, `In Progress`, `Resolved`), severity, or recommendation.
- `DELETE /api/hazards/{id}` — Delete hazard.

### Incidents
- `GET /api/incidents` — List safety incidents (filter: `project_id`).
- `POST /api/incidents` — Log new incident event.
- `PATCH /api/incidents/{id}` — Update incident investigation status.

### Observations
- `GET /api/observations` — List site observations.
- `POST /api/observations` — Log site observation (immediately triggers rule detection engine).

### Vision & Images
- `POST /api/projects/{id}/images` — Upload image (max 10MB JPG/PNG), run YOLO PPE detection, draw bounding boxes, and create hazards/incidents.
- `GET /api/projects/{id}/images` — List project images and detection logs.

### Dashboard & Analytics
- `GET /api/dashboard/summary` — Aggregate KPIs, portfolio risk score, 7-day trend, severity distribution, category breakdown, top hazards, and recent alerts.
- `GET /api/benchmarks/osha` — Get OSHA historical citation benchmark shares.
- `GET /api/alerts` — Get notifications and critical alerts.
- `PATCH /api/alerts/{id}/read` — Mark alert as read.

### Site Risk Agent
- `POST /api/agent/run/{project_id}` — Trigger LangGraph Site Risk Agent workflow on project.
- `GET /api/agent/runs` — Get historical agent execution audit log.

### Health Check
- `GET /api/health` — Returns status of active vision models, LLM provider, and OSHA benchmark data source.

---

## Running Tests & Quality Assurance

### Run Backend Unit Tests
Execute the pytest suite covering risk formulas, rule detection, and computer vision classification:

```bash
pytest backend/tests
```

### Verify Frontend Production Build
```bash
cd frontend
npm run build
```

---

## Dataset Sources, Licenses & Known Limitations

### Licenses
- **OSHA Enforcement Data**: US Department of Labor public government data, free of copyright under 17 U.S.C. § 105.
- **Ultralytics & Construction-PPE Dataset**: Ultralytics software and dataset configurations are licensed under the **GNU Affero General Public License v3.0 (AGPL-3.0)**.
- **BuildSure AI Platform**: MIT License.

### Known Limitations & Design Choices
1. **OSHA Data Context**: OSHA enforcement data is historical US regulatory data used for contextual benchmark comparisons, **not** real-time predictive hazard monitoring.
2. **Simplified Fallbacks**: If no LLM API key is provided, deterministic safety templates are used. If custom weights (`ppe_best.pt`) are absent, stock COCO `yolov8n.pt` is used.
3. **Compliance Rate**: Compliance rate is currently fixed at an illustrative constant 50% for Milestone 1. Full regulatory compliance tracking is scheduled for Milestone 2.
4. **Milestone Scoping**: Compliance and Insurance pages are intentionally designed as clean "Coming in a later milestone" previews.
