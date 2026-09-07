import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

logger = logging.getLogger("AI_Assistant")
logger.addHandler(logging.NullHandler())

def configure_logging():
    if any(isinstance(h, RotatingFileHandler) for h in logger.handlers):
        return
    directory = Path(__file__).resolve().parent / "logs"
    directory.mkdir(exist_ok=True)
    handler = RotatingFileHandler(directory / "assistant.log", maxBytes=2_000_000,
                                  backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
