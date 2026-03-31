# agents/deduplication_engine.py
# Node 8: Remove duplicate or near-duplicate observations

from typing import Any
from utils.logger import app_logger


def deduplicate_observations(
    observations: list[dict[str, Any]],
    thermal_findings: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Remove duplicate observations based on area + issue_type + description similarity.
    """
    app_logger.info("Running Deduplication Engine...")

    deduped_obs = _deduplicate(observations, key_fields=["area_id", "issue_type"])
    deduped_thermal = _deduplicate(thermal_findings, key_fields=["area_id", "finding_type"])

    removed_obs = len(observations) - len(deduped_obs)
    removed_thermal = len(thermal_findings) - len(deduped_thermal)
    app_logger.info(f"Deduplication: removed {removed_obs} obs, {removed_thermal} thermal entries")

    return deduped_obs, deduped_thermal


def _deduplicate(items: list[dict], key_fields: list[str]) -> list[dict]:
    seen = {}
    result = []
    for item in items:
        key = tuple(item.get(f, "") for f in key_fields)
        desc = item.get("description", "")

        if key not in seen:
            seen[key] = desc
            result.append(item)
        else:
            # Keep the longer/more descriptive entry
            if len(desc) > len(seen[key]):
                seen[key] = desc
                # Replace the existing one
                for i, existing in enumerate(result):
                    existing_key = tuple(existing.get(f, "") for f in key_fields)
                    if existing_key == key:
                        result[i] = item
                        break

    return result