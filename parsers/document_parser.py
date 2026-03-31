# parsers/document_parser.py
# Node 1: Deterministic PDF text + table + bbox extraction
# Uses pdfplumber (text/tables) + PyMuPDF/fitz (bounding boxes + page layout)

import fitz          # PyMuPDF
import pdfplumber
from typing import Any
from utils.logger import app_logger


def parse_document(pdf_path: str) -> dict[str, Any]:
    """
    Extract raw text, tables, and bounding box layout from a PDF.

    Returns:
        {
            "pages": [
                {
                    "page_number": int,
                    "raw_text": str,
                    "tables": [ [[cell, ...], ...], ... ],
                    "blocks": [
                        {
                            "block_type": "text" | "image",
                            "bbox": (x0, y0, x1, y1),
                            "text": str | None,
                            "block_no": int
                        },
                        ...
                    ]
                },
                ...
            ],
            "source_path": str,
            "total_pages": int
        }
    """
    app_logger.info(f"Parsing document: {pdf_path}")
    result = {
        "source_path": pdf_path,
        "total_pages": 0,
        "pages": []
    }

    # ── Step 1: pdfplumber for text + tables ──────────────────
    plumber_data = {}
    try:
        with pdfplumber.open(pdf_path) as pdf:
            result["total_pages"] = len(pdf.pages)
            for page in pdf.pages:
                pnum = page.page_number
                raw_text = page.extract_text() or ""
                tables = page.extract_tables() or []
                plumber_data[pnum] = {
                    "raw_text": raw_text,
                    "tables": tables
                }
    except Exception as e:
        app_logger.error(f"pdfplumber failed on {pdf_path}: {e}")

    # ── Step 2: PyMuPDF for bounding boxes + block structure ──
    try:
        doc = fitz.open(pdf_path)
        for page_index, page in enumerate(doc):
            pnum = page_index + 1
            blocks_raw = page.get_text("dict")["blocks"]
            blocks = []
            for block in blocks_raw:
                btype = "image" if block["type"] == 1 else "text"
                text_content = ""
                if btype == "text":
                    for line in block.get("lines", []):
                        for span in line.get("spans", []):
                            text_content += span.get("text", "") + " "
                blocks.append({
                    "block_type": btype,
                    "bbox": tuple(block["bbox"]),
                    "text": text_content.strip() if btype == "text" else None,
                    "block_no": block.get("number", 0)
                })

            result["pages"].append({
                "page_number": pnum,
                "raw_text": plumber_data.get(pnum, {}).get("raw_text", ""),
                "tables": plumber_data.get(pnum, {}).get("tables", []),
                "blocks": blocks
            })
        doc.close()
    except Exception as e:
        app_logger.error(f"PyMuPDF failed on {pdf_path}: {e}")

    app_logger.info(f"Parsed {result['total_pages']} pages from {pdf_path}")
    return result