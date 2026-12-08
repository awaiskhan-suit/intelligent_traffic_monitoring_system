import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sys


def setup_application_logger(log_file_path: Path | str) -> logging.Logger:
    """Configure application logger writing to local rotating log file and stderr."""
    target_path = Path(log_file_path)
    logger = logging.getLogger("TrafficAIMonitor")

    target_path.parent.mkdir(parents=True, exist_ok=True)
    logger.setLevel(logging.INFO)
    logger.propagate = False

    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(threadName)s | %(message)s",
        datefmt="%d-%m-%Y %I:%M:%S %p",
    )

    file_handler = RotatingFileHandler(
        filename=str(target_path),
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.INFO)

    stream_handler = logging.StreamHandler(stream=sys.stderr)
    stream_handler.setFormatter(formatter)
    stream_handler.setLevel(logging.WARNING)

    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)
    return logger