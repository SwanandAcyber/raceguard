"""PDF report generator using ReportLab for RaceGuard engineering deliverables."""

import io
from datetime import datetime, timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.ml.inference import model_registry
from app.models import (
    AnomalyRecord,
    Component,
    FailurePrediction,
    MaintenanceRecommendation,
    RulPrediction,
    SecurityIncident,
    TelemetryRecord,
    Vehicle,
)

ACCENT = colors.HexColor("#dc2626")
DARK = colors.HexColor("#111318")
HEADER_BG = colors.HexColor("#1f2430")
ROW_ALT = colors.HexColor("#f3f4f6")
MUTED = colors.HexColor("#4b5563")


def _build_table(data: list[list], col_widths=None) -> Table:
    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                ("FONTSIZE", (0, 1), (-1, -1), 8),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d1d5db")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return tbl


def generate_pdf_report(report_type: str = "executive") -> tuple[io.BytesIO, str]:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        title=f"RaceGuard {report_type.title()} Report",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("RGTitle", parent=styles["Heading1"], fontSize=18, textColor=DARK, spaceAfter=4)
    sub_style = ParagraphStyle("RGSub", parent=styles["Normal"], fontSize=9, textColor=MUTED, spaceAfter=10)
    h2_style = ParagraphStyle("RGH2", parent=styles["Heading2"], fontSize=12, textColor=ACCENT, spaceBefore=12, spaceAfter=6)
    body_style = ParagraphStyle("RGBody", parent=styles["Normal"], fontSize=9, textColor=DARK, leading=13, spaceAfter=6)

    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    vehicle = Vehicle.query.filter_by(code="RG-01").first()
    story = [
        Paragraph(f"RACEGUARD — {report_type.upper()} ENGINEERING REPORT", title_style),
        Paragraph(
            f"Generated: {now_str} | Vehicle: {vehicle.code if vehicle else 'RG-01'} | Data Source: SIMULATED SYNTHETIC TELEMETRY",
            sub_style,
        ),
        Paragraph(
            "<b>Disclaimer:</b> This report analyzes synthetically generated racing vehicle telemetry for demonstration. "
            "ML failure probabilities and RUL figures are NOT validated predictions of actual mechanical failure.",
            body_style,
        ),
    ]

    if report_type in ("executive", "all"):
        story.append(Paragraph("1. Component Health & Predictive Maintenance Summary", h2_style))
        comps = Component.query.order_by(Component.health_score.asc()).all()
        rows = [["Component", "Subsystem", "Health", "Status", "Fail Prob", "RUL (h)", "Priority"]]
        for c in comps:
            fp = FailurePrediction.query.filter_by(component_id=c.id).order_by(FailurePrediction.id.desc()).first()
            rp = RulPrediction.query.filter_by(component_id=c.id).order_by(RulPrediction.id.desc()).first()
            rows.append([
                c.name,
                c.subsystem,
                f"{c.health_score:.1f}%",
                c.status.upper(),
                f"{fp.failure_probability*100:.1f}%" if fp else "N/A",
                f"{rp.rul_hours:.1f}" if rp else "N/A",
                rp.inspection_priority if rp else "N/A",
            ])
        story.append(_build_table(rows, [3.8 * cm, 3.0 * cm, 1.8 * cm, 2.0 * cm, 2.0 * cm, 1.8 * cm, 2.6 * cm]))

        latest_tel = TelemetryRecord.query.order_by(TelemetryRecord.id.desc()).limit(5).all()
        story.append(Paragraph("2. Recent Verified Telemetry Snapshot", h2_style))
        trows = [["Seq", "Eng °C", "Cool °C", "Oil bar", "RPM", "Vib g", "Brake °C", "Hyd bar", "Batt V"]]
        for t in latest_tel:
            trows.append([
                str(t.sequence_number),
                f"{t.engine_temp:.1f}",
                f"{t.coolant_temp:.1f}",
                f"{t.oil_pressure:.2f}",
                f"{t.rpm:.0f}",
                f"{t.vibration:.2f}",
                f"{t.brake_temp:.0f}",
                f"{t.hydraulic_pressure:.1f}",
                f"{t.battery_voltage:.2f}",
            ])
        story.append(_build_table(trows))

        recs = MaintenanceRecommendation.query.order_by(MaintenanceRecommendation.id.desc()).limit(6).all()
        story.append(Paragraph("3. Maintenance Recommendations", h2_style))
        rrows = [["Priority", "Status", "Title"]]
        for r in recs:
            rrows.append([r.priority, r.status.upper(), r.title])
        if len(rrows) == 1:
            rrows.append(["LOW", "OK", "No open high-risk maintenance actions recorded."])
        story.append(_build_table(rrows, [2.5 * cm, 2.5 * cm, 12.0 * cm]))

    if report_type in ("security", "executive"):
        story.append(Paragraph("Security Incident Summary (Local Simulator & Ingestion Gate)", h2_style))
        incs = SecurityIncident.query.order_by(SecurityIncident.detected_at.desc()).limit(15).all()
        srows = [["ID", "Type", "Severity", "Source", "Status", "Detected (UTC)"]]
        for i in incs:
            srows.append([
                f"#{i.id}",
                i.incident_type,
                i.severity,
                i.source_identifier[:20],
                i.status.upper(),
                i.detected_at.strftime("%Y-%m-%d %H:%M"),
            ])
        if len(srows) == 1:
            srows.append(["-", "NONE", "-", "-", "-", "No incidents recorded"])
        story.append(_build_table(srows, [1.2 * cm, 4.4 * cm, 2.1 * cm, 3.8 * cm, 2.0 * cm, 3.5 * cm]))

        anoms = AnomalyRecord.query.order_by(AnomalyRecord.detected_at.desc()).limit(8).all()
        if report_type == "security":
            story.append(Paragraph("Physical vs. Cyber Anomaly Classification", h2_style))
            arows = [["ID", "Classification", "Type", "Score", "Severity", "Detected"]]
            for a in anoms:
                arows.append([
                    f"#{a.id}",
                    a.classification,
                    a.anomaly_type,
                    f"{a.anomaly_score:.3f}",
                    a.severity,
                    a.detected_at.strftime("%Y-%m-%d %H:%M"),
                ])
            if len(arows) == 1:
                arows.append(["-", "NONE", "-", "-", "-", "-"])
            story.append(_build_table(arows))

    if report_type in ("ml", "executive"):
        rep = model_registry.get_report()
        story.append(Paragraph("ML & RUL Evaluation Metrics (Held-Out Synthetic Test Split)", h2_style))
        if rep.get("loaded"):
            mrows = [["Classifier", "Precision", "Recall", "F1-Score", "ROC-AUC"]]
            for name, m in rep.get("predictive", {}).get("overall_comparison", {}).items():
                mrows.append([name, f"{m['precision']:.4f}", f"{m['recall']:.4f}", f"{m['f1_score']:.4f}", f"{m['roc_auc']:.4f}"])
            story.append(_build_table(mrows))
            story.append(Spacer(1, 8))
            urows = [["RUL Model", "MAE (hours)", "RMSE (hours)", "R² Score"]]
            for name, m in rep.get("rul", {}).get("overall_comparison", {}).items():
                urows.append([name, f"{m['mae_hours']:.3f}", f"{m['rmse_hours']:.3f}", f"{m['r2_score']:.4f}"])
            story.append(_build_table(urows))
        else:
            story.append(Paragraph("ML artifacts have not been trained yet. Run `python -m app.ml.train_all`.", body_style))

    doc.build(story)
    buffer.seek(0)
    filename = f"raceguard_{report_type}_report_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M')}.pdf"
    return buffer, filename
