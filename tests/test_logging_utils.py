import logging
import shutil
from pathlib import Path

from beatbuddy.logging_utils import build_job_logger, close_job_logger


def test_job_logger_releases_handlers_and_rotates_paths(tmp_path: Path) -> None:
    first_job_root = tmp_path / "first"
    second_job_root = tmp_path / "second"

    first_logger = build_job_logger(first_job_root, "sample")
    first_logger.info("first message", extra={"job_id": "sample", "stage": "stage"})
    close_job_logger(first_logger)

    shutil.rmtree(first_job_root)

    second_logger = build_job_logger(second_job_root, "sample")
    second_logger.info("second message", extra={"job_id": "sample", "stage": "stage"})
    close_job_logger(second_logger)

    second_log_path = second_job_root / "logs" / "pipeline.log"
    assert second_log_path.exists()
    assert "second message" in second_log_path.read_text(encoding="utf-8")
    assert not logging.getLogger("beatbuddy.job.sample").handlers
