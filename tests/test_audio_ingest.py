from __future__ import annotations

import asyncio
import logging
from pathlib import Path

import pytest

from beatbuddy.agents.audio_ingest import AudioIngestAgent
from beatbuddy.agents.base import StageContext
from beatbuddy.exceptions import StageExecutionError
from beatbuddy.models import SongJob
from conftest import FakeRunner


def _make_context(tmp_path: Path) -> StageContext:
    return StageContext(
        project_root=tmp_path,
        job_root=tmp_path,
        runner=FakeRunner(),
        skills={},
        logger=logging.getLogger("test.audio_ingest"),
    )


def test_audio_ingest_raises_on_missing_input_file(tmp_path: Path) -> None:
    agent = AudioIngestAgent()
    job = SongJob(id="test", input_path="/nonexistent/file.wav", output_dir=str(tmp_path))
    context = _make_context(tmp_path)
    with pytest.raises(StageExecutionError, match="not found"):
        asyncio.run(agent.run(job, context))


def test_audio_ingest_raises_on_directory_input(tmp_path: Path) -> None:
    agent = AudioIngestAgent()
    job = SongJob(id="test", input_path=str(tmp_path), output_dir=str(tmp_path))
    context = _make_context(tmp_path)
    with pytest.raises(StageExecutionError, match="not a file"):
        asyncio.run(agent.run(job, context))
