from __future__ import annotations

import json
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel

from beatbuddy.exceptions import JobNotFoundError
from beatbuddy.models import ArtifactRecord, SongJob

ModelT = TypeVar("ModelT", bound=BaseModel)


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_model(path: Path, model: BaseModel) -> None:
    ensure_dir(path.parent)
    path.write_text(model.model_dump_json(indent=2), encoding="utf-8")


def read_model(path: Path, model_type: type[ModelT]) -> ModelT:
    return model_type.model_validate_json(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: dict) -> None:
    ensure_dir(path.parent)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def job_root(project_root: Path, job_id: str) -> Path:
    return project_root / "work" / "jobs" / job_id


def job_file(project_root: Path, job_id: str) -> Path:
    return job_root(project_root, job_id) / "song_job.json"


def artifact_file(project_root: Path, job_id: str, stage: str) -> Path:
    return job_root(project_root, job_id) / "artifacts" / f"{stage}.json"


def load_job(project_root: Path, job_id: str) -> SongJob:
    path = job_file(project_root, job_id)
    if not path.exists():
        raise JobNotFoundError(f"Job '{job_id}' was not found at {path}")
    return read_model(path, SongJob)


def load_artifact(project_root: Path, job_id: str, stage: str) -> ArtifactRecord | None:
    path = artifact_file(project_root, job_id, stage)
    if not path.exists():
        return None
    return read_model(path, ArtifactRecord)
