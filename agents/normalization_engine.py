# agents/normalization_engine.py
# Node 7: Standardize terminology across all observations

from typing import Any
from utils.logger import app_logger

# Canonical term mapping
TERM_MAP = {
    "seepage": "dampness",
    "leakage": "dampness",
    "water ingress": "dampness",
    "water penetration": "dampness",
    "water stain": "stain",
    "discolouration": "stain",
    "discoloration": "stain",
    "spalling": "peeling",
    "flaking": "peeling",
    "efflorescence": "salt deposits",
    "crystalline deposit": "salt deposits",
    "fracture": "crack",
    "fissure": "crack",
    "split": "crack",
    "rust": "corrosion",
    "oxidation": "corrosion",
    "hotspot": "thermal hotspot",
    "hot spot": "thermal hotspot",
    "coldspot": "thermal coldspot",
    "cold spot": "thermal coldspot",
}


def normalize_observations(
    observations: list[dict[str, Any]],
    thermal_findings: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Normalize issue_type and description text for consistent vocabulary.
    """
    app_logger.info("Running Normalization Engine...")

    for obs in observations:
        obs["issue_type"] = _normalize_term(obs.get("issue_type", ""))
        obs["description"] = _normalize_text(obs.get("description", ""))

    for finding in thermal_findings:
        finding["finding_type"] = _normalize_term(finding.get("finding_type", ""))
        finding["description"] = _normalize_text(finding.get("description", ""))

    app_logger.info("Normalization complete")
    return observations, thermal_findings


def _normalize_term(term: str) -> str:
    return TERM_MAP.get(term.lower().strip(), term)


def _normalize_text(text: str) -> str:
    result = text
    for old_term, new_term in TERM_MAP.items():
        import re
        result = re.sub(re.escape(old_term), new_term, result, flags=re.IGNORECASE)
    return result