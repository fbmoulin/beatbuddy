from __future__ import annotations

from pathlib import Path

import pytest

from beatbuddy.models import SongJob
from beatbuddy.store import load_artifact, read_json, read_model, write_json, write_model


def test_write_and_read_model_roundtrip(tmp_path: Path) -> None:
    job = SongJob(id="job-1", input_path="/audio/song.mp3", output_dir="/out")
    dest = tmp_path / "jobs" / "job-1" / "song_job.json"

    write_model(dest, job)
    loaded = read_model(dest, SongJob)

    assert loaded == job


def test_write_and_read_json_roundtrip(tmp_path: Path) -> None:
    payload = {"key": "value", "count": 42, "nested": {"a": True}}
    dest = tmp_path / "data" / "payload.json"

    write_json(dest, payload)
    loaded = read_json(dest)

    assert loaded == payload


def test_read_json_raises_on_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.json"

    with pytest.raises(FileNotFoundError):
        read_json(missing)


def test_load_artifact_returns_none_for_missing_stage(tmp_path: Path) -> None:
    result = load_artifact(tmp_path, "job-99", "nonexistent_stage")

    assert result is None
