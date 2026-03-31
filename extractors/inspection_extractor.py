# extractors/inspection_extractor.py
# Node 5A: Extract structured observations from the inspection report layout

import re
from typing import Any
from utils.logger import app_logger

HIGH_SEVERITY_KEYWORDS = ["severe", "major", "structural", "collapse", "dangerous", "extensive", "critical", "serious", "heavy"]
MEDIUM_SEVERITY_KEYWORDS = ["moderate", "significant", "spreading", "recurring", "noticeable"]
LOW_SEVERITY_KEYWORDS = ["minor", "small", "surface", "hairline", "slight", "minimal"]


def extract_inspection_observations(layout: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Extract structured observations from layout-reconstructed inspection doc.

    Returns list of:
    {
        obs_id, area_id, area_name, issue_type, description,
        raw_text, page_number, severity_hint, photo_refs, associated_image_ids
    }
    """
    app_logger.info("Running Inspection Extractor...")
    observations = []
    obs_counter = 1

    for area in layout.get("areas", []):
        area_id = area["area_id"]
        area_name = area["area_name"]
        raw_text = area.get("raw_issue_text", "").strip()
        page_number = area.get("page_number", 0)
        associated_images = area.get("associated_images", [])

        if not raw_text:
            continue

        issue_segments = _segment_into_issues(raw_text)

        for segment in issue_segments:
            obs = {
                "obs_id": f"obs_{obs_counter:03d}",
                "area_id": area_id,
                "area_name": area_name,
                "issue_type": _detect_issue_type(segment),
                "description": _clean_description(segment),
                "raw_text": segment.strip(),
                "page_number": page_number,
                "severity_hint": _detect_severity_hint(segment),
                "photo_refs": _extract_photo_refs(segment),
                "associated_image_ids": [img["image_id"] for img in associated_images]
            }
            observations.append(obs)
            obs_counter += 1

    app_logger.info(f"Inspection extraction complete: {len(observations)} observations found")
    return observations


def _segment_into_issues(raw_text: str) -> list[str]:
    numbered = re.split(r"\n\s*\d+[\.\)]\s+", raw_text)
    if len(numbered) > 1:
        return [s.strip() for s in numbered if s.strip()]
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", raw_text)
    if len(sentences) > 1:
        return _group_sentences_into_issues(sentences)
    return [raw_text] if raw_text.strip() else []


def _group_sentences_into_issues(sentences: list[str]) -> list[str]:
    issue_kws = ["dampness", "seepage", "leakage", "crack", "stain", "moisture",
                 "peeling", "efflorescence", "corrosion", "hotspot", "water", "damage"]
    groups = []
    current = ""
    for sent in sentences:
        starts_new = any(kw in sent.lower() for kw in issue_kws)
        if starts_new and current:
            groups.append(current.strip())
            current = sent
        else:
            current += " " + sent
    if current.strip():
        groups.append(current.strip())
    return groups if groups else sentences


def _detect_issue_type(text: str) -> str:
    text_lower = text.lower()
    issue_map = {
        "dampness": ["damp", "dampness", "wet", "moisture", "humid"],
        "seepage": ["seep", "seepage", "oozing", "percolation"],
        "leakage": ["leak", "leakage", "drip", "water ingress", "water penetration"],
        "crack": ["crack", "fracture", "fissure", "split"],
        "stain": ["stain", "discolor", "discolouration", "mark"],
        "peeling": ["peel", "peeling", "flaking", "spalling"],
        "efflorescence": ["efflor", "salt", "white deposit", "crystalline"],
        "corrosion": ["corros", "rust", "oxidation"],
        "structural": ["structural", "settlement", "subsidence"]
    }
    for issue_type, keywords in issue_map.items():
        for kw in keywords:
            if kw in text_lower:
                return issue_type
    return "general_observation"


def _detect_severity_hint(text: str) -> str:
    text_lower = text.lower()
    for kw in HIGH_SEVERITY_KEYWORDS:
        if kw in text_lower:
            return "high"
    for kw in MEDIUM_SEVERITY_KEYWORDS:
        if kw in text_lower:
            return "medium"
    for kw in LOW_SEVERITY_KEYWORDS:
        if kw in text_lower:
            return "low"
    return "unknown"


def _extract_photo_refs(text: str) -> list[str]:
    return re.findall(r"(?:Photo|Figure|Image|Img|Fig)\.?\s*\d+", text, re.IGNORECASE)


def _clean_description(text: str) -> str:
    cleaned = re.sub(r"\(?\s*(?:Photo|Figure|Image|Fig)\.?\s*\d+\s*\)?", "", text, flags=re.IGNORECASE)
    return re.sub(r"\s{2,}", " ", cleaned).strip()