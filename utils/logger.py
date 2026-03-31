import os
import sys
from loguru import logger
from config import config


def setup_logger():
    # ✅ FIX: Create logs directory BEFORE loguru tries to open the file
    log_dir = os.path.dirname(config.LOG_FILE)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)

    logger.remove()  # Remove default handler

    # Console
    logger.add(
        sys.stdout,
        level=config.LOG_LEVEL,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
               "<level>{level: <8}</level> | "
               "<cyan>{name}</cyan>:<cyan>{function}</cyan> - "
               "<level>{message}</level>"
    )

    # File
    logger.add(
        config.LOG_FILE,
        level=config.LOG_LEVEL,
        rotation="10 MB",
        retention="7 days",
        format="{time} | {level} | {name}:{function} - {message}"
    )

    return logger


app_logger = setup_logger()