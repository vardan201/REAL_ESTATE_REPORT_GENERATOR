# agents/recommendation_agent.py
# Node 13: Generate recommended corrective actions using LLM

# agents/recommendation_agent.py
# Node 13: Generate recommended corrective actions using LLM

import json
from typing import Any
from config import config
from utils.logger import app_logger
from utils.llm_client import get_client          # ← changed

client = get_client()                             # ← changed


def generate_recommendations(unified_findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Add 'recommended_actions' (list of strings) to each unified finding.
    """
    app_logger.info("Running Recommendation Agent...")

    for finding in unified_findings:
        try:
            actions = _call_llm_for_recommendations(finding)
            finding["recommended_actions"] = actions
        except Exception as e:
            app_logger.error(f"Recommendation failed for {finding['area_id']}: {e}")
            finding["recommended_actions"] = _heuristic_recommendations(finding)

    app_logger.info("Recommendation generation complete")
    return unified_findings


def _call_llm_for_recommendations(finding: dict) -> list[str]:
    prompt = (
        f"You are a building repair expert.\n\n"
        f"Area: {finding['area_name']}\n"
        f"Issues: {', '.join(finding.get('issue_types', []))}\n"
        f"Root Cause: {finding.get('probable_root_cause', 'Unknown')}\n"
        f"Severity: {finding.get('severity_level', 'unknown')}\n\n"
        "Provide 2-4 specific, practical recommended actions to fix this issue.\n"
        "Use simple language that a property owner can understand.\n"
        "Return ONLY a JSON array of strings. Example: [\"Action 1\", \"Action 2\"]\n"
        "No markdown fences, no explanation."
    )

    completion = client.chat.completions.create(
        model=config.LLM_MODEL,
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}]
    )

    response = (completion.choices[0].message.content or "[]").strip()
    response = response.lstrip("```json").lstrip("```").rstrip("```").strip()

    try:
        actions = json.loads(response)
        if isinstance(actions, list):
            return [str(a) for a in actions]
    except json.JSONDecodeError:
        pass

    # Fallback: split by newlines
    lines = [line.strip(" -•*123456789.") for line in response.splitlines() if line.strip()]
    return lines if lines else _heuristic_recommendations(finding)


def _heuristic_recommendations(finding: dict) -> list[str]:
    issue_types = set(finding.get("issue_types", []))
    severity = finding.get("severity_level", "medium")

    actions = []
    if "dampness" in issue_types or "leakage" in issue_types:
        actions.append("Apply waterproof coating to the affected surface.")
        actions.append("Inspect plumbing lines in the vicinity for leaks.")
    if "crack" in issue_types:
        actions.append("Fill and seal cracks with appropriate sealant.")
        if severity == "high":
            actions.append("Commission a structural engineer for detailed assessment.")
    if "peeling" in issue_types:
        actions.append("Remove loose material, treat the surface, and repaint.")
    if "salt deposits" in issue_types:
        actions.append("Clean deposits and apply anti-efflorescence treatment.")
    if "corrosion" in issue_types:
        actions.append("Remove rust, treat with anti-corrosion primer, and repaint.")
    if "thermal hotspot" in issue_types:
        actions.append("Investigate possible concealed water pipe leak or electrical fault.")

    if not actions:
        actions.append("Conduct a detailed inspection by a qualified building professional.")

    return actions