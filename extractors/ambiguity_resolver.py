# extractors/ambiguity_resolver.py
# Node 5E: Use LLM to resolve unclear image-to-area mappings
# Triggered only when router flags use_llm_for_ambiguity = True

# extractors/ambiguity_resolver.py
# Node 5E: Use LLM to resolve unclear image-to-area mappings

from typing import Any
from config import config
from utils.logger import app_logger
from utils.llm_client import get_client          # ← changed

client = get_client()                             # ← changed


def resolve_ambiguities(
    layout: dict[str, Any],
    extracted_images: list[dict[str, Any]],
    areas_needing_resolution: list[str]
) -> dict[str, list[str]]:
    """
    For areas with ambiguous image references, use LLM to figure out
    which images belong to which area.

    Returns:
        { area_id: [image_id, image_id, ...], ... }
    """
    app_logger.info(f"Running Ambiguity Resolver for {len(areas_needing_resolution)} areas...")
    resolution_map = {}

    areas_to_resolve = [
        a for a in layout.get("areas", [])
        if a["area_id"] in areas_needing_resolution
    ]

    for area in areas_to_resolve:
        area_id = area["area_id"]
        raw_text = area.get("raw_issue_text", "")
        unassigned_images = layout.get("unassigned_images", [])

        if not unassigned_images:
            resolution_map[area_id] = []
            continue

        image_summary = "\n".join([
            f"- image_id: {img['image_id']}, page: {img['page_number']}, size: {img.get('width', '?')}x{img.get('height', '?')}"
            for img in unassigned_images
        ])

        try:
            matched_ids = _call_llm_for_ambiguity(area["area_name"], raw_text, image_summary)
            resolution_map[area_id] = matched_ids
            app_logger.debug(f"Area {area_id} resolved to images: {matched_ids}")
        except Exception as e:
            app_logger.error(f"Ambiguity resolution failed for area {area_id}: {e}")
            resolution_map[area_id] = []

    return resolution_map


def _call_llm_for_ambiguity(area_name: str, area_text: str, image_summary: str) -> list[str]:
    prompt = (
        f"You are analyzing a building inspection report.\n\n"
        f"Area Name: {area_name}\n"
        f"Area Description:\n{area_text}\n\n"
        f"Available unassigned images:\n{image_summary}\n\n"
        "Based on the area description (which may mention 'Photo 1', 'Photo 2', etc.), "
        "identify which image_ids are most likely associated with this area.\n"
        "Return ONLY a comma-separated list of image_ids. "
        "If none match, return the word 'none'. No explanation."
    )

    completion = client.chat.completions.create(
        model=config.LLM_MODEL,
        max_tokens=100,
        messages=[{"role": "user", "content": prompt}]
    )

    response = completion.choices[0].message.content or ""
    response = response.strip()

    if response.lower() == "none" or not response:
        return []

    return [img_id.strip() for img_id in response.split(",") if img_id.strip()]