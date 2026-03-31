# agents/ddr_structuring_agent.py
# Node 14: Assemble the final structured DDR from all processed data

import json
from datetime import datetime
from typing import Any
from config import config
from utils.logger import app_logger
from utils.llm_client import get_client

client = get_client()


def structure_ddr(
    unified_findings: list[dict[str, Any]],
    inspection_observations: list[dict[str, Any]],
    thermal_findings: list[dict[str, Any]],
    parsed_inspection: dict[str, Any],
    parsed_thermal: dict[str, Any]
) -> dict[str, Any]:
    app_logger.info("Running DDR Structuring Agent...")

    ddr = {
        "metadata": _build_metadata(parsed_inspection, parsed_thermal),

        # Section 1
        "section1_introduction": _generate_introduction(unified_findings, parsed_inspection),

        # Section 2
        "section2_general_info": _generate_general_info(parsed_inspection, parsed_thermal),

        # Section 3 – Visual Observations (broken into negative/positive per area)
        "section3_visual_observations": _build_visual_observations(
            unified_findings, inspection_observations, thermal_findings
        ),

        # Section 4 – Analysis & Suggestions
        "section4_analysis": _build_analysis_section(unified_findings, thermal_findings),

        # Section 5 – Limitations
        "section5_limitations": (
            "This report is based solely on visual and thermal inspection data collected "
            "at the time of the site visit. Concealed defects not accessible during "
            "inspection are outside the scope of this report. All recommendations should "
            "be carried out by qualified and licensed professionals. The findings are valid "
            "as of the inspection date and may change with time or environmental conditions."
        ),

        # Legacy flat fields (kept for backward compat with pdf_generator)
        "property_issue_summary": _generate_property_summary(unified_findings),
        "area_wise_observations": _build_area_observations(unified_findings),
        "probable_root_causes": _build_root_causes(unified_findings),
        "severity_assessment": _build_severity_section(unified_findings),
        "recommended_actions": _build_recommendations(unified_findings),
        "additional_notes": _generate_additional_notes(unified_findings, thermal_findings),
        "missing_or_unclear_information": _identify_missing_info(
            unified_findings, inspection_observations, thermal_findings
        ),
    }

    app_logger.info("DDR structuring complete")
    return ddr


# ── Section 1: Introduction ───────────────────────────────────────────────────

def _generate_introduction(unified_findings: list[dict], parsed_inspection: dict) -> dict:
    areas = list({f.get("area_name", "") for f in unified_findings})
    issue_types = list({t for f in unified_findings for t in f.get("issue_types", [])})

    prompt = (
        "You are writing Section 1 of a professional building diagnostic report. "
        "Write each sub-section clearly. Use plain, client-friendly English.\n\n"
        f"Areas inspected: {', '.join(areas) or 'Not Available'}\n"
        f"Issues found: {', '.join(issue_types) or 'Not Available'}\n\n"
        "Return a JSON object with these exact keys:\n"
        '  "background": string (1-2 sentences on why inspection was done),\n'
        '  "objective": string (purpose of the health assessment),\n'
        '  "scope_of_work": string (what was covered in the inspection),\n'
        '  "tools_used": string (list tools: moisture meter, thermal camera, visual inspection, etc.)\n'
        "Return ONLY valid JSON. No markdown."
    )
    try:
        completion = client.chat.completions.create(
            model=config.LLM_MODEL, max_tokens=600,
            messages=[{"role": "user", "content": prompt}]
        )
        text = (completion.choices[0].message.content or "{}").strip()
        text = text.lstrip("```json").lstrip("```").rstrip("```").strip()
        return json.loads(text)
    except Exception as e:
        app_logger.error(f"Introduction generation failed: {e}")
        return {
            "background": "The inspection was commissioned to assess the current condition of the property.",
            "objective": "To identify, document, and prioritize building defects for remediation.",
            "scope_of_work": f"Visual and thermal inspection of the following areas: {', '.join(areas) or 'Not Available'}.",
            "tools_used": "Moisture meter, thermal imaging camera, visual inspection tools, photographic documentation."
        }


# ── Section 2: General Information ───────────────────────────────────────────

def _generate_general_info(parsed_inspection: dict, parsed_thermal: dict) -> dict:
    return {
        "client_inspection_details": {
            "client_name": "Not Available",
            "inspection_date": "Not Available",
            "inspector_name": "Not Available",
            "report_date": datetime.now().strftime("%d %B %Y"),
            "inspection_source": parsed_inspection.get("source_path", "Not Available"),
            "thermal_source": parsed_thermal.get("source_path", "Not Available"),
            "total_inspection_pages": parsed_inspection.get("total_pages", 0),
            "total_thermal_pages": parsed_thermal.get("total_pages", 0),
        },
        "description_of_site": "Not Available"
    }


# ── Section 3: Visual Observations ───────────────────────────────────────────

def _build_visual_observations(
    unified_findings: list[dict],
    inspection_observations: list[dict],
    thermal_findings: list[dict]
) -> dict:
    """
    Builds structured negative/positive side inputs per area type,
    plus sources of leakage summary.
    """
    # Group findings by area type
    area_groups: dict[str, list] = {}
    for f in unified_findings:
        area = f.get("area_name", "Other")
        area_groups.setdefault(area, []).append(f)

    # Separate thermal (negative side) and visual (positive side)
    negative_side: dict[str, list] = {}   # thermal / dampness findings
    positive_side: dict[str, list] = {}   # visual inspection source findings

    for area, findings in area_groups.items():
        neg = [f for f in findings if f.get("thermal_support") in ("supports", "not_available")]
        pos = [f for f in findings if f.get("linked_images")]
        if neg:
            negative_side[area] = neg
        if pos:
            positive_side[area] = pos

    # Sources of leakage summary
    leakage_sources = [
        {
            "area": f.get("area_name"),
            "issue": ", ".join(f.get("issue_types", [])),
            "severity": f.get("severity_level", "unknown"),
            "description": f.get("unified_description", "Not Available")
        }
        for f in unified_findings
        if any(t in f.get("issue_types", []) for t in ["dampness", "leakage", "seepage", "crack"])
    ]

    return {
        "sources_of_leakage_summary": leakage_sources,
        "negative_side_inputs": negative_side,   # thermal references per area
        "positive_side_inputs": positive_side,   # visual refs per area
        "all_areas": area_groups,
    }


# ── Section 4: Analysis & Suggestions ────────────────────────────────────────

def _build_analysis_section(unified_findings: list[dict], thermal_findings: list[dict]) -> dict:
    """
    Builds Section 4 with treatment sub-sections, summary table,
    and separated thermal/visual references.
    """
    # 4.1 Actions per treatment type
    treatment_groups = _group_by_treatment(unified_findings)

    # 4.2 Further possibilities
    high_areas = [f["area_name"] for f in unified_findings if f.get("severity_level") == "high"]
    further_risks = (
        f"If the issues identified in {', '.join(high_areas)} are not addressed promptly, "
        "they may lead to: structural weakening, increased repair costs, mold growth, "
        "damage to adjacent areas, and potential safety hazards for occupants."
        if high_areas else
        "Delayed action on identified issues may result in escalation of damage and increased remediation costs."
    )

    # 4.3 Summary table
    summary_table = [
        {
            "area": f.get("area_name"),
            "issue": ", ".join(f.get("issue_types", [])) or "Not Available",
            "severity": f.get("severity_level", "unknown"),
            "root_cause": f.get("probable_root_cause", "Not Available"),
            "recommended_action": "; ".join(f.get("recommended_actions", ["Not Available"]))
        }
        for f in unified_findings
    ]

    # 4.4 Thermal references (negative side — from thermal findings)
    thermal_refs = [
        {
            "area": tf.get("area_name", "Unknown"),
            "finding_type": tf.get("finding_type", "Not Available"),
            "description": tf.get("description", "Not Available"),
            "temperature_value": tf.get("temperature_value", "Not Available"),
            "temperature_diff": tf.get("temperature_diff", "Not Available"),
            "images": tf.get("linked_images", [])
        }
        for tf in thermal_findings
    ]

    # 4.5 Visual references (positive side — from findings with images)
    visual_refs = [
        {
            "area": f.get("area_name"),
            "description": f.get("unified_description", "Not Available"),
            "images": f.get("linked_images", [])
        }
        for f in unified_findings
        if f.get("linked_images")
    ]

    return {
        "treatment_actions": treatment_groups,
        "further_risks_delayed_action": further_risks,
        "summary_table": summary_table,
        "thermal_references_negative_side": thermal_refs,
        "visual_references_positive_side": visual_refs,
    }


def _group_by_treatment(unified_findings: list[dict]) -> dict:
    """Group recommended actions by treatment category."""
    groups = {
        "grouting_treatment": [],
        "plumbing": [],
        "plaster_work": [],
        "rcc_members_treatment": [],
        "waterproofing": [],
        "other": []
    }
    keywords = {
        "grouting_treatment": ["grout", "tile", "joint"],
        "plumbing": ["pipe", "plumbing", "drain", "outlet"],
        "plaster_work": ["plaster", "render", "finish"],
        "rcc_members_treatment": ["rcc", "concrete", "structural", "steel", "corrosion"],
        "waterproofing": ["waterproof", "seepage", "dampness", "leakage", "coating"],
    }
    for f in unified_findings:
        area_name = f.get("area_name", "Unknown")
        actions = f.get("recommended_actions", [])
        issue_types = " ".join(f.get("issue_types", [])).lower()
        desc = f.get("unified_description", "").lower()
        combined = issue_types + " " + desc

        matched = False
        for group, kws in keywords.items():
            if any(kw in combined for kw in kws):
                groups[group].append({"area": area_name, "actions": actions})
                matched = True
                break
        if not matched:
            groups["other"].append({"area": area_name, "actions": actions})

    return groups


# ── Legacy flat helpers (used by pdf_generator existing sections) ─────────────

def _build_metadata(parsed_inspection: dict, parsed_thermal: dict) -> dict:
    return {
        "report_title": "Detailed Diagnostic Report (DDR)",
        "generated_on": datetime.now().strftime("%d %B %Y, %I:%M %p"),
        "inspection_source": parsed_inspection.get("source_path", "Not Available"),
        "thermal_source": parsed_thermal.get("source_path", "Not Available"),
        "total_inspection_pages": parsed_inspection.get("total_pages", 0),
        "total_thermal_pages": parsed_thermal.get("total_pages", 0)
    }


def _generate_property_summary(unified_findings: list[dict]) -> str:
    if not unified_findings:
        return "No significant issues were identified from the available documents."
    total = len(unified_findings)
    high = sum(1 for f in unified_findings if f.get("severity_level") == "high")
    medium = sum(1 for f in unified_findings if f.get("severity_level") == "medium")
    low = sum(1 for f in unified_findings if f.get("severity_level") == "low")
    unique_issues = list({t for f in unified_findings for t in f.get("issue_types", [])})
    prompt = (
        f"Write a 2-3 sentence plain-English executive summary for a property owner.\n"
        f"Total areas: {total}. Severity: {high} high, {medium} medium, {low} low.\n"
        f"Issues: {', '.join(unique_issues) or 'None'}. Be factual and avoid jargon."
    )
    try:
        completion = client.chat.completions.create(
            model=config.LLM_MODEL, max_tokens=200,
            messages=[{"role": "user", "content": prompt}]
        )
        return (completion.choices[0].message.content or "").strip()
    except Exception:
        return (
            f"The inspection identified issues in {total} area(s): {high} high, "
            f"{medium} medium, {low} low severity. "
            f"Key issues: {', '.join(unique_issues) or 'general observations'}."
        )


def _build_area_observations(unified_findings: list[dict]) -> list[dict]:
    return [
        {
            "area_id": f["area_id"],
            "area_name": f["area_name"],
            "description": f.get("unified_description", "Not Available"),
            "issue_types": f.get("issue_types", []),
            "severity": f.get("severity_level", "unknown"),
            "conflicts": f.get("conflicts", []),
            "images": f.get("linked_images", [])
        }
        for f in unified_findings
    ]


def _build_root_causes(unified_findings: list[dict]) -> list[dict]:
    return [
        {"area_name": f["area_name"], "root_cause": f.get("probable_root_cause", "Not Available")}
        for f in unified_findings
    ]


def _build_severity_section(unified_findings: list[dict]) -> list[dict]:
    return [
        {
            "area_name": f["area_name"],
            "severity_level": f.get("severity_level", "unknown"),
            "reasoning": f.get("severity_reasoning", "Not Available")
        }
        for f in unified_findings
    ]


def _build_recommendations(unified_findings: list[dict]) -> list[dict]:
    return [
        {
            "area_name": f["area_name"],
            "severity": f.get("severity_level", "unknown"),
            "actions": f.get("recommended_actions", ["Not Available"])
        }
        for f in unified_findings
    ]


def _generate_additional_notes(unified_findings: list[dict], thermal_findings: list[dict]) -> str:
    notes = []
    high = [f["area_name"] for f in unified_findings if f.get("severity_level") == "high"]
    if high:
        notes.append(f"High severity issues in: {', '.join(high)}. Immediate attention required.")
    conflicts = [f for f in unified_findings if f.get("conflicts")]
    if conflicts:
        notes.append(f"{len(conflicts)} area(s) show conflicting visual/thermal data. Further investigation advised.")
    if thermal_findings:
        notes.append("Thermal imaging was correlated with visual inspection findings.")
    return " ".join(notes) if notes else "No additional notes."


def _identify_missing_info(
    unified_findings: list[dict],
    inspection_observations: list[dict],
    thermal_findings: list[dict]
) -> list[str]:
    missing = []
    if not thermal_findings:
        missing.append("Thermal report data: Not Available.")
    no_img = [f["area_name"] for f in unified_findings if not f.get("linked_images")]
    if no_img:
        missing.append(f"Images not available for: {', '.join(no_img)}.")
    low_conf = [f["area_name"] for f in unified_findings if f.get("confidence", 1.0) < 0.4]
    if low_conf:
        missing.append(f"Low-confidence findings in: {', '.join(low_conf)}. Re-inspection recommended.")
    no_thermal = [f["area_name"] for f in unified_findings if f.get("thermal_support") == "not_available"]
    if no_thermal:
        missing.append(f"No thermal data for: {', '.join(no_thermal)}.")
    return missing if missing else ["No missing information identified."]