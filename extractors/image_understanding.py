# extractors/image_understanding.py
# Node 5D: Use Multimodal LLM to interpret visual content of extracted images

# extractors/image_understanding.py
# Node 5D: Use Multimodal LLM to interpret visual content of extracted images

import os
from typing import Any
from config import config
from utils.logger import app_logger
from utils.image_utils import image_to_data_url
from utils.llm_client import get_client          # ← changed

client = get_client()                             # ← changed


def understand_images(image_metadata_list: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Send each image to LLM for visual interpretation.

    Args:
        image_metadata_list: list of image dicts with 'image_id' and 'file_path'

    Returns:
        list of {
            image_id, file_path, llm_description, detected_issues, confidence
        }
    """
    app_logger.info(f"Running Image Understanding on {len(image_metadata_list)} images...")
    results = []

    for img in image_metadata_list:
        image_id = img.get("image_id", "unknown")
        file_path = img.get("file_path", "")

        if not file_path or not os.path.exists(file_path):
            app_logger.warning(f"Image file not found: {file_path}")
            results.append({
                "image_id": image_id,
                "file_path": file_path,
                "llm_description": "Image Not Available",
                "detected_issues": [],
                "confidence": 0.0
            })
            continue

        data_url = image_to_data_url(file_path)
        if not data_url:
            results.append({
                "image_id": image_id,
                "file_path": file_path,
                "llm_description": "Could not encode image",
                "detected_issues": [],
                "confidence": 0.0
            })
            continue

        try:
            description, issues, confidence = _call_llm_for_image(data_url)
            results.append({
                "image_id": image_id,
                "file_path": file_path,
                "llm_description": description,
                "detected_issues": issues,
                "confidence": confidence
            })
            app_logger.debug(f"Image {image_id} → issues: {issues}")
        except Exception as e:
            app_logger.error(f"LLM image understanding failed for {image_id}: {e}")
            results.append({
                "image_id": image_id,
                "file_path": file_path,
                "llm_description": "LLM analysis failed",
                "detected_issues": [],
                "confidence": 0.0
            })

    app_logger.info(f"Image understanding complete: {len(results)} images processed")
    return results


def _call_llm_for_image(data_url: str) -> tuple[str, list[str], float]:
    """Call the multimodal LLM and parse response."""
    prompt = (
        "You are a building inspection expert analyzing a site photo. "
        "Look carefully at this image and identify:\n"
        "1. What building issues are visible (dampness, cracks, leakage, seepage, peeling, stains, corrosion, efflorescence, etc.)\n"
        "2. How severe does it look (high / medium / low)\n"
        "3. What area of the building this appears to be (wall, ceiling, floor, corner, etc.)\n\n"
        "Respond in this exact format:\n"
        "DESCRIPTION: <one clear sentence describing what you see>\n"
        "ISSUES: <comma-separated list of detected issues, or 'none' if clean>\n"
        "CONFIDENCE: <a number from 0.0 to 1.0>\n"
        "Do not add anything else."
    )

    completion = client.chat.completions.create(
        model=config.LLM_MODEL,
        max_tokens=300,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": data_url}}
                ]
            }
        ]
    )

    response_text = completion.choices[0].message.content or ""
    return _parse_image_response(response_text)


def _parse_image_response(response: str) -> tuple[str, list[str], float]:
    """Parse structured LLM response into components."""
    description = "Not Available"
    issues = []
    confidence = 0.5

    for line in response.strip().splitlines():
        line = line.strip()
        if line.upper().startswith("DESCRIPTION:"):
            description = line.split(":", 1)[1].strip()
        elif line.upper().startswith("ISSUES:"):
            raw_issues = line.split(":", 1)[1].strip()
            if raw_issues.lower() != "none":
                issues = [i.strip().lower() for i in raw_issues.split(",") if i.strip()]
        elif line.upper().startswith("CONFIDENCE:"):
            try:
                confidence = float(line.split(":", 1)[1].strip())
            except ValueError:
                confidence = 0.5

    return description, issues, confidence