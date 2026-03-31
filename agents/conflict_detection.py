# agents/conflict_detection.py
# Node 10: Detect contradictions between inspection and thermal data

from typing import Any
from utils.logger import app_logger


def detect_conflicts(unified_findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Check each unified finding for conflicts between inspection text and thermal data.
    Adds a 'conflicts' key to each finding.
    """
    app_logger.info("Running Conflict Detection Agent...")

    for finding in unified_findings:
        conflicts = []
        thermal_support = finding.get("thermal_support", "not_available")
        issue_types = finding.get("issue_types", [])

        # Conflict 1: Inspection says dampness but thermal shows normal
        if "dampness" in issue_types and thermal_support == "contradicts":
            conflicts.append(
                "Visual inspection indicates dampness, but thermal imaging shows no temperature anomaly. "
                "This may indicate the moisture is dry/inactive or a surface stain rather than active leakage."
            )

        # Conflict 2: Thermal hotspot but no visual issue mentioned
        has_thermal_hotspot = "thermal hotspot" in issue_types
        has_visual_issue = any(
            t in issue_types for t in ["dampness", "crack", "peeling", "stain", "corrosion"]
        )
        if has_thermal_hotspot and not has_visual_issue:
            conflicts.append(
                "Thermal imaging detected a hotspot, but no corresponding visual defect was observed. "
                "The hotspot may indicate a concealed issue (e.g., pipe leak behind wall)."
            )

        # Conflict 3: Inspection says structural issue but confidence is low
        if "structural" in issue_types and finding.get("confidence", 1.0) < 0.5:
            conflicts.append(
                "A potential structural issue is mentioned, but the supporting evidence has low confidence. "
                "A detailed structural assessment is recommended."
            )

        finding["conflicts"] = conflicts

    conflict_count = sum(len(f["conflicts"]) for f in unified_findings)
    app_logger.info(f"Conflict detection complete: {conflict_count} conflicts found")
    return unified_findings