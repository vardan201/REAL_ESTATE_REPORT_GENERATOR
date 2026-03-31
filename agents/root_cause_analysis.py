# agents/root_cause_analysis.py
# Node 12: Identify probable root causes using LLM
# agents/root_cause_analysis.py
# Node 12: Identify probable root causes using LLM

import json
from typing import Any
from config import config
from utils.logger import app_logger
from utils.llm_client import get_client          # ← changed

client = get_client()                             # ← changed

def analyze_root_causes(unified_findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Add 'probable_root_cause' to each unified finding.
    """
    app_logger.info("Running Root Cause Analysis Agent...")

    for finding in unified_findings:
        try:
            root_cause = _call_llm_for_root_cause(finding)
            finding["probable_root_cause"] = root_cause
        except Exception as e:
            app_logger.error(f"Root cause analysis failed for {finding['area_id']}: {e}")
            finding["probable_root_cause"] = _heuristic_root_cause(finding)

    app_logger.info("Root cause analysis complete")
    return unified_findings


def _call_llm_for_root_cause(finding: dict) -> str:
    prompt = (
        f"You are a building diagnostics expert.\n\n"
        f"Area: {finding['area_name']}\n"
        f"Issues Identified: {', '.join(finding.get('issue_types', []))}\n"
        f"Description: {finding.get('unified_description', '')}\n"
        f"Thermal Data: {finding.get('thermal_support', 'not_available')}\n"
        f"Severity: {finding.get('severity_level', 'unknown')}\n\n"
        "Based on this information, what is the most probable root cause of the issue?\n"
        "Be specific and concise. Write 1-2 sentences in simple language a property owner can understand.\n"
        "Do NOT invent facts not supported by the data above.\n"
        "If insufficient data, write: 'Root cause could not be determined from available data.'"
    )

    completion = client.chat.completions.create(
        model=config.LLM_MODEL,
        max_tokens=150,
        messages=[{"role": "user", "content": prompt}]
    )

    return (completion.choices[0].message.content or "Not Available").strip()


def _heuristic_root_cause(finding: dict) -> str:
    issue_types = set(finding.get("issue_types", []))
    heuristics = {
        "dampness": "Likely caused by water seepage through walls, roof, or plumbing leaks.",
        "crack": "May be due to structural settlement, thermal expansion, or load stress.",
        "peeling": "Typically caused by moisture trapped beneath the surface coating.",
        "salt deposits": "Result of water carrying dissolved salts through porous surfaces.",
        "corrosion": "Caused by prolonged exposure to moisture on metal surfaces.",
        "stain": "Likely caused by water contact or chemical deposits on the surface.",
        "thermal hotspot": "May indicate an active leak or heat loss behind the surface."
    }
    for issue_type in issue_types:
        if issue_type in heuristics:
            return heuristics[issue_type]
    return "Root cause could not be determined from available data."