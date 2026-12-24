"""Journalisation technique sans données sensibles."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from config import LOGS_DIR


def get_logger(name: str = "bibliodesk") -> logging.Logger:
    """Retourne un logger configuré avec rotation de fichiers."""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / "bibliodesk.log"

    logger.setLevel(logging.INFO)
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = RotatingFileHandler(
        log_file, maxBytes=1_048_576, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger
