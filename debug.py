"""
Debug logger for Sonder.

Each run writes to its own file in logs/ (gitignored):
    logs/2026-03-24_09-52-17.log

To follow the latest run:
    tail -f $(ls -t logs/*.log | head -1)
"""
from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

_LOGS_DIR = Path(__file__).parent / "logs"
_LOGS_DIR.mkdir(exist_ok=True)

_run_id = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
_LOG_PATH = _LOGS_DIR / f"{_run_id}.log"

_logger = logging.getLogger("dungeon")
_logger.setLevel(logging.DEBUG)
_logger.propagate = False

_fh = logging.FileHandler(_LOG_PATH, encoding="utf-8", mode="w")
_fh.setLevel(logging.DEBUG)
_fh.setFormatter(logging.Formatter("%(asctime)s  %(levelname)-5s  %(message)s", datefmt="%H:%M:%S"))
_logger.addHandler(_fh)


def log(msg: str, level: str = "info") -> None:
    getattr(_logger, level)(msg)


def log_separator(label: str = "") -> None:
    bar = "─" * 60
    if label:
        _logger.info(f"┌{bar}")
        _logger.info(f"│  {label}")
        _logger.info(f"└{bar}")
    else:
        _logger.info(bar)
