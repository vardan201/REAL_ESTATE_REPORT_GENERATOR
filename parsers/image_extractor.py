# parsers/image_extractor.py
# Node 2: Extract all embedded images from PDFs
# Uses PyMuPDF (fitz) — most reliable for embedded image extraction

import fitz
import os
from typing import Any
from config import config
from utils.logger import app_logger
from utils.image_utils import save_image_from_bytes


def extract_images(pdf_path: str, doc_type: str = "inspection") -> list[dict[str, Any]]:
    """
    Extract all images embedded in the PDF.

    Args:
        pdf_path: Path to the PDF file
        doc_type: "inspection" or "thermal" — used for image ID prefix

    Returns:
        List of image metadata dicts:
        [
            {
                "image_id": str,       e.g. "inspection_p2_img1"
                "file_path": str,      local saved path
                "page_number": int,
                "bbox": tuple,         position on page (x0,y0,x1,y1)
                "width": int,
                "height": int,
                "extension": str
            },
            ...
        ]
    """
    app_logger.info(f"Extracting images from: {pdf_path} (type={doc_type})")
    extracted = []

    try:
        doc = fitz.open(pdf_path)
        for page_index, page in enumerate(doc):
            pnum = page_index + 1
            image_list = page.get_images(full=True)

            for img_index, img_info in enumerate(image_list):
                xref = img_info[0]
                img_index_1based = img_index + 1

                try:
                    base_image = doc.extract_image(xref)
                    image_bytes = base_image["image"]
                    extension = base_image["ext"]      # png, jpeg, etc.
                    width = base_image["width"]
                    height = base_image["height"]

                    # Skip very small images (likely icons/logos)
                    if width < 50 or height < 50:
                        continue

                    image_id = f"{doc_type}_p{pnum}_img{img_index_1based}"
                    file_path = save_image_from_bytes(image_bytes, image_id, extension)

                    if not file_path:
                        continue

                    # Get image position (bbox) on the page
                    bbox = _get_image_bbox(page, xref)

                    extracted.append({
                        "image_id": image_id,
                        "file_path": file_path,
                        "page_number": pnum,
                        "bbox": bbox,
                        "width": width,
                        "height": height,
                        "extension": extension
                    })

                    app_logger.debug(f"Extracted image: {image_id} ({width}x{height})")

                except Exception as e:
                    app_logger.warning(f"Failed to extract image xref={xref} on page {pnum}: {e}")

        doc.close()

    except Exception as e:
        app_logger.error(f"Image extraction failed for {pdf_path}: {e}")

    app_logger.info(f"Total images extracted from {pdf_path}: {len(extracted)}")
    return extracted


def _get_image_bbox(page: fitz.Page, xref: int) -> tuple:
    """Get the bounding box of an image on the page using its xref."""
    try:
        for img_block in page.get_image_rects(xref):
            return tuple(img_block)  # returns first rect
    except Exception:
        pass
    return (0, 0, 0, 0)