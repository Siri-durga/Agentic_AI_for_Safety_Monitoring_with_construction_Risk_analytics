from datetime import datetime, timedelta
from app.database import SessionLocal, migrate_db
from app.models import (
    User, Project, ProjectMember, Hazard, Incident, SiteObservation, Alert, SafetyEvent
)
from app.security import get_password_hash
from app.services.scoring import calculate_hazard_score
from scripts.prepare_osha import prepare_and_load_osha_benchmarks

def seed_database():
    """Idempotent database seeding for BuildSure AI."""
    migrate_db()
    db = SessionLocal()

    try:
        print("[Seed] Starting idempotent database seed...")

        # 1. Demo User (Admin)
        demo_email = "demo@buildsure.ai"
        user = db.query(User).filter(User.email == demo_email).first()
        if not user:
            user = User(
                name="Demo Safety Officer",
                email=demo_email,
                password_hash=get_password_hash("Demo@12345"),
                role="Admin",
                is_active=True
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            print(f"[Seed] Created demo user: {demo_email}")
        else:
            if user.role in ("admin", "user"):
                user.role = "Admin"
                db.commit()
            print(f"[Seed] Demo user already exists: {demo_email}")

        # 2. Three Projects with configured zones & ownership
        project_defs = [
            {
                "name": "North Tower Development",
                "location": "Sector 4, Downtown Core",
                "status": "Active",
                "zones": ["Zone A - Excavation Pit", "Zone B - Scaffold Level 4", "Zone E - Rooftop Operations"]
            },
            {
                "name": "Metro Line Extension",
                "location": "West Corridor Station 12",
                "status": "Active",
                "zones": ["Zone C - Underground Transit Tunnel", "Zone A - Trench Shaft", "Zone D - Material Staging Yard"]
            },
            {
                "name": "Harbour Logistics Hub",
                "location": "Berth 7, South Port",
                "status": "Active",
                "zones": ["Zone D - Harbour Marshalling Yard", "Zone B - Gantry Crane Bay"]
            },
        ]
        projects_by_name = {}
        for p_def in project_defs:
            p = db.query(Project).filter(Project.name == p_def["name"]).first()
            if not p:
                p = Project(
                    name=p_def["name"],
                    location=p_def["location"],
                    status=p_def["status"],
                    owner_id=user.id,
                    zones=p_def["zones"]
                )
                db.add(p)
                db.commit()
                db.refresh(p)
                print(f"[Seed] Created project: {p.name}")
            else:
                if not p.owner_id:
                    p.owner_id = user.id
                if not p.zones:
                    p.zones = p_def["zones"]
                db.commit()

            # Ensure demo user is a project member
            existing_pm = db.query(ProjectMember).filter(
                ProjectMember.project_id == p.id,
                ProjectMember.user_id == user.id
            ).first()
            if not existing_pm:
                db.add(ProjectMember(project_id=p.id, user_id=user.id, role="Admin"))
                db.commit()
            projects_by_name[p.name] = p

        north_tower = projects_by_name["North Tower Development"]
        metro_line = projects_by_name["Metro Line Extension"]
        harbour_hub = projects_by_name["Harbour Logistics Hub"]

        # 3. Hazards across projects
        hazard_defs = [
            {
                "project_id": north_tower.id,
                "title": "Unprotected scaffold edge",
                "category": "Working at Height",
                "severity": 5,
                "likelihood": 3,
                "status": "Open",
                "description": "Scaffold working platform on Level 14 is missing mid-rails and toe-boards along the eastern elevation.",
                "source": "manual",
                "recommendation": "Install certified double guardrail systems with toe-boards before allowing worker access."
            },
            {
                "project_id": north_tower.id,
                "title": "Material stored in access path",
                "category": "Housekeeping",
                "severity": 2,
                "likelihood": 3,
                "status": "Open",
                "description": "Surplus formwork timbers and conduit off-cuts obstructing primary fire exit corridor.",
                "source": "manual",
                "recommendation": "Remove staging debris immediately and maintain minimum 1.2m clear egress pathway."
            },
            {
                "project_id": metro_line.id,
                "title": "Excavation barricade missing",
                "category": "Excavation",
                "severity": 4,
                "likelihood": 4,
                "status": "Open",
                "description": "3-meter deep trench adjacent to pedestrian public detour lacks rigid edge barrier protection.",
                "source": "manual",
                "recommendation": "Erect standard trench safety fencing and reflective hazard tape at 1.5m perimeter offset."
            },
            {
                "project_id": metro_line.id,
                "title": "Exposed temporary cable",
                "category": "Electrical",
                "severity": 4,
                "likelihood": 3,
                "status": "Open",
                "description": "Heavy-duty 415V supply line trailing across wet trench crossing without protective cable ramp.",
                "source": "manual",
                "recommendation": "Elevate electrical feeds on insulated hooks or route through heavy-duty vehicle ramps."
            },
            {
                "project_id": harbour_hub.id,
                "title": "Forklift–pedestrian conflict",
                "category": "Equipment",
                "severity": 4,
                "likelihood": 4,
                "status": "Open",
                "description": "Warehouse marshalling yard has shared blind spot corner without convex mirrors or pedestrian walkways.",
                "source": "manual",
                "recommendation": "Paint high-visibility zebra walkways and install overhead safety mirrors at warehouse intersections."
            },
            {
                "project_id": harbour_hub.id,
                "title": "Worker without helmet",
                "category": "PPE",
                "severity": 4,
                "likelihood": 4,
                "status": "In Progress",
                "description": "Vision system flagged subcontractor operative unfastened hard hat near gantry loading arm.",
                "source": "vision",
                "recommendation": "Enforce mandatory hard hat policy and verify chin-strap tension."
            }
        ]

        for h_def in hazard_defs:
            existing_h = db.query(Hazard).filter(
                Hazard.project_id == h_def["project_id"],
                Hazard.title == h_def["title"]
            ).first()
            if not existing_h:
                score = calculate_hazard_score(h_def["severity"], h_def["likelihood"])
                hazard = Hazard(
                    project_id=h_def["project_id"],
                    title=h_def["title"],
                    category=h_def["category"],
                    severity=h_def["severity"],
                    likelihood=h_def["likelihood"],
                    hazard_score=score,
                    status=h_def["status"],
                    description=h_def["description"],
                    source=h_def["source"],
                    recommendation=h_def["recommendation"]
                )
                db.add(hazard)
                print(f"[Seed] Created hazard: {hazard.title}")
        db.commit()

        # 4. Incidents
        incident_defs = [
            {
                "project_id": harbour_hub.id,
                "title": "Missing hard hat near loading zone",
                "incident_type": "PPE Violation",
                "severity": "High",
                "status": "Open"
            },
            {
                "project_id": north_tower.id,
                "title": "Near miss at temporary stair",
                "incident_type": "Near Miss",
                "severity": "Medium",
                "status": "Investigating"
            }
        ]

        for inc_def in incident_defs:
            existing_inc = db.query(Incident).filter(
                Incident.project_id == inc_def["project_id"],
                Incident.title == inc_def["title"]
            ).first()
            if not existing_inc:
                inc = Incident(
                    project_id=inc_def["project_id"],
                    title=inc_def["title"],
                    incident_type=inc_def["incident_type"],
                    severity=inc_def["severity"],
                    status=inc_def["status"]
                )
                db.add(inc)
                print(f"[Seed] Created incident: {inc.title}")
        db.commit()

        # 5. Seven Days of SiteObservations per project
        now = datetime.utcnow()
        for p in [north_tower, metro_line, harbour_hub]:
            existing_obs_count = db.query(SiteObservation).filter(
                SiteObservation.project_id == p.id
            ).count()
            if existing_obs_count < 7:
                for i in range(6, -1, -1):
                    obs_date = now - timedelta(days=i)
                    # Create variation
                    weather_choice = ["Clear", "Wind", "Clear", "Rain", "Clear", "Heat", "Clear"][i % 7]
                    wind_speed = [15.0, 42.0, 20.0, 18.0, 12.0, 10.0, 22.0][i % 7]
                    temp = [22.0, 24.0, 25.0, 19.0, 26.0, 39.0, 28.0][i % 7]
                    workers = [45, 52, 60, 40, 75, 85, 65][i % 7]
                    scaffold_status = ["ok", "ok", "overdue", "ok", "ok", "ok", "ok"][i % 7]
                    equip_count = 1 if i == 1 else 0

                    obs = SiteObservation(
                        project_id=p.id,
                        observed_at=obs_date,
                        weather=weather_choice,
                        wind_speed_kmh=wind_speed,
                        temperature_c=temp,
                        workers_on_site=workers,
                        equipment_inspection_overdue_count=equip_count,
                        scaffold_inspection_status=scaffold_status,
                        notes=f"Automated site telemetry reading for day -{i}."
                    )
                    db.add(obs)
                db.commit()
                print(f"[Seed] Created 7 daily observations for project: {p.name}")

        # 6. Initial Alerts
        alert_defs = [
            {
                "project_id": north_tower.id,
                "message": "High wind alert: Gusts exceeded 40 km/h during morning shift. Exterior works paused.",
                "level": "warning"
            },
            {
                "project_id": metro_line.id,
                "message": "CRITICAL HAZARD DETECTED: Excavation barricade missing along perimeter walkway.",
                "level": "critical"
            },
            {
                "project_id": harbour_hub.id,
                "message": "PPE compliance audit flagged multiple unverified hard hats in marshalling yard.",
                "level": "info"
            }
        ]
        for a_def in alert_defs:
            existing_alert = db.query(Alert).filter(Alert.message == a_def["message"]).first()
            if not existing_alert:
                alt = Alert(
                    project_id=a_def["project_id"],
                    message=a_def["message"],
                    level=a_def["level"],
                    is_read=False
                )
                db.add(alt)
                print(f"[Seed] Created alert: {alt.message[:40]}...")
        db.commit()

        # 7. OSHA Benchmark Loader
        print("[Seed] Loading OSHA benchmark datasets...")
        benchmark_status = prepare_and_load_osha_benchmarks(db)
        print(f"[Seed] OSHA benchmarks seeded successfully (source: {benchmark_status}).")

        # 8. Real AI Vision Results Synchronization for Safety Monitoring
        print("[Seed] Synchronizing safety events and alerts directly from stored AI Vision analysis records...")
        from app.services.safety_agent import sync_all_existing_vision_analyses
        sync_stats = sync_all_existing_vision_analyses(db)
        print(f"[Seed] AI Vision synchronization complete: {sync_stats}")

        # 9. Ensure initial Multi-Agent Orchestration exists for latest evidence (idempotent)
        from app.models import ComplianceAssessment, VisionAnalysis
        if db.query(ComplianceAssessment).count() == 0:
            latest_va = db.query(VisionAnalysis).order_by(VisionAnalysis.created_at.desc()).first()
            target_pid = (latest_va.project_id if latest_va and latest_va.project_id else north_tower.id)
            from app.agents.orchestrator import run_central_orchestration
            orch_res = run_central_orchestration(
                db=db,
                project_id=target_pid,
                vision_analysis_id=latest_va.id if latest_va else None
            )
            print(f"[Seed] Initial Multi-Agent Orchestration complete: {orch_res.get('overall_status')}")

        print("[Seed] Idempotent database seeding complete!")
    finally:
        db.close()

if __name__ == "__main__":
    seed_database()
