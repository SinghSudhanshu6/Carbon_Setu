"""Auto-generated carbon / compliance PDF report (brief: '8a. Carbon report - Auto-generated PDF').
Built with ReportLab so it needs no external binaries.
"""
from __future__ import annotations

import io

from django.core.files.base import ContentFile
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)

GREEN = colors.HexColor("#16855F")
COAL = colors.HexColor("#3A454C")
MUTE = colors.HexColor("#586E75")


def _styles():
    ss = getSampleStyleSheet()
    ss.add(ParagraphStyle("CSTitle", parent=ss["Title"], textColor=GREEN, spaceAfter=4))
    ss.add(ParagraphStyle("CSMute", parent=ss["Normal"], textColor=MUTE, fontSize=9))
    ss.add(ParagraphStyle("CSH2", parent=ss["Heading2"], textColor=COAL, spaceBefore=14))
    return ss


def build_carbon_report_pdf(report) -> bytes:
    """report: models.CarbonReport with .summary already populated (see views.report_generate)."""
    boiler, s = report.boiler, report.summary
    ss = _styles()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=2 * cm, bottomMargin=2 * cm)
    story = [
        Paragraph("Carbon Setu - Carbon &amp; Compliance Report", ss["CSTitle"]),
        Paragraph(f"{boiler.company.display_name()} - {boiler.name} ({boiler.tag})", ss["Heading3"]),
        Paragraph(f"Period: {report.period_start} to {report.period_end}", ss["CSMute"]),
        Paragraph("This report supports internal coal-reduction tracking and scheme applications. Figures for "
                  "boilers without uploaded measured data are engineering-assumption estimates, not measured "
                  "plant emissions; treat them as a screening report, not a statutory inventory.", ss["CSMute"]),
        Spacer(1, 10),
        Paragraph("Baseline vs. proposed fuel mix", ss["CSH2"]),
    ]

    base, scn, delta = s["base"], s["scenario"], s["delta"]
    rows = [["Metric", "Current (baseline)", "With biofuel switch", "Change"]]
    rows.append(["Fuel cost / month", f"Rs {base['cost']/1e5:,.1f} lakh", f"Rs {scn['cost']/1e5:,.1f} lakh",
                 f"{'-' if delta['cost']<=0 else '+'}Rs {abs(delta['cost'])/1e5:,.1f} lakh"])
    rows.append(["Fossil CO2 / month", f"{base['fossil_co2_t']:,.0f} t", f"{scn['fossil_co2_t']:,.0f} t",
                 f"-{delta['fossil_reduction_pct']:.0f}%"])
    rows.append(["Total stack CO2 / month", f"{base['stack_co2_t']:,.0f} t", f"{scn['stack_co2_t']:,.0f} t",
                 f"{'+' if delta['stack_co2_t']>0 else ''}{delta['stack_co2_t']:,.0f} t"])
    rows.append(["Boiler efficiency", f"{base['efficiency_pct']:.1f}%", f"{scn['efficiency_pct']:.1f}%",
                 f"{delta['efficiency_pt']:+.1f} pt"])
    t = Table(rows, colWidths=[4.2 * cm, 4 * cm, 4.2 * cm, 3 * cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), COAL), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D3DFE0")),
        ("FONTSIZE", (0, 0), (-1, -1), 9), ("ALIGN", (1, 0), (-1, -1), "CENTER"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F7F6")]),
    ]))
    story.append(t)
    story.append(Spacer(1, 6))
    story.append(Paragraph(f"Proposed fuel: {s['fuel_name']} at {s['pct']:.0f}% of energy input "
                           f"({'no retrofit needed' if not s['needs_retrofit'] else 'requires a burner/handling retrofit'}).",
                           ss["Normal"]))

    story.append(Paragraph("Schemes this scenario may unlock", ss["CSH2"]))
    srows = [["Scheme", "Issuing body", "Status"]]
    for e in s.get("schemes", []):
        srows.append([e["name"], e["issuing_body"], e["label"]])
    st = Table(srows, colWidths=[6.5 * cm, 5 * cm, 4 * cm])
    st.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), GREEN), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D3DFE0")), ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F7F6")]),
    ]))
    story.append(st)
    story.append(Paragraph("Scheme eligibility is an illustrative screening only. Confirm current rules and "
                           "apply on each scheme's official site before relying on this report.", ss["CSMute"]))

    story.append(Paragraph("Maintenance advice open at time of report", ss["CSH2"]))
    alerts = s.get("alerts", [])
    if alerts:
        arows = [["Item", "Severity", "Status"]] + [[a["title"], a["severity"], "Approved" if a["approved"] else "Pending"] for a in alerts]
        at = Table(arows, colWidths=[7 * cm, 3 * cm, 3 * cm])
        at.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), COAL), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D3DFE0")), ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ]))
        story.append(at)
    else:
        story.append(Paragraph("No open maintenance advice.", ss["Normal"]))

    story.append(Spacer(1, 14))
    story.append(Paragraph("Recommendation only. All figures are for internal screening; a boiler engineer must "
                           "approve any actual fuel or equipment change. Biomass CO2 is reported separately as "
                           "biogenic, following IPCC inventory convention.", ss["CSMute"]))
    doc.build(story)
    return buf.getvalue()


def render_carbon_report_pdf(report) -> None:
    pdf_bytes = build_carbon_report_pdf(report)
    report.pdf_file.save(f"{report.boiler.tag}_{report.period_start}_{report.period_end}.pdf",
                         ContentFile(pdf_bytes), save=True)
