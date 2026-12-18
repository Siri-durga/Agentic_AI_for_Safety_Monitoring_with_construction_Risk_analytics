import uuid
from pathlib import Path
from datetime import datetime
from typing import Optional, List
from sqlalchemy.orm import Session

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage, HRFlowable,
    KeepTogether, PageBreak
)
from app.schemas import to_utc_iso

from app.config import settings
from app.models import (
    Project, SafetyEvent, VisionAnalysis, AgentRun, AgentFinding,
    ComplianceAssessment, InsuranceAssessment, Recommendation, CorrectiveAction,
    EventHistory, Hazard, GeneratedReport
)
from app.services.scoring import calculate_project_risk_score


def _resolve_disk_image(web_or_disk_path: Optional[str]) -> Optional[Path]:
    if not web_or_disk_path:
        return None
    clean = str(web_or_disk_path).replace("\\", "/")
    p = Path(clean)
    if p.is_file():
        return p
    filename = clean.split("/")[-1]
    candidate = settings.upload_path / filename
    if candidate.is_file():
        return candidate
    return None


def _scaled_rl_image(img_path: Optional[Path], max_w: float = 3.1 * inch, max_h: float = 2.3 * inch):
    if not img_path or not img_path.is_file():
        return None
    try:
        from PIL import Image as PILImage
        with PILImage.open(img_path) as im:
            w, h = im.size
        if w <= 0 or h <= 0:
            return None
        ratio = min(max_w / w, max_h / h)
        return RLImage(str(img_path), width=w * ratio, height=h * ratio)
    except Exception:
        return None


def _build_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="ReportTitle",
        parent=styles["Title"],
        fontSize=18,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=6,
        alignment=0,
    ))
    styles.add(ParagraphStyle(
        name="SectionHead",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#1d4ed8"),
        spaceBefore=12,
        spaceAfter=6,
    ))
    styles.add(ParagraphStyle(
        name="BodySmall",
        parent=styles["Normal"],
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#1e293b"),
    ))
    styles.add(ParagraphStyle(
        name="DisclaimerStyle",
        parent=styles["Normal"],
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#475569"),
    ))
    return styles


def _kv_table(rows: List[List[str]]):
    tbl = Table(rows, colWidths=[2.0 * inch, 4.7 * inch])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f1f5f9")),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#0f172a")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return tbl


def _fmt_ts(dt: Optional[datetime]) -> str:
    if not dt:
        return "Not Recorded"
    return to_utc_iso(dt) or "Not Recorded"


def generate_event_insurance_pdf(
    db: Session,
    event_id: str,
    generated_by_user_id: Optional[int] = None
) -> GeneratedReport:
    """
    Generates a strictly image-scoped and event-scoped PDF Insurance Risk Report.
    Never pulls hazards, compliance assessments, insurance rows, or agent findings from unrelated images.
    """
    from app.agents.base import AGENT_REGISTRY

    event = db.query(SafetyEvent).filter(SafetyEvent.id == event_id).first()
    if not event:
        raise ValueError(f"Safety event '{event_id}' not found.")

    project = db.query(Project).filter(Project.id == event.project_id).first()
    analysis = None
    if event.vision_analysis_id:
        analysis = db.query(VisionAnalysis).filter(VisionAnalysis.id == event.vision_analysis_id).first()

    # Strictly scope hazards to THIS image/event — NEVER fetch hazards from other uploaded images
    if analysis:
        hazards = db.query(Hazard).filter(
            Hazard.project_id == event.project_id,
            Hazard.vision_analysis_id == analysis.id
        ).order_by(Hazard.hazard_score.desc()).all()
    elif event.hazard_id:
        hazards = db.query(Hazard).filter(Hazard.id == event.hazard_id).all()
    else:
        hazards = []

    risk_summary = calculate_project_risk_score(hazards)

    # Query agent outputs linked strictly to THIS image analysis (or event if no image attached)
    if analysis:
        agent_runs = db.query(AgentRun).filter(
            AgentRun.project_id == event.project_id,
            AgentRun.vision_analysis_id == analysis.id,
            AgentRun.agent_name != "central_orchestrator"
        ).order_by(AgentRun.started_at.desc()).all()
        findings = db.query(AgentFinding).filter(
            AgentFinding.project_id == event.project_id,
            AgentFinding.vision_analysis_id == analysis.id
        ).order_by(AgentFinding.created_at.desc()).all()
        compliance_rows = db.query(ComplianceAssessment).filter(
            ComplianceAssessment.project_id == event.project_id,
            ComplianceAssessment.vision_analysis_id == analysis.id
        ).order_by(ComplianceAssessment.created_at.desc()).all()
        insurance_rows = db.query(InsuranceAssessment).filter(
            InsuranceAssessment.project_id == event.project_id,
            InsuranceAssessment.vision_analysis_id == analysis.id
        ).order_by(InsuranceAssessment.created_at.desc()).all()
        recommendations = db.query(Recommendation).filter(
            Recommendation.project_id == event.project_id,
            Recommendation.vision_analysis_id == analysis.id
        ).order_by(Recommendation.created_at.desc()).all()
    else:
        agent_runs = []
        findings = db.query(AgentFinding).filter(AgentFinding.safety_event_id == event.id).all()
        compliance_rows = db.query(ComplianceAssessment).filter(ComplianceAssessment.safety_event_id == event.id).all()
        insurance_rows = db.query(InsuranceAssessment).filter(InsuranceAssessment.safety_event_id == event.id).all()
        recommendations = db.query(Recommendation).filter(Recommendation.safety_event_id == event.id).all()

    # Map latest run per specialized agent so missing / running / failed statuses are transparently shown
    latest_run_by_agent = {}
    for r in agent_runs:
        if r.agent_name not in latest_run_by_agent:
            latest_run_by_agent[r.agent_name] = r

    history_rows = db.query(EventHistory).filter(
        EventHistory.safety_event_id == event.id
    ).order_by(EventHistory.created_at.asc()).all()

    report_generated_at = datetime.utcnow()
    report_uid = f"REP-{report_generated_at.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
    pdf_filename = f"{report_uid}_event_{event.id}.pdf"
    pdf_path = settings.reports_path / pdf_filename

    styles = _build_styles()
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch
    )
    story = []

    image_uid_str = (analysis.image_uid or f"IMG-{analysis.id:05d}") if analysis else "N/A"
    session_id_str = (
        (analysis.analysis_session_id if analysis else None)
        or event.analysis_session_id
        or (f"SESSION-{analysis.id:05d}" if analysis else "N/A")
    )
    uploaded_at_str = _fmt_ts(analysis.uploaded_at or analysis.created_at) if analysis else _fmt_ts(event.timestamp)
    analysis_started_str = _fmt_ts(analysis.analysis_started_at) if analysis else "Not Applicable"
    analysis_completed_str = _fmt_ts(analysis.analysis_completed_at) if analysis else "Not Applicable"

    # 1. Title & Report Metadata
    story.append(Paragraph("BuildSure AI — Construction Event &amp; Insurance Risk Report", styles["ReportTitle"]))
    story.append(Paragraph(
        f"Report ID: <b>{report_uid}</b> &nbsp;|&nbsp; Report Generated: {_fmt_ts(report_generated_at)}",
        styles["BodySmall"]
    ))
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#cbd5e1")))
    story.append(Spacer(1, 8))

    # 2. Complete Identification & Lifecycle Timestamps
    story.append(Paragraph("1. Project, Session &amp; Event Identification", styles["SectionHead"]))
    sev_val = 4 if event.risk_level == "High" else (3 if event.risk_level == "Medium" else 2)
    lik_val = min(5, 3 + max(0, (event.repeat_count or 1) - 1))
    matching_hazard = next((h for h in hazards if h.id == event.hazard_id), None) or (hazards[0] if hazards else None)
    if matching_hazard:
        sev_val = matching_hazard.severity
        lik_val = matching_hazard.likelihood

    story.append(_kv_table([
        ["Report ID", report_uid],
        ["Project Name & ID", f"{project.name if project else 'Unknown'} (Project #{event.project_id})"],
        ["Location", project.location if project else "N/A"],
        ["Image ID", f"{image_uid_str} (DB Record #{analysis.id if analysis else 'N/A'})"],
        ["Analysis Session ID", session_id_str],
        ["Event ID", event.id],
        ["Original Upload Timestamp", uploaded_at_str],
        ["Analysis Started At", analysis_started_str],
        ["Analysis Completed At", analysis_completed_str],
        ["Report Generated At", _fmt_ts(report_generated_at)],
        ["Violation Category", event.violation_category],
        ["Zone / Worker Ref", f"{event.zone} | {event.worker_id}"],
        ["Severity & Likelihood", f"Severity {sev_val}/5 | Likelihood {lik_val}/5 (Hazard Score {sev_val * lik_val}/25)"],
        ["Image Risk Score", f"{risk_summary['score']}/100 ({risk_summary['band']} Risk Band)"],
        ["Event Status", f"{event.event_status} (repeat_count={event.repeat_count or 1})"],
        ["Image SHA-256 Hash", (analysis.image_hash if (analysis and analysis.image_hash) else "N/A")],
    ]))
    story.append(Spacer(1, 10))

    # 3. Original & Annotated Images
    story.append(Paragraph("2. Visual Evidence (Original &amp; Annotated Detections)", styles["SectionHead"]))
    orig_disk = _resolve_disk_image(analysis.original_path if analysis else event.evidence_ref)
    ann_disk = _resolve_disk_image(analysis.annotated_path if analysis else None)
    orig_rl = _scaled_rl_image(orig_disk)
    ann_rl = _scaled_rl_image(ann_disk)

    if orig_rl or ann_rl:
        img_cells = [
            orig_rl or Paragraph("Original image unavailable on disk.", styles["BodySmall"]),
            ann_rl or Paragraph("Annotated image unavailable.", styles["BodySmall"]),
        ]
        caption_cells = [
            Paragraph("<b>Original Uploaded Image</b>", styles["BodySmall"]),
            Paragraph("<b>Annotated Detection Overlay</b>", styles["BodySmall"]),
        ]
        img_tbl = Table([img_cells, caption_cells], colWidths=[3.35 * inch, 3.35 * inch])
        img_tbl.setStyle(TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(KeepTogether([img_tbl]))
    else:
        story.append(Paragraph("No image files available for this event on disk.", styles["BodySmall"]))
    story.append(Spacer(1, 8))

    # 4. Complete 7-Agent Findings Breakdown (explicitly labels Not Available / Analysis Failed / Running)
    story.append(Paragraph("3. Multi-Agent Analysis Findings (Image-Scoped)", styles["SectionHead"]))
    for ag_key, ag_meta in AGENT_REGISTRY.items():
        r = latest_run_by_agent.get(ag_key)
        ag_findings = [f for f in findings if f.agent_name == ag_key]
        if not r:
            story.append(Paragraph(f"• <b>{ag_meta['display_name']}</b>: <i>Not Available (Agent not executed for this session)</i>", styles["BodySmall"]))
        elif r.status == "failed":
            story.append(Paragraph(f"• <b>{ag_meta['display_name']}</b>: <i>Analysis Failed — {r.error_message or 'Execution error'}</i>", styles["BodySmall"]))
        elif r.status in ("running", "queued"):
            story.append(Paragraph(f"• <b>{ag_meta['display_name']}</b>: <i>Analysis Running (In Progress)</i>", styles["BodySmall"]))
        else:
            story.append(Paragraph(f"• <b>{ag_meta['display_name']}</b> (completed): {r.summary or 'Completed'}", styles["BodySmall"]))
            for af in ag_findings[:4]:
                story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;- <b>{af.title}</b>: {af.summary}", styles["BodySmall"]))
    story.append(Spacer(1, 8))

    # 5. Scoped Hazard Descriptions
    story.append(Paragraph("4. Image-Specific Hazard Descriptions &amp; Risk Breakdown", styles["SectionHead"]))
    if hazards:
        for h in hazards[:8]:
            story.append(Paragraph(
                f"• <b>{h.title}</b> [{h.category}] — Severity {h.severity}/5 × Likelihood {h.likelihood}/5 = Score {h.hazard_score}/25 "
                f"({h.status}). {h.description or ''}",
                styles["BodySmall"]
            ))
    else:
        story.append(Paragraph(f"• Event Classification: {event.violation_category} ({event.risk_level} Risk). {event.decision_reason or ''}", styles["BodySmall"]))
    story.append(Spacer(1, 8))

    # 6. Compliance Agent Findings & Regulatory References
    story.append(Paragraph("5. Safety Compliance Findings &amp; Regulatory References", styles["SectionHead"]))
    comp_run = latest_run_by_agent.get("safety_compliance")
    if comp_run and comp_run.status == "failed":
        story.append(Paragraph(f"Compliance Agent Analysis Failed: {comp_run.error_message or 'Unknown error'}.", styles["BodySmall"]))
    elif compliance_rows:
        comp_tbl_rows = [["Requirement", "Status", "Standard Reference", "Observed Evidence"]]
        for c in compliance_rows[:10]:
            comp_tbl_rows.append([
                Paragraph(c.requirement, styles["BodySmall"]),
                Paragraph(f"<b>{c.status}</b>", styles["BodySmall"]),
                Paragraph(c.standard_code, styles["BodySmall"]),
                Paragraph(c.observed_evidence, styles["BodySmall"]),
            ])
        ct = Table(comp_tbl_rows, colWidths=[1.4 * inch, 1.0 * inch, 1.8 * inch, 2.5 * inch], repeatRows=1)
        ct.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(ct)
    else:
        story.append(Paragraph("Compliance Agent findings Not Available for this event/image session.", styles["BodySmall"]))
    story.append(Spacer(1, 8))

    # 7. Insurance Risk Exposure Indicators
    story.append(Paragraph("6. Insurance Risk Exposure Assessment", styles["SectionHead"]))
    ins_run = latest_run_by_agent.get("insurance_risk")
    if ins_run and ins_run.status == "failed":
        story.append(Paragraph(f"Insurance Risk Agent Analysis Failed: {ins_run.error_message or 'Unknown error'}.", styles["BodySmall"]))
    elif insurance_rows:
        for ia in insurance_rows[:6]:
            inds_txt = "; ".join(ia.risk_indicators) if ia.risk_indicators else "No active indicators"
            story.append(Paragraph(
                f"• <b>{ia.exposure_category} ({ia.exposure_level})</b> — {ia.reasoning}<br/>"
                f"&nbsp;&nbsp;Indicators: {inds_txt}<br/>"
                f"&nbsp;&nbsp;Policy Status: <i>{ia.policy_status}</i>",
                styles["BodySmall"]
            ))
            story.append(Spacer(1, 3))
    else:
        story.append(Paragraph("Insurance Risk Assessment Not Available for this event/image session.", styles["BodySmall"]))
    story.append(Spacer(1, 8))

    # 8. Recommended Corrective Actions
    story.append(Paragraph("7. Recommended Corrective Actions", styles["SectionHead"]))
    if recommendations:
        for rec in recommendations[:8]:
            story.append(Paragraph(
                f"• <b>[{rec.priority}] {rec.action_title}</b> (Owner: {rec.responsible_role} | Status: {rec.status}) — {rec.rationale}",
                styles["BodySmall"]
            ))
    elif event.alert and event.alert.recommended_action:
        story.append(Paragraph(f"• {event.alert.recommended_action}", styles["BodySmall"]))
    else:
        story.append(Paragraph("• Corrective action recommendations Not Available for this session.", styles["BodySmall"]))
    story.append(Spacer(1, 8))

    # 9. Event Status & Resolution History
    story.append(Paragraph("8. Event Status &amp; Lifecycle History", styles["SectionHead"]))
    if history_rows:
        for hr in history_rows:
            story.append(Paragraph(
                f"• [{_fmt_ts(hr.created_at)}] <b>{hr.action}</b> by {hr.actor_name}: {hr.notes or ''}",
                styles["BodySmall"]
            ))
    else:
        story.append(Paragraph(
            f"• Event Status: {event.event_status}" + (f" | Resolved: {event.resolution_notes}" if event.resolution_notes else ""),
            styles["BodySmall"]
        ))
    story.append(Spacer(1, 8))

    # 10. Multi-Agent Execution Status & Timestamps
    story.append(Paragraph("9. Multi-Agent Execution Status &amp; Timestamps", styles["SectionHead"]))
    run_tbl = [["Agent", "Status", "Started (UTC)", "Completed (UTC)", "Duration"]]
    for ag_key, ag_meta in AGENT_REGISTRY.items():
        r = latest_run_by_agent.get(ag_key)
        if r:
            run_tbl.append([
                Paragraph(ag_meta["display_name"], styles["BodySmall"]),
                Paragraph(r.status, styles["BodySmall"]),
                Paragraph(_fmt_ts(r.started_at), styles["BodySmall"]),
                Paragraph(_fmt_ts(r.finished_at) if r.finished_at else "In Progress / N/A", styles["BodySmall"]),
                Paragraph(f"{r.duration_ms} ms", styles["BodySmall"]),
            ])
        else:
            run_tbl.append([
                Paragraph(ag_meta["display_name"], styles["BodySmall"]),
                Paragraph("Not Available", styles["BodySmall"]),
                Paragraph("—", styles["BodySmall"]),
                Paragraph("—", styles["BodySmall"]),
                Paragraph("—", styles["BodySmall"]),
            ])
    rt = Table(run_tbl, colWidths=[1.6 * inch, 0.9 * inch, 1.7 * inch, 1.7 * inch, 0.8 * inch], repeatRows=1)
    rt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(rt)
    story.append(Spacer(1, 14))

    # 11. Mandatory Legal & Insurance Disclaimer
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#cbd5e1")))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "<b>DISCLAIMER:</b> This document is an AI-generated construction site risk assessment compiled from computer vision "
        "detections, site observations, and historical reference benchmarks. It does NOT constitute an insurance underwriting "
        "coverage decision, premium determination, or legal regulatory compliance certification. Policy coverage details are not "
        "evaluated unless explicitly configured. US OSHA references are shown for contextual benchmarking alongside advisory regional standards.",
        styles["DisclaimerStyle"]
    ))

    doc.build(story)

    report_record = GeneratedReport(
        report_uid=report_uid,
        report_type="event_insurance",
        project_id=event.project_id,
        safety_event_id=event.id,
        vision_analysis_id=analysis.id if analysis else None,
        analysis_session_id=session_id_str if session_id_str != "N/A" else None,
        generated_by_user_id=generated_by_user_id,
        file_path=str(pdf_path),
        report_generated_at=report_generated_at
    )
    db.add(report_record)
    db.commit()
    db.refresh(report_record)
    return report_record


def generate_project_risk_pdf(
    db: Session,
    project_id: int,
    generated_by_user_id: Optional[int] = None
) -> GeneratedReport:
    """Generates a complete project-level risk, compliance, and insurance PDF report using the latest available data."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    latest_analysis = db.query(VisionAnalysis).filter(
        VisionAnalysis.project_id == project_id
    ).order_by(VisionAnalysis.created_at.desc()).first()

    hazards = db.query(Hazard).filter(Hazard.project_id == project_id).order_by(Hazard.hazard_score.desc()).all()
    risk_summary = calculate_project_risk_score(hazards)

    events = db.query(SafetyEvent).filter(
        SafetyEvent.project_id == project_id,
        SafetyEvent.source != "sample_simulation"
    ).order_by(SafetyEvent.timestamp.desc()).limit(25).all()

    compliance_rows = db.query(ComplianceAssessment).filter(
        ComplianceAssessment.project_id == project_id
    ).order_by(ComplianceAssessment.created_at.desc()).limit(15).all()

    insurance_rows = db.query(InsuranceAssessment).filter(
        InsuranceAssessment.project_id == project_id
    ).order_by(InsuranceAssessment.created_at.desc()).limit(10).all()

    recommendations = db.query(Recommendation).filter(
        Recommendation.project_id == project_id
    ).order_by(Recommendation.created_at.desc()).limit(15).all()

    agent_runs = db.query(AgentRun).filter(
        AgentRun.project_id == project_id
    ).order_by(AgentRun.started_at.desc()).limit(15).all()

    report_uid = f"REP-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
    pdf_filename = f"{report_uid}_project_{project_id}.pdf"
    pdf_path = settings.reports_path / pdf_filename

    styles = _build_styles()
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch
    )
    story = []

    story.append(Paragraph(f"BuildSure AI — Complete Project Risk &amp; Insurance Report", styles["ReportTitle"]))
    story.append(Paragraph(
        f"Report ID: <b>{report_uid}</b> &nbsp;|&nbsp; Project: <b>{project.name} (#{project.id})</b> &nbsp;|&nbsp; Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}",
        styles["BodySmall"]
    ))
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#cbd5e1")))
    story.append(Spacer(1, 8))

    story.append(Paragraph("1. Portfolio &amp; Project Risk Summary", styles["SectionHead"]))
    story.append(_kv_table([
        ["Report ID", report_uid],
        ["Project", f"{project.name} (#{project.id}) — {project.location}"],
        ["Project Status", project.status],
        ["Site Risk Score", f"{risk_summary['score']}/100 ({risk_summary['band']} Band)"],
        ["Active Hazards", f"{risk_summary['open_hazards']} open | Top Category: {risk_summary['top_category'] or 'None'}"],
        ["Safety Events Logged", f"{len(events)} recent event(s) evaluated"],
        ["Latest Evidence", f"Analysis #{latest_analysis.id} ({latest_analysis.created_at.strftime('%Y-%m-%d %H:%M UTC')})" if latest_analysis else "None uploaded"],
    ]))
    story.append(Spacer(1, 8))

    # Latest visual evidence
    if latest_analysis:
        story.append(Paragraph("2. Latest Site Visual Evidence", styles["SectionHead"]))
        orig_rl = _scaled_rl_image(_resolve_disk_image(latest_analysis.original_path))
        ann_rl = _scaled_rl_image(_resolve_disk_image(latest_analysis.annotated_path))
        if orig_rl or ann_rl:
            img_tbl = Table(
                [[orig_rl or Paragraph("N/A", styles["BodySmall"]), ann_rl or Paragraph("N/A", styles["BodySmall"])],
                 [Paragraph("<b>Original Image</b>", styles["BodySmall"]), Paragraph("<b>Annotated Detections</b>", styles["BodySmall"])]],
                colWidths=[3.35 * inch, 3.35 * inch]
            )
            img_tbl.setStyle(TableStyle([
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]))
            story.append(img_tbl)
            story.append(Spacer(1, 8))

    story.append(Paragraph("3. Active Hazards Breakdown", styles["SectionHead"]))
    active_h = [h for h in hazards if h.status != "Resolved"]
    if active_h:
        for h in active_h[:10]:
            story.append(Paragraph(
                f"• <b>{h.title}</b> [{h.category}] — Sev {h.severity}/5 × Lik {h.likelihood}/5 = <b>{h.hazard_score}/25</b> ({h.status})",
                styles["BodySmall"]
            ))
    else:
        story.append(Paragraph("No active open hazards.", styles["BodySmall"]))
    story.append(Spacer(1, 8))

    story.append(Paragraph("4. Compliance Assessments", styles["SectionHead"]))
    if compliance_rows:
        for c in compliance_rows[:8]:
            story.append(Paragraph(
                f"• <b>[{c.status}] {c.requirement}</b> ({c.standard_code}): {c.observed_evidence}",
                styles["BodySmall"]
            ))
    else:
        story.append(Paragraph("No compliance assessments logged yet.", styles["BodySmall"]))
    story.append(Spacer(1, 8))

    story.append(Paragraph("5. Insurance Exposure Indicators", styles["SectionHead"]))
    if insurance_rows:
        for ia in insurance_rows[:6]:
            story.append(Paragraph(
                f"• <b>{ia.exposure_category} ({ia.exposure_level})</b>: {ia.reasoning} | <i>{ia.policy_status}</i>",
                styles["BodySmall"]
            ))
    else:
        story.append(Paragraph("Policy information unavailable. No insurance risk records yet.", styles["BodySmall"]))
    story.append(Spacer(1, 8))

    story.append(Paragraph("6. Prioritized Corrective Actions", styles["SectionHead"]))
    if recommendations:
        for r in recommendations[:10]:
            story.append(Paragraph(
                f"• <b>[{r.priority}] {r.action_title}</b> (Owner: {r.responsible_role}) — {r.rationale}",
                styles["BodySmall"]
            ))
    else:
        story.append(Paragraph("No corrective recommendations logged yet.", styles["BodySmall"]))
    story.append(Spacer(1, 8))

    story.append(Paragraph("7. Recent Agent Executions", styles["SectionHead"]))
    if agent_runs:
        for r in agent_runs[:8]:
            story.append(Paragraph(
                f"• [{r.started_at.strftime('%Y-%m-%d %H:%M UTC')}] <b>{r.agent_name}</b> ({r.status}, {r.duration_ms} ms): {r.summary or ''}",
                styles["BodySmall"]
            ))
    story.append(Spacer(1, 14))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#cbd5e1")))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "<b>DISCLAIMER:</b> This document is an AI-generated construction site risk assessment, NOT an insurance underwriting coverage decision or legal compliance certification.",
        styles["DisclaimerStyle"]
    ))

    doc.build(story)

    report_record = GeneratedReport(
        report_uid=report_uid,
        report_type="project_risk",
        project_id=project_id,
        safety_event_id=None,
        vision_analysis_id=latest_analysis.id if latest_analysis else None,
        analysis_session_id=latest_analysis.analysis_session_id if latest_analysis else None,
        generated_by_user_id=generated_by_user_id,
        file_path=str(pdf_path),
        report_generated_at=datetime.utcnow()
    )
    db.add(report_record)
    db.commit()
    db.refresh(report_record)
    return report_record
