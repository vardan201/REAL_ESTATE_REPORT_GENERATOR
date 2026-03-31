# extractors/table_understanding.py
# Node 5C: Use Multimodal LLM to reconstruct broken/complex tables
# Only triggered if router flags use_llm_for_tables = True

import json
from typing import Any
from config import config
from utils.logger import app_logger
from utils.llm_client import get_client          # ← changed

client = get_client()      


def understand_tables(parsed_doc: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Reconstruct broken tables from parsed document pages.

    Returns:
        [
            {
                "page_number": int,
                "table_index": int,
                "reconstructed_rows": [ [cell, ...], ... ],
                "summary": str
            },
            ...
        ]
    """
    app_logger.info("Running Table Understanding (LLM)...")
    results = []

    for page in parsed_doc.get("pages", []):
        pnum = page["page_number"]
        for t_idx, table in enumerate(page.get("tables", [])):
            if not _is_table_broken(table):
                continue

            raw_table_text = _table_to_text(table)
            try:
                reconstructed, summary = _call_llm_for_table(raw_table_text, pnum)
                results.append({
                    "page_number": pnum,
                    "table_index": t_idx,
                    "reconstructed_rows": reconstructed,
                    "summary": summary
                })
                app_logger.debug(f"Table reconstructed on page {pnum}, index {t_idx}")
            except Exception as e:
                app_logger.error(f"Table LLM failed page {pnum} idx {t_idx}: {e}")
                results.append({
                    "page_number": pnum,
                    "table_index": t_idx,
                    "reconstructed_rows": table,
                    "summary": "Table reconstruction failed"
                })

    app_logger.info(f"Table understanding complete: {len(results)} tables processed")
    return results


def _is_table_broken(table: list) -> bool:
    if not table:
        return True
    total, empty = 0, 0
    for row in table:
        for cell in row:
            total += 1
            if cell is None or str(cell).strip() == "":
                empty += 1
    return total == 0 or (empty / total) > 0.30


def _table_to_text(table: list) -> str:
    lines = []
    for row in table:
        cells = [str(c) if c is not None else "" for c in row]
        lines.append(" | ".join(cells))
    return "\n".join(lines)


def _call_llm_for_table(table_text: str, page_number: int) -> tuple[list, str]:
    prompt = (
        f"The following is a partially broken table extracted from a building inspection report (page {page_number}).\n"
        f"Some cells may be empty or garbled.\n\n"
        f"TABLE:\n{table_text}\n\n"
        "Your task:\n"
        "1. Reconstruct the table as best as you can, filling obvious gaps logically.\n"
        "2. Return the result as a JSON object with two keys:\n"
        '   "rows": a list of lists (the reconstructed table rows)\n'
        '   "summary": a one-sentence plain-English summary of what the table contains\n'
        "Return ONLY the JSON object. No explanation, no markdown fences."
    )

    completion = client.chat.completions.create(
        model=config.LLM_MODEL,
        max_tokens=800,
        messages=[{"role": "user", "content": prompt}]
    )

    response_text = completion.choices[0].message.content or "{}"
    # Strip markdown fences if present
    response_text = response_text.strip().lstrip("```json").lstrip("```").rstrip("```").strip()

    try:
        parsed = json.loads(response_text)
        rows = parsed.get("rows", [])
        summary = parsed.get("summary", "Not Available")
        return rows, summary
    except json.JSONDecodeError:
        return [], response_text[:200]