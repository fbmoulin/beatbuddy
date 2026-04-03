from __future__ import annotations

import json
import logging
from logging import Logger
from pathlib import Path
from typing import Any

from beatbuddy.store import ensure_dir


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if hasattr(record, "job_id"):
            payload["job_id"] = record.job_id
        if hasattr(record, "stage"):
            payload["stage"] = record.stage
        if hasattr(record, "command"):
            payload["command"] = record.command
        if hasattr(record, "status"):
            payload["status"] = record.status
        if hasattr(record, "duration_seconds"):
            payload["duration_seconds"] = record.duration_seconds
        return json.dumps(payload, ensure_ascii=True)


def build_job_logger(job_root: Path, job_id: str) -> Logger:
    logger_name = f"beatbuddy.job.{job_id}"
    logger = logging.getLogger(logger_name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    logger.propagate = False
    logs_dir = ensure_dir(job_root / "logs")
    file_handler = logging.FileHandler(logs_dir / "pipeline.log", encoding="utf-8")
    file_handler.setFormatter(JsonFormatter())
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(logging.Formatter("[%(levelname)s] %(name)s - %(message)s"))
    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)
    return logger


def close_job_logger(logger: Logger) -> None:
    for handler in list(logger.handlers):
        handler.flush()
        handler.close()
        logger.removeHandler(handler)
