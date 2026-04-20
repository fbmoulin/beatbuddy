from __future__ import annotations

import threading
import time
from pathlib import Path

from fastapi.testclient import TestClient

from beatbuddy.api.main import create_app
from beatbuddy.models import ArtifactRecord, SongJob
from beatbuddy.store import WORK_DIR_ENV, ensure_dir, write_model


class DummyTask:
    def cancel(self) -> None:
        return


def noop_create_task(coro):
    coro.close()
    return DummyTask()


class StubOrchestrator:
    def __init__(self, project_root: Path, work_dir: Path) -> None:
        self.project_root = project_root
        self.work_dir = work_dir
        self.created_jobs: list[SongJob] = []

    def create_job(
        self,
        input_path: Path,
        job_id: str,
        target_bpm: float | None = None,
        drumset_preset: str = "Standard",
        export_mode: str = "multi-part",
        humanize: bool = True,
        humanize_strength: float = 0.5,
        openai_enabled: bool = True,
    ) -> SongJob:
        output_dir = ensure_dir(self.work_dir / job_id)
        job = SongJob(
            id=job_id,
            input_path=str(input_path),
            output_dir=str(output_dir),
            target_bpm=target_bpm,
            drumset_preset=drumset_preset,
            export_mode=export_mode,
            humanize=humanize,
            humanize_strength=humanize_strength,
            openai_enabled=openai_enabled,
        )
        write_model(output_dir / "song_job.json", job)
        self.created_jobs.append(job)
        return job

    async def run_job_async(self, job: SongJob) -> list[object]:
        del job
        return []


class FailingOrchestrator(StubOrchestrator):
    def create_job(
        self,
        input_path: Path,
        job_id: str,
        target_bpm: float | None = None,
        drumset_preset: str = "Standard",
        export_mode: str = "multi-part",
        humanize: bool = True,
        humanize_strength: float = 0.5,
        openai_enabled: bool = True,
    ) -> SongJob:
        del (
            input_path,
            job_id,
            target_bpm,
            drumset_preset,
            export_mode,
            humanize,
            humanize_strength,
            openai_enabled,
        )
        raise RuntimeError("boom")


def make_client(tmp_path: Path, monkeypatch) -> tuple[TestClient, StubOrchestrator, Path]:
    data_root = tmp_path / "runtime"
    work_dir = ensure_dir(data_root / "jobs")
    orchestrator = StubOrchestrator(project_root=tmp_path, work_dir=work_dir)
    monkeypatch.setenv(WORK_DIR_ENV, str(work_dir))
    app = create_app(
        project_root=tmp_path,
        data_root=data_root,
        orchestrator=orchestrator,
        create_task_fn=noop_create_task,
    )
    return TestClient(app), orchestrator, work_dir


def test_health_and_job_lifecycle_endpoints(tmp_path: Path, monkeypatch) -> None:
    client, orchestrator, work_dir = make_client(tmp_path, monkeypatch)

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "online", "version": "3.0.0"}

    response = client.post(
        "/jobs",
        params={"export_mode": "opb", "humanize": "true"},
        files={"file": ("demo.wav", b"fake-audio", "audio/wav")},
    )
    assert response.status_code == 200

    payload = response.json()
    job_id = payload["job_id"]
    assert orchestrator.created_jobs[0].export_mode == "opb"
    assert (work_dir / job_id / "song_job.json").exists()

    jobs = client.get("/jobs")
    assert jobs.status_code == 200
    jobs_payload = jobs.json()
    assert jobs_payload[0]["id"] == job_id
    assert jobs_payload[0]["input"] == "demo.wav"

    status = client.get(f"/jobs/{job_id}")
    assert status.status_code == 200
    status_payload = status.json()
    assert status_payload["job_id"] == job_id
    assert status_payload["status"] == "running"
    assert status_payload["progress_pct"] == 0.0


def test_job_status_reports_completed_and_not_found(tmp_path: Path, monkeypatch) -> None:
    client, orchestrator, work_dir = make_client(tmp_path, monkeypatch)
    job = orchestrator.create_job(
        input_path=work_dir / "sample.wav",
        job_id="sample-job",
        export_mode="multi-part",
    )
    for stage in (
        "audio_ingest",
        "source_separation",
        "drum_transcription",
        "midi_quantizer",
        "drumset_mapper",
        "structure_segmenter",
        "openai_advisor",
        "bb_export_assistant",
        "evaluator",
    ):
        write_model(
            work_dir / job.id / "artifacts" / f"{stage}.json",
            ArtifactRecord(
                stage=stage,
                status="success",
                finished_at=job.created_at,
            ),
        )

    status = client.get(f"/jobs/{job.id}")
    assert status.status_code == 200
    assert status.json()["status"] == "completed"
    assert status.json()["progress_pct"] == 100.0

    missing = client.get("/jobs/missing-job")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Job not found"


def test_create_job_validation_and_internal_error(tmp_path: Path, monkeypatch) -> None:
    client, _, work_dir = make_client(tmp_path, monkeypatch)

    missing_file = client.post("/jobs")
    assert missing_file.status_code == 422

    failing_app = create_app(
        project_root=tmp_path,
        data_root=tmp_path / "runtime-failing",
        orchestrator=FailingOrchestrator(project_root=tmp_path, work_dir=work_dir),
        create_task_fn=noop_create_task,
    )
    failing_client = TestClient(failing_app, raise_server_exceptions=False)

    failed = failing_client.post(
        "/jobs",
        files={"file": ("boom.wav", b"fake-audio", "audio/wav")},
    )
    assert failed.status_code == 500
    assert failed.json() == {"detail": "Internal server error"}


def test_logs_websocket_streams_existing_and_new_lines(tmp_path: Path, monkeypatch) -> None:
    client, orchestrator, work_dir = make_client(tmp_path, monkeypatch)
    job = orchestrator.create_job(
        input_path=work_dir / "stream.wav",
        job_id="stream-job",
    )
    log_file = work_dir / job.id / f"{job.id}.log"
    log_file.write_text("line one\nline two\n", encoding="utf-8")

    def append_log() -> None:
        time.sleep(0.8)
        with log_file.open("a", encoding="utf-8") as handle:
            handle.write("line three\n")

    thread = threading.Thread(target=append_log, daemon=True)
    thread.start()

    with client.websocket_connect(f"/jobs/{job.id}/logs") as websocket:
        assert websocket.receive_text() == "line one"
        assert websocket.receive_text() == "line two"
        assert websocket.receive_text() == "line three"


def test_logs_websocket_reports_missing_job(tmp_path: Path, monkeypatch) -> None:
    client, _, _ = make_client(tmp_path, monkeypatch)

    with client.websocket_connect("/jobs/unknown/logs") as websocket:
        assert websocket.receive_text() == "Error: Job not found"
