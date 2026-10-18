from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import engine, Base
from app.services.vision import init_vision_models
from app.routers import (
    auth, projects, hazards, incidents, observations,
    images, dashboard, alerts, benchmarks, agent, health, vision
)

# Initialize database schema tables
Base.metadata.create_all(bind=engine)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Load vision models into cache ONCE
    init_vision_models()
    yield

app = FastAPI(
    title="BuildSure AI API",
    description="Agentic Construction Risk Intelligence Platform - Milestone 1",
    version="1.0.0",
    lifespan=lifespan
)

# Enable CORS for frontend Vite development server and production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static file route for uploaded site images and annotated outputs
app.mount("/uploads", StaticFiles(directory=str(settings.upload_path)), name="uploads")

# Register routers
app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(hazards.router)
app.include_router(incidents.router)
app.include_router(observations.router)
app.include_router(images.router)
app.include_router(dashboard.router)
app.include_router(alerts.router)
app.include_router(benchmarks.router)
app.include_router(agent.router)
app.include_router(health.router)
app.include_router(vision.router)

@app.get("/")
def root():
    return {
        "platform": "BuildSure AI",
        "milestone": "Milestone 1: Site Risk Monitoring & Hazard Detection",
        "docs_url": "/docs",
        "health_url": "/api/health"
    }
