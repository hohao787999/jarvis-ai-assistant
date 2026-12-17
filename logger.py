import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from paths import LOGS_DIR

logger = logging.getLogger("AI_Assistant")
logger.addHandler(logging.NullHandler())

def configure_logging():
    if any(isinstance(h, RotatingFileHandler) for h in logger.handlers):
        return
    directory = LOGS_DIR
    directory.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(directory / "assistant.log", maxBytes=2_000_000,
                                  backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
