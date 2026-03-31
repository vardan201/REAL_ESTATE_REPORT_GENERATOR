# parsers/layout_reconstruction.py
# Node 3: Rebuild document structure from parser output
# Maps: Area Headings → Issue Descriptions → Associated Images
# Pure heuristics — NO LLM dependency

import re
from typing import Any
from utils.logger import app_logger

# Keywords that indicate a section heading for an impacted area
AREA_HEADING_PATTERNS = [
    r"impacted area\s*\d+",
    r"area\s*\d+",
    r"location\s*\d+",
    r"zone\s*\d+",
    r"room\s*\d+",
    r"floor\s*\d+",
    r"section\s*\d+"
]

ISSUE_KEYWORDS = [
    "dampness", "seepage", "leakage", "crack", "stain",
    "moisture", "peeling", "efflorescence", "corrosion",
    "hotspot", "coldspot", "thermal", "water", "damage"
]


def reconstruct_layout(
    parsed_doc: dict[str, Any],
    extracted_images: list[dict[str, Any]]
) -> dict[str, Any]:
    """
    Reconstruct the logical structure of the document.

    Args:
        parsed_doc: Output from document_parser.parse_document()
        extracted_images: Output from image_extractor.extract_images()

    Returns:
        {
            "areas": [
                {
                    "area_id": str,
                    "area_name": str,
                    "page_number": int,
                    "bbox": tuple,
                    "text_blocks": [...],
                    "associated_images": [...],
                    "raw_issue_text": str
                },
                ...
            ],
            "unassigned_images": [...],
            "unassigned_text_blocks": [...]
        }
    """
    app_logger.info("Reconstructing document layout...")

    areas = []
    unassigned_images = list(extracted_images)  # Start with all, remove as assigned
    unassigned_text_blocks = []

    for page_data in parsed_doc["pages"]:
        pnum = page_data["page_number"]
        blocks = page_data["blocks"]

        current_area = None

        for block in blocks:
            if block["block_type"] != "text" or not block["text"]:
                continue

            text_lower = block["text"].lower().strip()

            # ── Check if this block is an area heading ────────
            if _is_area_heading(text_lower):
                area_id = f"area_{len(areas) + 1}"
                current_area = {
                    "area_id": area_id,
                    "area_name": block["text"].strip(),
                    "page_number": pnum,
                    "bbox": block["bbox"],
                    "text_blocks": [],
                    "associated_images": [],
                    "raw_issue_text": ""
                }
                areas.append(current_area)
                app_logger.debug(f"Found area heading: {block['text'].strip()}")

            elif current_area is not None:
                # ── Attach text blocks to current area ────────
                current_area["text_blocks"].append(block)
                current_area["raw_issue_text"] += " " + block["text"]

            else:
                unassigned_text_blocks.append(block)

        # ── Assign images to areas by spatial proximity ───────
        page_images = [img for img in extracted_images if img["page_number"] == pnum]
        for image in page_images:
            matched_area = _match_image_to_area(image, areas, pnum)
            if matched_area:
                matched_area["associated_images"].append(image)
                if image in unassigned_images:
                    unassigned_images.remove(image)

    app_logger.info(
        f"Layout reconstruction complete: {len(areas)} areas found, "
        f"{len(unassigned_images)} unassigned images"
    )

    return {
        "areas": areas,
        "unassigned_images": unassigned_images,
        "unassigned_text_blocks": unassigned_text_blocks
    }


def _is_area_heading(text: str) -> bool:
    """Check if a text block looks like an area/section heading."""
    for pattern in AREA_HEADING_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return True
    return False


def _match_image_to_area(
    image: dict,
    areas: list[dict],
    page_number: int
) -> dict | None:
    """
    Match an image to the nearest area heading on the same page
    using vertical proximity (y-coordinate of bbox).
    """
    page_areas = [a for a in areas if a["page_number"] == page_number]
    if not page_areas:
        return None

    img_y = image["bbox"][1]  # top y of image
    best_area = None
    best_distance = float("inf")

    for area in page_areas:
        area_y = area["bbox"][1]
        # Image should be BELOW the heading
        if img_y >= area_y:
            distance = img_y - area_y
            if distance < best_distance:
                best_distance = distance
                best_area = area

    return best_area