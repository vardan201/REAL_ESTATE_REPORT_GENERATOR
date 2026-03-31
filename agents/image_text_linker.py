# agents/image_text_linker.py
# Node 6: Link images to their correct observations using layout + LLM metadata

from typing import Any
from utils.logger import app_logger


def link_images_to_observations(
    observations: list[dict[str, Any]],
    thermal_findings: list[dict[str, Any]],
    image_understanding_results: list[dict[str, Any]],
    ambiguity_resolution: dict[str, list[str]]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Enrich observations and thermal findings with linked image data.

    Returns:
        (enriched_observations, enriched_thermal_findings)
    """
    app_logger.info("Running Image-Text Linker...")

    # Build lookup: image_id → understanding result
    img_lookup = {r["image_id"]: r for r in image_understanding_results}

    # Apply ambiguity resolution: add resolved images to observations
    for obs in observations:
        area_id = obs.get("area_id", "")
        extra_ids = ambiguity_resolution.get(area_id, [])
        existing = set(obs.get("associated_image_ids", []))
        for img_id in extra_ids:
            if img_id not in existing:
                obs["associated_image_ids"].append(img_id)

    # Enrich observations with image descriptions
    for obs in observations:
        enriched_images = []
        for img_id in obs.get("associated_image_ids", []):
            if img_id in img_lookup:
                enriched_images.append({
                    "image_id": img_id,
                    "file_path": img_lookup[img_id].get("file_path", ""),
                    "description": img_lookup[img_id].get("llm_description", "Not Available"),
                    "detected_issues": img_lookup[img_id].get("detected_issues", []),
                    "confidence": img_lookup[img_id].get("confidence", 0.0)
                })
            else:
                enriched_images.append({
                    "image_id": img_id,
                    "file_path": "",
                    "description": "Image Not Available",
                    "detected_issues": [],
                    "confidence": 0.0
                })
        obs["linked_images"] = enriched_images

    # Enrich thermal findings similarly
    for finding in thermal_findings:
        enriched_images = []
        for img_id in finding.get("associated_image_ids", []):
            if img_id in img_lookup:
                enriched_images.append({
                    "image_id": img_id,
                    "file_path": img_lookup[img_id].get("file_path", ""),
                    "description": img_lookup[img_id].get("llm_description", "Not Available"),
                    "detected_issues": img_lookup[img_id].get("detected_issues", []),
                    "confidence": img_lookup[img_id].get("confidence", 0.0)
                })
        finding["linked_images"] = enriched_images

    app_logger.info("Image-Text linking complete")
    return observations, thermal_findings