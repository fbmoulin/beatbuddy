from __future__ import annotations

import asyncio
import os
import hashlib
import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from beatbuddy.exceptions import JobNotFoundError
from beatbuddy.models import ArtifactRecord, SongJob


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_model(path: Path, model: BaseModel) -> None:
    ensure_dir(path.parent)
    path.write_text(model.model_dump_json(indent=2), encoding="utf-8")


async def write_model_async(path: Path, model: BaseModel) -> None:
    await asyncio.to_thread(write_model, path, model)


def read_model[ModelT: BaseModel](path: Path, model_type: type[ModelT]) -> ModelT:
    return model_type.model_validate_json(path.read_text(encoding="utf-8"))


async def read_model_async[ModelT: BaseModel](path: Path, model_type: type[ModelT]) -> ModelT:
    return await asyncio.to_thread(read_model, path, model_type)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    ensure_dir(path.parent)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


async def write_json_async(path: Path, payload: dict[str, Any]) -> None:
    await asyncio.to_thread(write_json, path, payload)


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


async def read_json_async(path: Path) -> dict[str, Any]:
    return await asyncio.to_thread(read_json, path)


def job_root(project_root: Path, job_id: str) -> Path:
    custom = os.environ.get("BEATBUDDY_WORK_DIR")
    if custom:
        return Path(custom) / job_id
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


async def load_job_async(project_root: Path, job_id: str) -> SongJob:
    return await asyncio.to_thread(load_job, project_root, job_id)


def load_artifact(project_root: Path, job_id: str, stage: str) -> ArtifactRecord | None:
    path = artifact_file(project_root, job_id, stage)
    if not path.exists():
        return None
    try:
        return read_model(path, ArtifactRecord)
    except Exception:
        return None


async def load_artifact_async(project_root: Path, job_id: str, stage: str) -> ArtifactRecord | None:
    return await asyncio.to_thread(load_artifact, project_root, job_id, stage)


def calculate_file_hash(path: Path) -> str:
    if not path.exists() or not path.is_file():
        return ""
    sha256 = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(8192):
            sha256.update(chunk)
    return sha256.hexdigest()


async def calculate_file_hash_async(path: Path) -> str:
    return await asyncio.to_thread(calculate_file_hash, path)
