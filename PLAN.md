# BuildSure AI — Milestone 1 Implementation Plan

## Overview
BuildSure AI is an Agentic Construction Risk Intelligence Platform designed to monitor site data, detect hazards proactively, calculate project and portfolio risk scores, recommend actionable mitigations via AI agents (LangGraph), and visualize comprehensive risk analytics on a modern web dashboard.

---

## Architecture Plan

### Backend (`/backend`)
- **Framework**: FastAPI with Pydantic v2 and SQLAlchemy 2.0.
- **Database**: PostgreSQL 16 via Docker Compose; SQLite fallback for local running without Docker.
- **Auth**: JWT with `pyjwt` and `passlib[bcrypt]` (pinned `bcrypt==4.0.1`).
- **Core Modules**:
  - `config.py`: Settings via `pydantic-settings` (JWT keys, DB URL, LLM keys, directories).
  - `database.py`: SQLAlchemy engine, session maker, `Base`.
  - `models.py`: User, Project, Hazard, Incident, SiteObservation, SiteImage, Alert, OshaBenchmark, AgentRun.
  - `schemas.py`: Request & response Pydantic models.
  - `security.py`: Password hashing & JWT generation/verification.
  - `deps.py`: `get_db` and `get_current_user`.
  - `services/scoring.py`: Hazard scoring (sev x lik), project risk score formula (0-100), portfolio score, risk bands.
  - `services/rules.py`: Deterministic hazard detection rules from SiteObservation.
  - `services/vision.py`: YOLOv8 PPE detection with failover to stock YOLOv8n and fail-safe handling. Annotated image generator.
  - `services/benchmarks.py`: OSHA industry benchmark aggregation and query service.
  - `agents/site_risk_agent.py`: LangGraph StateGraph with 6 nodes (`load_data`, `detect_hazards`, `score_risk`, `recommend`, `decide_and_act`, `persist_run`) with Anthropic/OpenAI or deterministic fallback.
  - `routers/`: auth, projects, hazards, incidents, observations, images, dashboard, agent, alerts, benchmarks, health.
  - `seed.py`: Idempotent seeder with demo user, 3 projects, 5+ hazards, 2 incidents, 7-day observations, and OSHA benchmark data.
  - `scripts/prepare_osha.py`: Ingestion and mapping of raw OSHA citation datasets.
  - `tests/`: Pytest tests for scoring, rules, and vision detection logic.

### Machine Learning (`/ml`)
- `train_ppe.py`: Fine-tuning script for Construction-PPE dataset.
- `TRAIN_PPE_COLAB.md`: Step-by-step Google Colab training guide.

### Frontend (`/frontend`)
- **Framework**: Vite + React 18 (JavaScript), Tailwind CSS v3.4, React Router v6, Axios, Recharts, Lucide-react.
- **Pages**:
  - Landing Page (`/`): 9 required sections, smooth scrolling, interactive mock dashboard preview.
  - Login & Register (`/login`, `/register`).
  - App Shell (`/app`):
    - Overview: KPI cards, Safety trend chart, Portfolio risk gauge, Priority hazards, Recent alerts, Category breakdown, Severity distribution, OSHA benchmark card.
    - Projects: Project list with risk scores, create project modal.
    - Site Risks: Hazard management table with inline status updates, filter controls, Add hazard modal, Image upload with annotated PPE bounding-box viewer, Site observation logging form, OSHA benchmark card.
    - Safety Incidents: Incident log, Add incident modal.
    - AI Agents: Site Risk Agent interactive control card, Run Agent button, step-by-step node execution visualization, and upcoming agent roadmap.
    - Alerts: Notification center with read status management.
    - Compliance & Insurance: Milestone roadmap teaser pages.

### DevOps & Deployment
- `docker-compose.yml`: Multi-container setup for `db` (Postgres 16), `backend`, and `frontend`.
- `Dockerfile` for backend and frontend.
- `.env.example` configurations.
- `README.md`: Complete documentation covering setup, OSHA scripts, Colab training, scoring formulas, licenses, and architecture.

---

## Execution Checklist & Phases
- [x] Workspace & environment inspection.
- [ ] Phase 1: Backend scaffolding, models, schemas, auth, scoring, rules, tests.
- [ ] Phase 2: OSHA data processing, vision service, LangGraph agent, ML training scripts.
- [ ] Phase 3: Frontend scaffolding, Tailwind config, Landing page, Dashboard and App pages.
- [ ] Phase 4: Integration testing, verification of API endpoints and UI workflows.
- [ ] Phase 5: Docker configuration and container startup verification.
- [ ] Phase 6: Comprehensive documentation (README.md) and QA checklist verification.
