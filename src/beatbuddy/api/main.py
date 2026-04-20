from __future__ import annotations

import asyncio
import logging
import os
import sys
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path

from fastapi import (
    FastAPI,
    File,
    HTTPException,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from beatbuddy.models import (
    CreateJobResponse,
    ExportMode,
    HealthResponse,
    JobRunStatus,
    JobStatusResponse,
    JobSummary,
    SongJob,
)
from beatbuddy.orchestrator import STAGE_SEQUENCE, Orchestrator
from beatbuddy.store import ensure_dir, load_artifact, load_job, resolve_work_dir

APP_TITLE = "BeatBuddy Pipeline V3 API"
APP_VERSION = "3.0.0"
LOCAL_DATA_DIR_NAME = "BeatBuddyV3"
UPLOAD_FILE = File(...)

CreateTaskFn = Callable[[Awaitable[None]], asyncio.Task[None]]


def resolve_runtime_roots(
    project_root: Path | None = None,
    data_root: Path | None = None,
) -> tuple[Path, Path, Path]:
    if hasattr(sys, "frozen") and sys.frozen:
        resolved_project_root = project_root or Path(sys._MEIPASS)
        local_appdata = Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
        resolved_data_root = data_root or local_appdata / LOCAL_DATA_DIR_NAME
    else:
        resolved_project_root = (project_root or Path.cwd()).resolve()
        resolved_data_root = (data_root or resolved_project_root / "work").resolve()

    work_dir = ensure_dir(resolved_data_root / "jobs")
    return resolved_project_root, resolved_data_root, work_dir


def build_job_id(filename: str | None) -> str:
    safe_name = Path(filename or "upload.bin").name
    stem = Path(safe_name).stem or "upload"
    return f"{stem}-{uuid.uuid4().hex[:4]}"


def build_job_status_response(
    project_root: Path,
    active_jobs: dict[str, asyncio.Task[None]],
    job_id: str,
) -> JobStatusResponse:
    current_stage: str | None = None
    stages_status: dict[str, str] = {}
    completed_count = 0
    has_failed = False

    for stage in STAGE_SEQUENCE:
        record = load_artifact(project_root, job_id, stage)
        status = record.status if record else "pending"
        stages_status[stage] = status
        if status in {"success", "skipped"}:
            completed_count += 1
        elif status == "running":
            current_stage = stage
        elif status == "failed":
            has_failed = True

    progress = round((completed_count / len(STAGE_SEQUENCE)) * 100, 1)
    if has_failed:
        overall_status: JobRunStatus = "failed"
    elif completed_count == len(STAGE_SEQUENCE):
        overall_status = "completed"
    else:
        overall_status = "running"

    if job_id in active_jobs:
        overall_status = "running"

    return JobStatusResponse(
        job_id=job_id,
        status=overall_status,
        progress_pct=progress,
        current_stage=current_stage,
        stages=stages_status,
    )


def create_app(
    *,
    project_root: Path | None = None,
    data_root: Path | None = None,
    orchestrator: Orchestrator | None = None,
    create_task_fn: CreateTaskFn | None = None,
) -> FastAPI:
    resolved_project_root, resolved_data_root, work_dir = resolve_runtime_roots(
        project_root=project_root,
        data_root=data_root,
    )
    os.environ["BEATBUDDY_WORK_DIR"] = str(work_dir)

    app = FastAPI(title=APP_TITLE, version=APP_VERSION)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.project_root = resolved_project_root
    app.state.data_root = resolved_data_root
    app.state.work_dir = work_dir
    app.state.orchestrator = orchestrator or Orchestrator(project_root=resolved_project_root)
    app.state.active_jobs: dict[str, asyncio.Task[None]] = {}
    app.state.create_task_fn = create_task_fn or asyncio.create_task
    app.mount("/artifacts", StaticFiles(directory=str(work_dir)), name="artifacts")

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        logging.exception(
            "Unhandled BeatBuddy API error",
            extra={"path": request.url.path},
            exc_info=exc,
        )
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    async def run_pipeline_task(job: SongJob) -> None:
        try:
            await app.state.orchestrator.run_job_async(job)
        except Exception:
            logging.exception("BeatBuddy job failed", extra={"job_id": job.id})
        finally:
            app.state.active_jobs.pop(job.id, None)

    @app.get("/health", response_model=HealthResponse)
    async def health_check() -> HealthResponse:
        return HealthResponse(status="online", version=APP_VERSION)

    @app.post("/jobs", response_model=CreateJobResponse)
    async def create_job(
        file: UploadFile = UPLOAD_FILE,
        target_bpm: float | None = None,
        drumset_preset: str = "Standard",
        export_mode: ExportMode = "multi-part",
        opb: bool | None = None,
        humanize: bool = True,
        humanize_strength: float = 0.5,
        openai_enabled: bool = True,
    ) -> CreateJobResponse:
        uploads_dir = ensure_dir(app.state.data_root / "uploads")
        filename = Path(file.filename or "upload.bin").name
        input_path = uploads_dir / filename
        input_path.write_bytes(await file.read())

        resolved_export_mode: ExportMode = "opb" if opb else export_mode
        job = app.state.orchestrator.create_job(
            input_path=input_path,
            job_id=build_job_id(filename),
            target_bpm=target_bpm,
            drumset_preset=drumset_preset,
            export_mode=resolved_export_mode,
            humanize=humanize,
            humanize_strength=humanize_strength,
            openai_enabled=openai_enabled,
        )
        task = app.state.create_task_fn(run_pipeline_task(job))
        app.state.active_jobs[job.id] = task
        return CreateJobResponse(job_id=job.id)

    @app.get("/jobs", response_model=list[JobSummary])
    async def list_jobs() -> list[JobSummary]:
        work_dir = resolve_work_dir(app.state.project_root)
        if not work_dir.exists():
            return []

        summaries: list[JobSummary] = []
        for path in sorted(work_dir.iterdir(), key=lambda item: item.stat().st_mtime, reverse=True):
            if not path.is_dir() or not (path / "song_job.json").exists():
                continue

            try:
                job = load_job(app.state.project_root, path.name)
            except Exception:
                continue

            summaries.append(
                JobSummary(
                    id=job.id,
                    created_at=job.created_at,
                    input=Path(job.input_path).name,
                )
            )

        return summaries[:20]

    @app.get("/jobs/{job_id}", response_model=JobStatusResponse)
    async def get_job_status(job_id: str) -> JobStatusResponse:
        try:
            load_job(app.state.project_root, job_id)
        except Exception as err:
            raise HTTPException(status_code=404, detail="Job not found") from err

        return build_job_status_response(app.state.project_root, app.state.active_jobs, job_id)

    @app.websocket("/jobs/{job_id}/logs")
    async def websocket_logs(websocket: WebSocket, job_id: str) -> None:
        await websocket.accept()
        try:
            load_job(app.state.project_root, job_id)
        except Exception:
            if job_id not in app.state.active_jobs:
                await websocket.send_text("Error: Job not found")
                await websocket.close()
                return

        log_file = resolve_work_dir(app.state.project_root) / job_id / f"{job_id}.log"
        last_size = 0

        try:
            if log_file.exists():
                initial_logs = await asyncio.to_thread(log_file.read_text, encoding="utf-8")
                for line in initial_logs.splitlines():
                    await websocket.send_text(line)
                last_size = log_file.stat().st_size

            while True:
                if not log_file.exists():
                    await asyncio.sleep(0.5)
                    continue

                current_size = log_file.stat().st_size
                if current_size > last_size:

                    def read_chunk(path: Path, start: int) -> str:
                        with path.open("r", encoding="utf-8") as handle:
                            handle.seek(start)
                            return handle.read()

                    chunk = await asyncio.to_thread(read_chunk, log_file, last_size)
                    for line in chunk.splitlines():
                        if line.strip():
                            await websocket.send_text(line.strip())
                    last_size = current_size

                await asyncio.sleep(0.5)
        except WebSocketDisconnect:
            return
        except Exception as err:
            await websocket.send_text(f"Error: {err}")
            await websocket.close()

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
