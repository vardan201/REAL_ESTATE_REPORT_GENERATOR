# routers/llm_router.py
# Node 4: Decide whether to invoke LLM for each data chunk
# Pure rule-based logic — no LLM call here

from typing import Any
from config import config
from utils.logger import app_logger


def route(layout: dict[str, Any], parsed_doc: dict[str, Any]) -> dict[str, Any]:
    """
    Analyze extracted data and return routing flags for the parallel layer.

    Returns:
        {
            "use_llm_for_tables": bool,
            "use_llm_for_images": bool,
            "use_llm_for_ambiguity": bool,
            "areas_needing_table_llm": [area_id, ...],
            "areas_needing_ambiguity_resolution": [area_id, ...],
            "image_ids_for_understanding": [image_id, ...]
        }
    """
    app_logger.info("Running LLM Router...")

    routing = {
        "use_llm_for_tables": False,
        "use_llm_for_images": False,
        "use_llm_for_ambiguity": False,
        "areas_needing_table_llm": [],
        "areas_needing_ambiguity_resolution": [],
        "image_ids_for_understanding": []
    }

    # ── Rule 1: Check for broken/empty tables ─────────────────
    for page in parsed_doc["pages"]:
        for table in page.get("tables", []):
            if _is_table_broken(table):
                routing["use_llm_for_tables"] = True
                app_logger.debug(f"Broken table detected on page {page['page_number']}")
                break

    # ── Rule 2: Any images present → use LLM for understanding
    all_images = []
    for area in layout["areas"]:
        all_images.extend(area["associated_images"])
    all_images.extend(layout["unassigned_images"])

    if all_images:
        routing["use_llm_for_images"] = True
        routing["image_ids_for_understanding"] = [
            img["image_id"] for img in all_images
        ]
        app_logger.debug(f"{len(all_images)} images queued for LLM understanding")

    # ── Rule 3: Areas with no associated images but issue text
    #            → ambiguity resolution needed
    for area in layout["areas"]:
        if not area["associated_images"] and area["raw_issue_text"].strip():
            if _has_ambiguous_reference(area["raw_issue_text"]):
                routing["use_llm_for_ambiguity"] = True
                routing["areas_needing_ambiguity_resolution"].append(area["area_id"])
                app_logger.debug(
                    f"Ambiguity detected in area: {area['area_name']}"
                )

    app_logger.info(
        f"Routing flags → tables={routing['use_llm_for_tables']}, "
        f"images={routing['use_llm_for_images']}, "
        f"ambiguity={routing['use_llm_for_ambiguity']}"
    )
    return routing


def _is_table_broken(table: list) -> bool:
    """
    Heuristic: table is broken if >30% of cells are None or empty.
    """
    if not table:
        return True
    total_cells = 0
    empty_cells = 0
    for row in table:
        for cell in row:
            total_cells += 1
            if cell is None or str(cell).strip() == "":
                empty_cells += 1
    if total_cells == 0:
        return True
    return (empty_cells / total_cells) > 0.30


def _has_ambiguous_reference(text: str) -> bool:
    """
    Heuristic: text references a photo/figure but the mapping is unclear.
    """
    import re
    patterns = [
        r"photo\s*\d+",
        r"figure\s*\d+",
        r"image\s*\d+",
        r"refer\s+to",
        r"as shown",
        r"see photo"
    ]
    for pattern in patterns:
        if re.search(pattern, text, re.IGNORECASE):
            return True
    return False