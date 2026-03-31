# extractors/thermal_extractor.py
# Node 5B: Extract structured thermal insights from thermal report layout

import re
from typing import Any
from utils.logger import app_logger


def extract_thermal_observations(layout: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Extract thermal findings from the thermal report layout.

    Returns list of:
    {
        thermal_id, area_id, area_name, finding_type,
        temperature_value, temperature_diff, description,
        page_number, associated_image_ids
    }
    """
    app_logger.info("Running Thermal Extractor...")
    findings = []
    counter = 1

    for area in layout.get("areas", []):
        raw_text = area.get("raw_issue_text", "").strip()
        if not raw_text:
            continue

        segments = _segment_thermal_text(raw_text)
        for segment in segments:
            finding = {
                "thermal_id": f"thermal_{counter:03d}",
                "area_id": area["area_id"],
                "area_name": area["area_name"],
                "finding_type": _detect_thermal_finding_type(segment),
                "temperature_value": _extract_temperature_value(segment),
                "temperature_diff": _extract_temperature_diff(segment),
                "description": segment.strip(),
                "page_number": area.get("page_number", 0),
                "associated_image_ids": [img["image_id"] for img in area.get("associated_images", [])]
            }
            findings.append(finding)
            counter += 1

    app_logger.info(f"Thermal extraction complete: {len(findings)} findings")
    return findings


def _segment_thermal_text(raw_text: str) -> list[str]:
    numbered = re.split(r"\n\s*\d+[\.\)]\s+", raw_text)
    if len(numbered) > 1:
        return [s.strip() for s in numbered if s.strip()]
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", raw_text)
    return [s.strip() for s in sentences if s.strip()] if len(sentences) > 1 else [raw_text]


def _detect_thermal_finding_type(text: str) -> str:
    text_lower = text.lower()
    if any(kw in text_lower for kw in ["hotspot", "hot spot", "elevated temperature", "high temp", "heat"]):
        return "hotspot"
    if any(kw in text_lower for kw in ["coldspot", "cold spot", "low temperature", "cold area"]):
        return "coldspot"
    if any(kw in text_lower for kw in ["normal", "no anomaly", "uniform", "consistent"]):
        return "normal"
    if any(kw in text_lower for kw in ["moisture", "damp", "wet", "seepage"]):
        return "moisture_signature"
    return "thermal_anomaly"


def _extract_temperature_value(text: str) -> str:
    """Extract temperature readings like '45°C', '113°F', '38.5 C'."""
    match = re.search(r"(\d+\.?\d*)\s*[°]?\s*([CcFf])\b", text)
    if match:
        return f"{match.group(1)}°{match.group(2).upper()}"
    return "Not Available"


def _extract_temperature_diff(text: str) -> str:
    """Extract temperature difference like 'ΔT = 5°C', 'difference of 3°C'."""
    match = re.search(r"(?:delta|diff(?:erence)?|[ΔΔ])[^\d]*(\d+\.?\d*)\s*[°]?\s*([CcFf])?", text, re.IGNORECASE)
    if match:
        unit = match.group(2).upper() if match.group(2) else "C"
        return f"{match.group(1)}°{unit}"
    return "Not Available"