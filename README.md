# BuildSure AI — Agentic Construction Risk Intelligence Platform

**BuildSure AI** is an intelligent command center designed to monitor construction site telemetry, detect hazards early, compute dynamic risk indices, formulate actionable agentic mitigations, and present portfolio risk analytics on a modern web dashboard.

Includes full implementation of:
- **Milestone 1**: Site Risk Monitoring & Hazard Detection.
- **Milestone 2**: Agentic AI for Safety Monitoring with Construction Risk Analytics.
- **Multi-Agent Platform & Reporting**: LangGraph Central Orchestrator coordinating 7 specialized evidence-driven agents, RBAC & project isolation, server-side event deduplication, live individual agent dashboards, Central Command Center, and downloadable Insurance Risk PDF reports.

---

## Table of Contents
1. [Product Overview & Architecture](#product-overview--architecture)
2. [Tech Stack](#tech-stack)
3. [Milestone 2: Safety Monitoring & Analytics System](#milestone-2-safety-monitoring--analytics-system)
4. [Prerequisites](#prerequisites)
5. [Quickstart (Docker Compose)](#quickstart-docker-compose)
6. [Local Development Setup](#local-development-setup)
7. [Demo Credentials](#demo-credentials)
8. [Risk Scoring & Decision Rules](#risk-scoring--decision-rules)
9. [Safety Agent & Duplicate-Safe Alerting](#safety-agent--duplicate-safe-alerting)
10. [Site Risk Agent Workflow (LangGraph)](#site-risk-agent-workflow-langgraph)
11. [Computer Vision & PPE Detection](#computer-vision--ppe-detection)
12. [OSHA Benchmark Dataset Guide](#osha-benchmark-dataset-guide)
13. [API Reference](#api-reference)
14. [Running Tests & Quality Assurance](#running-tests--quality-assurance)
15. [Dataset Sources, Licenses & Known Limitations](#dataset-sources-licenses--known-limitations)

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
- **Database**: PostgreSQL 16 via Docker Compose; SQLite (`sqlite:///./buildsure.db`) supported as zero-config local fallback with automated schema migrations.
- **Authentication**: JWT (`pyjwt`) with `passlib[bcrypt]` (`bcrypt==4.0.1`).
- **AI & Orchestration**: LangGraph Central Orchestrator coordinating 7 independent agents (`site_monitoring`, `risk_assessment`, `safety_compliance`, `insurance_risk`, `worker_safety`, `incident_intelligence`, `recommendation`) + Milestone 1 Site Risk Agent; Anthropic / OpenAI / deterministic template fallback; Ultralytics YOLOv8 + OpenCV (`opencv-python-headless`).
- **PDF Reporting**: ReportLab (`4.2.2`) generating auditable Event Insurance Risk PDFs and Project Risk PDFs embedding original + annotated site images and full multi-agent findings.
- **Safety Decision Engine & RBAC**: Rule-based multi-tier evaluation, SHA-256 image hashing + active fingerprint database uniqueness constraints, and role-based access control (`Admin`, `Safety Officer`, `Project Manager`, `Viewer`) with per-project ownership & membership isolation.
- **DevOps**: Docker, Docker Compose.

---

## Milestone 2: Safety Monitoring & Analytics System

BuildSure AI Milestone 2 introduces comprehensive construction safety monitoring, autonomous agentic violation evaluation, duplicate-preventing alerting, and dynamic worker safety analytics.

### 1. Safety Agent & Violation Categories
The Safety Agent identifies, classifies, and creates structured safety events across the following standardized categories:
- `Missing safety helmet`
- `Missing safety vest`
- `Missing required PPE` (gloves, eye protection, respiratory masks)
- `Unsafe worker behavior` (bypassing guardrails, leaning over perimeter)
- `Working without fall protection` (leading edge exposure without harness)
- `Unauthorized zone access` (unpermitted entry to restricted areas)
- `Improper tool handling` (untethered tools at height, defective cords)

Every detected violation produces a structured safety event with:
- Unique Event ID (`SEV-<timestamp>-<hash>`)
- Worker ID (`W-104`, `W-108`, etc.)
- Construction Project ID
- Construction Zone (e.g. `Zone B - Scaffold Level 4`, `Zone C - Trench Excavation`)
- Violation Category
- Evaluated Risk Level (`High`, `Medium`, or `Low`)
- Detection Timestamp & Evidence Reference
- Event Status (`detected`, `evaluated`, `alert_generated`, `no_alert`, `resolved`)
- Evaluation Rationale (`alert_required`, `decision_reason`)

### 2. Safety Decision Engine
Evaluates violations dynamically rather than classifying everything as High risk:
- **High Risk**: Triggers immediate alert dispatch to the responsible safety officer.
- **Medium Risk**:
  - Triggers alert if in high-hazard zones (Scaffolding, Trench, Rooftop, Heavy Crane Lanes) OR if the worker has $\ge 1$ previous violation in the past 24 hours.
  - If isolated in a standard zone with a clean recent record, records event without firing an alert.
- **Low Risk**:
  - Recorded for longitudinal trend analytics without an alert.
  - Escalates to an alert only if the worker accumulates $\ge 3$ repeated infractions within the 24-hour lookback window.

### 3. Duplicate Alert Prevention
Duplicate alerts must never clutter safety officer feeds for the same unresolved incident:
- **Stable Deduplication Key**: `p_{project_id}__w_{worker_id}__cat_{category}__z_{zone}`.
- **Unresolved Alert Update**: Repeated detections of the same unresolved incident (`Open` or `Acknowledged`) increment `repeat_count` (e.g., `2x Detections`) and update `updated_at` without firing duplicate notifications.
- **Resolution Lifecycle**: Resolving an alert (`Open` $\rightarrow$ `Acknowledged` $\rightarrow$ `Resolved`) archives the incident with resolution notes and unblocks future alerts for independent subsequent infractions.

### 4. Dynamic Worker Safety Analytics
100% computed dynamically from stored database records without hardcoded placeholders:
- **9 Core KPIs**: Total violations, unique workers, High/Medium/Low counts, Open/Acknowledged/Resolved alerts, repeat violators.
- **Zone Analysis**: Prominently highlights the highest violation zone (`Zone B - Scaffold Level 4`) and ranks all zones by severity.
- **Violation Distribution**: Recharts horizontal breakdown and ranking of all categories.
- **Repeat Offender Tracking**: Identifies workers with multi-infraction records for targeted coaching.
- **Four-State Classification Clarity**:
  1. Clean Worker Scan (No violation)
  2. Evaluated No-Alert (Violation detected, but alert not required; displays exact reason)
  3. Alert Generated (Open / Acknowledged)
  4. Alert Resolved (Documented resolution notes)
- **Multi-Dimensional Filters**: Filter by Zone, Risk Level, Violation Category, Worker ID, and Alert Status simultaneously.

---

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

### Safety Events (Milestone 2)
- `POST /api/safety-events` — Ingest a structured safety violation, evaluate via Safety Decision Engine, and trigger duplicate-safe alerting.
- `GET /api/safety-events` — List and filter safety events (`project_id`, `zone`, `risk_level`, `violation_category`, `worker_id`, `event_status`).
- `GET /api/safety-events/{id}` — Retrieve detailed record of a single safety event.
- `GET /api/safety-events/categories` — List supported safety violation categories.

### Worker Safety Analytics (Milestone 2)
- `GET /api/safety-analytics` — Dynamic safety metrics computed 100% from stored database events. Supports filters for `zone`, `risk_level`, `violation_category`, `worker_id`, `alert_status`, `start_date`, `end_date`.
- `GET /api/safety-analytics/no-alerts` — List events evaluated by the decision engine where no alert was required, including exact decision reasons.

### Alerts & Notifications (Milestones 1 & 2)
- `GET /api/alerts` — List alerts with multi-dimensional filtering (`status`, `risk_level`, `zone`, `worker_id`, `violation_category`, `project_id`).
- `GET /api/alerts/history` — Audit trail of all active and resolved alerts with timestamps and resolution notes.
- `GET /api/alerts/{id}` — Get single alert details.
- `PATCH /api/alerts/{id}/acknowledge` — Transition alert to `Acknowledged` with timestamp and officer name.
- `PATCH /api/alerts/{id}/resolve` — Resolve alert with required resolution notes (`Open` / `Acknowledged` $\rightarrow$ `Resolved`).
- `PATCH /api/alerts/{id}/read` — Mark alert notification as read.

### Multi-Agent Orchestrator & Individual Agents
- `GET /api/agents/overview` — Live execution summary cards for all 7 specialized agents + central orchestrator history.
- `GET /api/agents/{agent_name}/dashboard` — Full live dashboard data (status, findings, image evidence, domain records, execution history) for any of the 7 agents.
- `POST /api/agents/{agent_name}/run/{project_id}` — Execute an individual agent against a project / image.
- `POST /api/agents/{agent_name}/retry/{project_id}` — Retry a failed agent safely without duplicating previously created events.
- `POST /api/agents/orchestrate/{project_id}` — Trigger the LangGraph Central Orchestrator (`simulate_failure_agent` supported for fault-isolation testing).
- `GET /api/compliance`, `GET /api/insurance`, `GET /api/recommendations`, `GET/PATCH /api/corrective-actions` — Structured domain endpoints.

### Event Traceability & PDF Reports
- `GET /api/safety-events/{event_id}/details` — Complete evidence chain (`Original image -> Annotated image -> Findings -> Risk -> Compliance -> Insurance -> History`).
- `GET /api/safety-events/{event_id}/history` — Auditable lifecycle trail.
- `PATCH /api/safety-events/{event_id}/resolve` — Resolve event and unblock future independent occurrences.
- `GET /api/reports/event/{event_id}/download` — Generate & download Insurance Risk PDF report (with original & annotated images).
- `GET /api/reports/project/{project_id}/download` — Generate & download Complete Project Risk PDF report.

### Auth & RBAC Management
- `GET /api/auth/users`, `PATCH /api/auth/users/{user_id}/role` — Admin-only RBAC user management (`Admin`, `Safety Officer`, `Project Manager`, `Viewer`).
- `GET/POST /api/projects/{project_id}/members` — Per-project membership & ownership access control.

### Site Risk Agent (Milestone 1)
- `POST /api/agent/run/{project_id}` — Trigger LangGraph Site Risk Agent workflow on project.
- `GET /api/agent/runs` — Get historical agent execution audit log.

### Dashboard & Command Center
- `GET /api/dashboard/command-center` — Unified Central Command Center payload (real assessable compliance score, image narrative *"What is happening at this site?"*, 7 live agent cards, filterable unified event feed).
- `GET /api/dashboard/summary` — Aggregate portfolio risk KPIs, 7-day trend, severity distribution, category breakdown, top hazards, and recent alerts.
- `GET /api/benchmarks/osha` — Get OSHA historical citation benchmark shares.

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
1. **OSHA Data Context**: OSHA enforcement data is historical US regulatory data used for contextual benchmark comparisons, **not** real-time predictive hazard monitoring. Regional India BOCW / IS standards shown in Safety Compliance assessments are advisory checklists rather than binding legal audits.
2. **Simplified Fallbacks**: If no LLM API key is provided, deterministic safety templates are used. If custom weights (`ppe_best.pt`) are absent, stock COCO `yolov8n.pt` is used.
3. **Assessable Compliance**: Compliance rate is calculated strictly over visually assessable checklist items; unobservable requirements (e.g., hidden electrical grounding, buried shoring engineering specs) are marked `"Unable to Verify"` and excluded from the denominator rather than fabricated.
4. **Insurance Policy Data**: Because carrier policy integrations are not configured by default, `policy_status` is explicitly reported as `"Unavailable - Policy Data Not Configured"` and no premiums, coverage limits, or claim payouts are fabricated.
5. **Worker Anonymization**: Worker identifiers (`W-101`, `Worker #1`) represent anonymous spatial/safety tracking IDs; the system does not perform facial recognition or guess personal identities.
