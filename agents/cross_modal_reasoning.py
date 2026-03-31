# agents/cross_modal_reasoning.py
# Node 9: Combine inspection + thermal + image data into unified findings
# agents/cross_modal_reasoning.py
# Node 9: Combine inspection + thermal + image data into unified findings

import json
from typing import Any
from config import config
from utils.logger import app_logger
from utils.llm_client import get_client          # ← changed

client = get_client()                             # ← changed


def cross_modal_reasoning(
    observations: list[dict[str, Any]],
    thermal_findings: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """
    Merge inspection observations and thermal findings by area.
    Use LLM to synthesize a unified finding per area.

    Returns:
        [
            {
                area_id, area_name, unified_description,
                issue_types, thermal_support, confidence,
                linked_images, source_obs_ids, source_thermal_ids
            },
            ...
        ]
    """
    app_logger.info("Running Cross-Modal Reasoning Agent...")

    # Group by area_id
    area_map: dict[str, dict] = {}

    for obs in observations:
        aid = obs["area_id"]
        if aid not in area_map:
            area_map[aid] = {
                "area_id": aid,
                "area_name": obs["area_name"],
                "observations": [],
                "thermal_findings": [],
                "linked_images": []
            }
        area_map[aid]["observations"].append(obs)
        area_map[aid]["linked_images"].extend(obs.get("linked_images", []))

    for tf in thermal_findings:
        aid = tf["area_id"]
        if aid not in area_map:
            area_map[aid] = {
                "area_id": aid,
                "area_name": tf["area_name"],
                "observations": [],
                "thermal_findings": [],
                "linked_images": []
            }
        area_map[aid]["thermal_findings"].append(tf)
        area_map[aid]["linked_images"].extend(tf.get("linked_images", []))

    unified_findings = []
    for aid, area_data in area_map.items():
        try:
            unified = _synthesize_area(area_data)
            unified_findings.append(unified)
        except Exception as e:
            app_logger.error(f"Cross-modal synthesis failed for area {aid}: {e}")
            unified_findings.append(_fallback_unified(area_data))

    app_logger.info(f"Cross-modal reasoning complete: {len(unified_findings)} unified findings")
    return unified_findings


def _synthesize_area(area_data: dict) -> dict:
    obs_texts = "\n".join([
        f"- [{o['issue_type']}] {o['description']}"
        for o in area_data["observations"]
    ])
    thermal_texts = "\n".join([
        f"- [{t['finding_type']}] {t['description']} (temp: {t.get('temperature_value', 'N/A')}, diff: {t.get('temperature_diff', 'N/A')})"
        for t in area_data["thermal_findings"]
    ])
    image_texts = "\n".join([
        f"- {img.get('description', 'N/A')}"
        for img in area_data["linked_images"]
        if img.get("description") and img["description"] != "Not Available"
    ])

    prompt = (
        f"You are a senior building diagnostics expert.\n"
        f"Area: {area_data['area_name']}\n\n"
        f"Visual Inspection Findings:\n{obs_texts or 'None'}\n\n"
        f"Thermal Analysis Findings:\n{thermal_texts or 'None'}\n\n"
        f"Image Analysis:\n{image_texts or 'None'}\n\n"
        "Synthesize all the above into a single coherent finding for this area. "
        "Be specific, factual, and use simple client-friendly language.\n"
        "Respond in this exact JSON format:\n"
        '{"unified_description": "...", "issue_types": ["...", "..."], "thermal_support": "supports|contradicts|not_available", "confidence": 0.0}\n'
        "Return ONLY the JSON. No markdown fences."
    )

    completion = client.chat.completions.create(
        model=config.LLM_MODEL,
        max_tokens=400,
        messages=[{"role": "user", "content": prompt}]
    )

    response = completion.choices[0].message.content or "{}"
    response = response.strip().lstrip("```json").lstrip("```").rstrip("```").strip()

    try:
        parsed = json.loads(response)
    except json.JSONDecodeError:
        parsed = {"unified_description": response, "issue_types": [], "thermal_support": "not_available", "confidence": 0.5}

    # Deduplicate linked images
    seen_ids = set()
    unique_images = []
    for img in area_data["linked_images"]:
        if img["image_id"] not in seen_ids:
            seen_ids.add(img["image_id"])
            unique_images.append(img)

    return {
        "area_id": area_data["area_id"],
        "area_name": area_data["area_name"],
        "unified_description": parsed.get("unified_description", "Not Available"),
        "issue_types": parsed.get("issue_types", []),
        "thermal_support": parsed.get("thermal_support", "not_available"),
        "confidence": parsed.get("confidence", 0.5),
        "linked_images": unique_images,
        "source_obs_ids": [o["obs_id"] for o in area_data["observations"]],
        "source_thermal_ids": [t["thermal_id"] for t in area_data["thermal_findings"]]
    }


def _fallback_unified(area_data: dict) -> dict:
    descriptions = [o["description"] for o in area_data["observations"]]
    return {
        "area_id": area_data["area_id"],
        "area_name": area_data["area_name"],
        "unified_description": " | ".join(descriptions) if descriptions else "Not Available",
        "issue_types": list({o["issue_type"] for o in area_data["observations"]}),
        "thermal_support": "not_available",
        "confidence": 0.3,
        "linked_images": area_data["linked_images"],
        "source_obs_ids": [o["obs_id"] for o in area_data["observations"]],
        "source_thermal_ids": [t["thermal_id"] for t in area_data["thermal_findings"]]
    }