# agents/severity_assessment.py
# Node 11: Assign severity level to each unified finding

from typing import Any
from utils.logger import app_logger


SEVERITY_RULES = {
    "high": {
        "issue_types": ["structural", "corrosion"],
        "keywords": ["severe", "major", "extensive", "structural", "collapse", "critical", "dangerous"],
        "thermal_diff_threshold": 10.0
    },
    "medium": {
        "issue_types": ["dampness", "thermal hotspot"],
        "keywords": ["moderate", "significant", "spreading", "recurring", "active"],
        "thermal_diff_threshold": 5.0
    },
    "low": {
        "issue_types": ["stain", "peeling", "salt deposits", "crack", "general_observation"],
        "keywords": ["minor", "small", "surface", "hairline", "slight"],
        "thermal_diff_threshold": 0.0
    }
}


def assess_severity(unified_findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Assign severity_level and severity_reasoning to each finding.
    """
    app_logger.info("Running Severity Assessment Agent...")

    for finding in unified_findings:
        level, reasoning = _compute_severity(finding)
        finding["severity_level"] = level
        finding["severity_reasoning"] = reasoning

    severity_counts = {
        "high": sum(1 for f in unified_findings if f["severity_level"] == "high"),
        "medium": sum(1 for f in unified_findings if f["severity_level"] == "medium"),
        "low": sum(1 for f in unified_findings if f["severity_level"] == "low"),
    }
    app_logger.info(f"Severity assessment complete: {severity_counts}")
    return unified_findings


def _compute_severity(finding: dict) -> tuple[str, str]:
    issue_types = set(finding.get("issue_types", []))
    description = finding.get("unified_description", "").lower()
    conflicts = finding.get("conflicts", [])
    confidence = finding.get("confidence", 0.5)

    reasons = []

    # Rule 1: Issue type → severity
    if issue_types & set(SEVERITY_RULES["high"]["issue_types"]):
        reasons.append(f"Issue type(s) {issue_types & set(SEVERITY_RULES['high']['issue_types'])} are inherently high severity.")
        return "high", " ".join(reasons)

    # Rule 2: Keyword match in description
    for level in ["high", "medium", "low"]:
        for kw in SEVERITY_RULES[level]["keywords"]:
            if kw in description:
                reasons.append(f"Description contains keyword '{kw}' indicating {level} severity.")
                return level, " ".join(reasons)

    # Rule 3: Thermal support increases severity
    if finding.get("thermal_support") == "supports":
        if issue_types & set(SEVERITY_RULES["medium"]["issue_types"]):
            reasons.append("Thermal data supports the visual finding, elevating severity.")
            return "medium", " ".join(reasons)

    # Rule 4: Conflicts lower confidence → reduce severity
    if conflicts and confidence < 0.5:
        reasons.append("Conflicting data detected with low confidence. Treating as medium pending investigation.")
        return "medium", " ".join(reasons)

    # Rule 5: Default based on issue type
    if issue_types & set(SEVERITY_RULES["medium"]["issue_types"]):
        reasons.append("Issue type suggests medium severity.")
        return "medium", " ".join(reasons)

    if issue_types & set(SEVERITY_RULES["low"]["issue_types"]):
        reasons.append("Issue type suggests low severity.")
        return "low", " ".join(reasons)

    reasons.append("No strong severity indicators found. Defaulting to medium for safety.")
    return "medium", " ".join(reasons)