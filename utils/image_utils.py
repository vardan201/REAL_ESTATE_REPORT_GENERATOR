# utils/image_utils.py
# Helper functions for image handling throughout the pipeline

import os
import base64
from pathlib import Path
from PIL import Image
from utils.logger import app_logger
from config import config


def image_to_base64(image_path: str) -> str:
    """Convert a local image file to base64 string for LLM input."""
    try:
        with open(image_path, "rb") as img_file:
            encoded = base64.b64encode(img_file.read()).decode("utf-8")
        return encoded
    except Exception as e:
        app_logger.error(f"Failed to encode image {image_path}: {e}")
        return ""


def image_to_data_url(image_path: str) -> str:
    """Convert image to data URL — used when passing images to LLM via image_url."""
    ext = Path(image_path).suffix.lower().replace(".", "")
    mime_map = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "webp": "webp"}
    mime = mime_map.get(ext, "jpeg")
    b64 = image_to_base64(image_path)
    if not b64:
        return ""
    return f"data:image/{mime};base64,{b64}"


def save_image_from_bytes(image_bytes: bytes, image_id: str, extension: str = "png") -> str:
    """
    Save raw image bytes to the extraction directory.
    Returns the saved file path.
    """
    filename = f"{image_id}.{extension}"
    filepath = os.path.join(config.IMAGE_EXTRACT_DIR, filename)
    try:
        with open(filepath, "wb") as f:
            f.write(image_bytes)
        app_logger.info(f"Image saved: {filepath}")
        return filepath
    except Exception as e:
        app_logger.error(f"Failed to save image {image_id}: {e}")
        return ""


def resize_image_for_report(image_path: str, max_width: int = 800) -> str:
    """
    Resize image if too large for PDF embedding.
    Returns path to resized image (overwrites original).
    """
    try:
        img = Image.open(image_path)
        w, h = img.size
        if w > max_width:
            ratio = max_width / w
            new_size = (max_width, int(h * ratio))
            img = img.resize(new_size, Image.LANCZOS)
            img.save(image_path)
            app_logger.info(f"Resized image {image_path} to {new_size}")
        return image_path
    except Exception as e:
        app_logger.error(f"Failed to resize image {image_path}: {e}")
        return image_path