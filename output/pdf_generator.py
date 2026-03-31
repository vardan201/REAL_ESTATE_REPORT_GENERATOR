# output/pdf_generator.py
# Node 15: Convert structured DDR dict → professional client-ready PDF

import os
from datetime import datetime
from typing import Any

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm, cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, PageBreak, Image as RLImage
)
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY, TA_RIGHT
from reportlab.platypus.flowables import KeepTogether

from config import config
from utils.logger import app_logger
from utils.image_utils import resize_image_for_report

# ── Colors ────────────────────────────────────────────────────
PRIMARY_BLUE  = colors.HexColor("#1A3C5E")
ACCENT_ORANGE = colors.HexColor("#E07B39")
LIGHT_GRAY    = colors.HexColor("#F5F5F5")
MEDIUM_GRAY   = colors.HexColor("#CCCCCC")
DARK_GRAY     = colors.HexColor("#555555")
WHITE         = colors.white
RED           = colors.HexColor("#C0392B")
ORANGE        = colors.HexColor("#E07B39")
YELLOW        = colors.HexColor("#B7950B")
GREEN         = colors.HexColor("#27AE60")
PURPLE        = colors.HexColor("#7D3C98")

SEVERITY_COLORS = {"high": RED, "medium": ORANGE, "low": GREEN, "unknown": DARK_GRAY}


# ── Entry Point ───────────────────────────────────────────────

def generate_pdf(ddr: dict[str, Any]) -> str:
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    output_path = os.path.join(config.OUTPUT_DIR, config.OUTPUT_PDF_NAME)
    app_logger.info(f"Generating PDF: {output_path}")

    doc = SimpleDocTemplate(
        output_path, pagesize=A4,
        leftMargin=2*cm, rightMargin=2*cm,
        topMargin=2*cm, bottomMargin=2*cm,
        title="Detailed Diagnostic Report"
    )

    S = _styles()
    story = []

    # Cover
    story.extend(_cover_page(ddr["metadata"], S))
    story.append(PageBreak())

    # Table of Contents
    story.extend(_table_of_contents(S))
    story.append(PageBreak())

    # Section 1 – Introduction
    story.extend(_section1_introduction(ddr.get("section1_introduction", {}), S))
    story.append(PageBreak())

    # Section 2 – General Information
    story.extend(_section2_general_info(ddr.get("section2_general_info", {}), S))
    story.append(PageBreak())

    # Section 3 – Visual Observations
    story.extend(_section3_visual_observations(
        ddr.get("section3_visual_observations", {}), S
    ))
    story.append(PageBreak())

    # Section 4 – Analysis & Suggestions
    story.extend(_section4_analysis(ddr.get("section4_analysis", {}), S))
    story.append(PageBreak())

    # Section 5 – Limitations
    story.extend(_section5_limitations(ddr.get("section5_limitations", ""), S))

    # Footer
    story.append(Spacer(1, 12))
    story.append(HRFlowable(width="100%", thickness=1, color=MEDIUM_GRAY))
    story.append(Paragraph(
        f"Report generated on {ddr['metadata'].get('generated_on', '')} | Confidential",
        S["footer"]
    ))

    doc.build(story)
    app_logger.info(f"PDF saved: {output_path}")
    return output_path


# ── Styles ────────────────────────────────────────────────────

def _styles() -> dict:
    return {
        "title":           ParagraphStyle("title",           fontSize=22, textColor=PRIMARY_BLUE,
                                          fontName="Helvetica-Bold", spaceAfter=6, alignment=TA_CENTER),
        "subtitle":        ParagraphStyle("subtitle",        fontSize=11, textColor=DARK_GRAY,
                                          fontName="Helvetica", spaceAfter=4, alignment=TA_CENTER),
        "section_heading": ParagraphStyle("section_heading", fontSize=13, textColor=WHITE,
                                          fontName="Helvetica-Bold", spaceAfter=8, spaceBefore=14,
                                          backColor=PRIMARY_BLUE, borderPad=6),
        "subsection":      ParagraphStyle("subsection",      fontSize=11, textColor=PRIMARY_BLUE,
                                          fontName="Helvetica-Bold", spaceAfter=4, spaceBefore=10),
        "sub2":            ParagraphStyle("sub2",            fontSize=10, textColor=DARK_GRAY,
                                          fontName="Helvetica-Bold", spaceAfter=3, spaceBefore=6),
        "area_heading":    ParagraphStyle("area_heading",    fontSize=11, textColor=PRIMARY_BLUE,
                                          fontName="Helvetica-Bold", spaceAfter=3, spaceBefore=8),
        "body":            ParagraphStyle("body",            fontSize=9,  textColor=DARK_GRAY,
                                          fontName="Helvetica", spaceAfter=5, leading=13,
                                          alignment=TA_JUSTIFY),
        "bullet":          ParagraphStyle("bullet",          fontSize=9,  textColor=DARK_GRAY,
                                          fontName="Helvetica", spaceAfter=2, leftIndent=15,
                                          bulletIndent=5),
        "label":           ParagraphStyle("label",           fontSize=9,  textColor=DARK_GRAY,
                                          fontName="Helvetica-Bold", spaceAfter=2),
        "footer":          ParagraphStyle("footer",          fontSize=8,  textColor=MEDIUM_GRAY,
                                          fontName="Helvetica", alignment=TA_CENTER),
        "conflict":        ParagraphStyle("conflict",        fontSize=9,  textColor=PURPLE,
                                          fontName="Helvetica-Oblique", spaceAfter=3, leftIndent=10),
        "caption":         ParagraphStyle("caption",         fontSize=8,  textColor=DARK_GRAY,
                                          fontName="Helvetica-Oblique", alignment=TA_CENTER, spaceAfter=3),
        "toc":             ParagraphStyle("toc",             fontSize=9,  textColor=DARK_GRAY,
                                          fontName="Helvetica", spaceAfter=2, leftIndent=0),
        "toc_sub":         ParagraphStyle("toc_sub",         fontSize=9,  textColor=DARK_GRAY,
                                          fontName="Helvetica", spaceAfter=1, leftIndent=15),
        "na":              ParagraphStyle("na",              fontSize=9,  textColor=MEDIUM_GRAY,
                                          fontName="Helvetica-Oblique", spaceAfter=4),
    }


# ── Cover Page ────────────────────────────────────────────────

def _cover_page(metadata: dict, S: dict) -> list:
    e = []
    e.append(Spacer(1, 3*cm))
    e.append(Paragraph("DETAILED DIAGNOSTIC REPORT", S["title"]))
    e.append(Paragraph("Property Building Health Assessment", S["subtitle"]))
    e.append(HRFlowable(width="100%", thickness=2, color=ACCENT_ORANGE, spaceAfter=8))
    meta_rows = [
        ["Report Date:",        metadata.get("generated_on", "Not Available")],
        ["Inspection Source:",  os.path.basename(metadata.get("inspection_source", "Not Available"))],
        ["Thermal Source:",     os.path.basename(metadata.get("thermal_source", "Not Available"))],
    ]
    t = Table(meta_rows, colWidths=[5*cm, 12*cm])
    t.setStyle(TableStyle([
        ("FONTNAME",  (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME",  (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE",  (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (0, 0), (-1, -1), DARK_GRAY),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    e.append(t)
    return e


# ── Table of Contents ─────────────────────────────────────────

def _table_of_contents(S: dict) -> list:
    e = [Paragraph("TABLE OF CONTENTS", S["section_heading"])]
    entries = [
        ("SECTION 1 – INTRODUCTION", None),
        ("1.1 Background", True),
        ("1.2 Objective of the Health Assessment", True),
        ("1.3 Scope of Work", True),
        ("1.4 Tools Used During Visual Inspection", True),
        ("SECTION 2 – GENERAL INFORMATION", None),
        ("2.1 Client & Inspection Details", True),
        ("2.2 Description of Site", True),
        ("SECTION 3 – VISUAL OBSERVATIONS AND READINGS", None),
        ("3.1 Sources of Leakage – Exact Position / Summary", True),
        ("3.2 Negative Side Inputs per Area (Thermal)", True),
        ("3.3 Positive Side Inputs per Area (Visual)", True),
        ("SECTION 4 – ANALYSIS & SUGGESTIONS", None),
        ("4.1 Actions Required & Suggested Therapies", True),
        ("4.2 Further Possibilities Due to Delayed Action", True),
        ("4.3 Summary Table", True),
        ("4.4 Thermal References for Negative Side Inputs", True),
        ("4.5 Visual References for Positive Side Inputs", True),
        ("SECTION 5 – LIMITATIONS AND PRECAUTION NOTES", None),
    ]
    for label, is_sub in entries:
        style = S["toc_sub"] if is_sub else S["toc"]
        e.append(Paragraph(label, style))
    return e


# ── Section 1: Introduction ───────────────────────────────────

def _section1_introduction(intro: dict, S: dict) -> list:
    e = [Paragraph("SECTION 1 – INTRODUCTION", S["section_heading"])]

    subsections = [
        ("1.1 Background", intro.get("background", "Not Available")),
        ("1.2 Objective of the Health Assessment", intro.get("objective", "Not Available")),
        ("1.3 Scope of Work", intro.get("scope_of_work", "Not Available")),
        ("1.4 Tools Used During Visual Inspection", intro.get("tools_used", "Not Available")),
    ]
    for title, content in subsections:
        e.append(Paragraph(title, S["subsection"]))
        e.append(Paragraph(content, S["body"]))

    return e


# ── Section 2: General Information ───────────────────────────

def _section2_general_info(general: dict, S: dict) -> list:
    e = [Paragraph("SECTION 2 – GENERAL INFORMATION", S["section_heading"])]

    # 2.1 Client & Inspection Details
    e.append(Paragraph("2.1 Client & Inspection Details", S["subsection"]))
    details = general.get("client_inspection_details", {})
    rows = [
        ["Client Name:",        details.get("client_name", "Not Available")],
        ["Inspection Date:",    details.get("inspection_date", "Not Available")],
        ["Inspector Name:",     details.get("inspector_name", "Not Available")],
        ["Report Date:",        details.get("report_date", "Not Available")],
        ["Inspection Pages:",   str(details.get("total_inspection_pages", "N/A"))],
        ["Thermal Pages:",      str(details.get("total_thermal_pages", "N/A"))],
    ]
    t = Table(rows, colWidths=[5*cm, 12*cm])
    t.setStyle(TableStyle([
        ("FONTNAME",      (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME",      (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE",      (0, 0), (-1, -1), 9),
        ("TEXTCOLOR",     (0, 0), (-1, -1), DARK_GRAY),
        ("ROWBACKGROUNDS",(0, 0), (-1, -1), [WHITE, LIGHT_GRAY]),
        ("BOX",           (0, 0), (-1, -1), 0.5, MEDIUM_GRAY),
        ("INNERGRID",     (0, 0), (-1, -1), 0.25, MEDIUM_GRAY),
        ("TOPPADDING",    (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING",   (0, 0), (-1, -1), 6),
    ]))
    e.append(t)
    e.append(Spacer(1, 8))

    # 2.2 Description of Site
    e.append(Paragraph("2.2 Description of Site", S["subsection"]))
    e.append(Paragraph(general.get("description_of_site", "Not Available"), S["body"]))

    return e


# ── Section 3: Visual Observations ───────────────────────────

def _section3_visual_observations(vis: dict, S: dict) -> list:
    e = [Paragraph("SECTION 3 – VISUAL OBSERVATIONS AND READINGS", S["section_heading"])]

    # 3.1 Sources of Leakage Summary
    e.append(Paragraph("3.1 Sources of Leakage – Exact Position / Summary", S["subsection"]))
    leakage = vis.get("sources_of_leakage_summary", [])
    if leakage:
        rows = [["Area", "Issue Type", "Severity", "Description"]]
        for item in leakage:
            sev = item.get("severity", "unknown")
            sev_color = SEVERITY_COLORS.get(sev, DARK_GRAY)
            rows.append([
                Paragraph(item.get("area", "N/A"), S["body"]),
                Paragraph(item.get("issue", "N/A"), S["body"]),
                Paragraph(f"<font color='#{_hex(sev_color)}'><b>{sev.upper()}</b></font>", S["label"]),
                Paragraph(item.get("description", "Not Available"), S["body"]),
            ])
        t = Table(rows, colWidths=[3.5*cm, 3*cm, 2*cm, 8.5*cm])
        t.setStyle(_table_style())
        e.append(t)
    else:
        e.append(Paragraph("No leakage sources identified.", S["na"]))

    e.append(Spacer(1, 10))

    # 3.2 Negative Side Inputs (Thermal – per area)
    neg = vis.get("negative_side_inputs", {})
    _add_side_inputs(e, "3.2", "Negative Side Inputs", neg, S, side="negative")

    # 3.3 Positive Side Inputs (Visual – per area)
    pos = vis.get("positive_side_inputs", {})
    _add_side_inputs(e, "3.3", "Positive Side Inputs", pos, S, side="positive")

    return e


def _add_side_inputs(e: list, num: str, label: str, area_dict: dict, S: dict, side: str):
    """Render negative or positive side inputs, one sub-section per area."""
    areas_found = list(area_dict.keys())
    # Standard area order for report consistency
    ordered_areas = ["Bathroom", "Balcony", "Terrace", "External Wall", "RCC Members"]
    ordered = [a for a in ordered_areas if a in areas_found] + \
              [a for a in areas_found if a not in ordered_areas]

    sub_num = 2 if side == "negative" else 3
    for i, area in enumerate(ordered, 1):
        findings = area_dict.get(area, [])
        section_label = f"{num}.{i} {label} for {area}"
        e.append(Paragraph(section_label, S["subsection"]))
        if not findings:
            e.append(Paragraph("Not Available", S["na"]))
            continue
        for f in findings:
            e.append(Paragraph(f.get("unified_description", "Not Available"), S["body"]))
            issues = f.get("issue_types", [])
            if issues:
                e.append(Paragraph(f"<b>Issues:</b> {', '.join(issues)}", S["label"]))
            for conflict in f.get("conflicts", []):
                e.append(Paragraph(f"⚠ Conflict: {conflict}", S["conflict"]))
            imgs = f.get("linked_images", [])
            if imgs:
                e.extend(_image_grid(imgs, S))
            else:
                e.append(Paragraph("Image Not Available", S["caption"]))
            e.append(Spacer(1, 6))

    # Special sub-sections for External Wall
    if "External Wall" in areas_found:
        for sub_title in [
            "Structural Condition of RCC Members",
            "Condition of Exterior Wall",
            "Condition of Adhesion of Old Paint",
            "Substrate Condition of Plaster",
        ]:
            e.append(Paragraph(sub_title, S["sub2"]))
            e.append(Paragraph("Refer to inspection findings above. Detailed input table: Not Available.", S["na"]))


# ── Section 4: Analysis & Suggestions ────────────────────────

def _section4_analysis(analysis: dict, S: dict) -> list:
    e = [Paragraph("SECTION 4 – ANALYSIS & SUGGESTIONS", S["section_heading"])]

    # 4.1 Actions Required & Suggested Therapies
    e.append(Paragraph("4.1 Actions Required & Suggested Therapies", S["subsection"]))
    treatments = analysis.get("treatment_actions", {})
    treatment_labels = {
        "grouting_treatment":    "4.1.1 Bathroom & Balcony Grouting Treatment",
        "plumbing":              "4.1.2 Plumbing",
        "plaster_work":          "4.1.3 Plaster Work",
        "rcc_members_treatment": "4.1.4 RCC Members Treatment",
        "waterproofing":         "4.1.5 Waterproofing",
        "other":                 "4.1.6 Other Works",
    }
    for key, label in treatment_labels.items():
        items = treatments.get(key, [])
        if not items:
            continue
        e.append(Paragraph(label, S["sub2"]))
        for item in items:
            e.append(Paragraph(f"<b>{item.get('area', '')}:</b>", S["label"]))
            for action in item.get("actions", ["Not Available"]):
                e.append(Paragraph(f"• {action}", S["bullet"]))
        e.append(Spacer(1, 4))

    # 4.2 Further Possibilities Due to Delayed Action
    e.append(Paragraph("4.2 Further Possibilities Due to Delayed Action", S["subsection"]))
    e.append(Paragraph(analysis.get("further_risks_delayed_action", "Not Available"), S["body"]))

    # 4.3 Summary Table
    e.append(Paragraph("4.3 Summary Table", S["subsection"]))
    summary = analysis.get("summary_table", [])
    if summary:
        rows = [["Area", "Issue", "Severity", "Root Cause", "Action"]]
        for item in summary:
            sev = item.get("severity", "unknown")
            sev_color = SEVERITY_COLORS.get(sev, DARK_GRAY)
            rows.append([
                Paragraph(item.get("area", "N/A"), S["body"]),
                Paragraph(item.get("issue", "N/A"), S["body"]),
                Paragraph(f"<font color='#{_hex(sev_color)}'><b>{sev.upper()}</b></font>", S["label"]),
                Paragraph(item.get("root_cause", "N/A"), S["body"]),
                Paragraph(item.get("recommended_action", "N/A"), S["body"]),
            ])
        t = Table(rows, colWidths=[3*cm, 2.5*cm, 2*cm, 4.5*cm, 5*cm])
        t.setStyle(_table_style())
        e.append(t)
    else:
        e.append(Paragraph("Not Available", S["na"]))

    e.append(Spacer(1, 10))

    # 4.4 Thermal References for Negative Side Inputs
    e.append(Paragraph("4.4 Thermal References for Negative Side Inputs", S["subsection"]))
    thermal_refs = analysis.get("thermal_references_negative_side", [])
    if thermal_refs:
        for i, ref in enumerate(thermal_refs, 1):
            e.append(Paragraph(f"4.4.{i} {ref.get('area', 'Area')}", S["sub2"]))
            e.append(Paragraph(f"<b>Finding:</b> {ref.get('finding_type', 'N/A')}", S["label"]))
            e.append(Paragraph(ref.get("description", "Not Available"), S["body"]))
            if ref.get("temperature_value") and ref["temperature_value"] != "Not Available":
                e.append(Paragraph(
                    f"<b>Temperature:</b> {ref['temperature_value']} | "
                    f"<b>Differential:</b> {ref.get('temperature_diff', 'N/A')}",
                    S["label"]
                ))
            imgs = ref.get("images", [])
            if imgs:
                e.extend(_image_grid(imgs, S))
            else:
                e.append(Paragraph("Image Not Available", S["caption"]))
            e.append(Spacer(1, 6))
    else:
        e.append(Paragraph("Not Available", S["na"]))

    # 4.5 Visual References for Positive Side Inputs
    e.append(Paragraph("4.5 Visual References for Positive Side Inputs", S["subsection"]))
    visual_refs = analysis.get("visual_references_positive_side", [])
    if visual_refs:
        for i, ref in enumerate(visual_refs, 1):
            e.append(Paragraph(f"4.5.{i} {ref.get('area', 'Area')}", S["sub2"]))
            e.append(Paragraph(ref.get("description", "Not Available"), S["body"]))
            imgs = ref.get("images", [])
            if imgs:
                e.extend(_image_grid(imgs, S))
            else:
                e.append(Paragraph("Image Not Available", S["caption"]))
            e.append(Spacer(1, 6))
    else:
        e.append(Paragraph("Not Available", S["na"]))

    return e


# ── Section 5: Limitations ────────────────────────────────────

def _section5_limitations(content: str, S: dict) -> list:
    e = [Paragraph("SECTION 5 – LIMITATIONS AND PRECAUTION NOTES", S["section_heading"])]
    e.append(Paragraph(content or "Not Available", S["body"]))
    return e


# ── Image Grid Helper ─────────────────────────────────────────

def _image_grid(images: list[dict], S: dict) -> list:
    elements = []
    valid = [img for img in images if img.get("file_path") and os.path.exists(img["file_path"])]
    if not valid:
        elements.append(Paragraph("Image Not Available", S["caption"]))
        return elements

    IMG_W, IMG_H = 7.5*cm, 5.5*cm
    rows = []
    for i in range(0, len(valid), 2):
        row_cells = []
        for img_data in valid[i:i+2]:
            try:
                resized = resize_image_for_report(img_data["file_path"], max_width=600)
                rl_img = RLImage(resized, width=IMG_W, height=IMG_H)
                caption = img_data.get("description", img_data.get("image_id", ""))
                cell = [rl_img, Paragraph(str(caption)[:100], S["caption"])]
            except Exception as ex:
                cell = [Paragraph(f"[Image error: {ex}]", S["caption"])]
            row_cells.append(cell)
        while len(row_cells) < 2:
            row_cells.append([Paragraph("", S["caption"])])
        rows.append(row_cells)

    if rows:
        t = Table(rows, colWidths=[8.5*cm, 8.5*cm])
        t.setStyle(TableStyle([
            ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
            ("VALIGN",        (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING",    (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        elements.append(t)
    return elements


# ── Table Style ───────────────────────────────────────────────

def _table_style() -> TableStyle:
    return TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0),  PRIMARY_BLUE),
        ("TEXTCOLOR",     (0, 0), (-1, 0),  WHITE),
        ("FONTNAME",      (0, 0), (-1, 0),  "Helvetica-Bold"),
        ("FONTSIZE",      (0, 0), (-1, -1), 9),
        ("ROWBACKGROUNDS",(0, 1), (-1, -1), [WHITE, LIGHT_GRAY]),
        ("BOX",           (0, 0), (-1, -1), 0.5, MEDIUM_GRAY),
        ("INNERGRID",     (0, 0), (-1, -1), 0.25, MEDIUM_GRAY),
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING",    (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING",   (0, 0), (-1, -1), 6),
    ])


# ── Color Helper ──────────────────────────────────────────────

def _hex(color: colors.Color) -> str:
    try:
        return f"{int(color.red*255):02X}{int(color.green*255):02X}{int(color.blue*255):02X}"
    except Exception:
        return "555555"