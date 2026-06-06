"""
Configuration du logger partagé.
Niveau configurable via LOG_LEVEL (DEBUG, INFO, WARNING, ERROR).
"""

import logging
import os
import sys


def setup_logger(name: str) -> logging.Logger:
    """Retourne un logger formaté pour le module `name`."""
    level = os.getenv("LOG_LEVEL", "INFO").upper()

    logger = logging.getLogger(name)
    if logger.handlers:
        return logger  # déjà configuré

    logger.setLevel(getattr(logging, level, logging.INFO))

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter(
            fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    logger.addHandler(handler)
    return logger
