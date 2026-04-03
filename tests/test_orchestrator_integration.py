from __future__ import annotations

from pathlib import Path

from beatbuddy.orchestrator import Orchestrator
from conftest import FakeRunner, write_wav


def test_full_pipeline_runs_with_fake_backends(tmp_path: Path) -> None:
    input_wav = tmp_path / "song.wav"
    write_wav(input_wav)
    orchestrator = Orchestrator(project_root=tmp_path, runner=FakeRunner())
    job = orchestrator.create_job(input_wav)

    records = orchestrator.run_job(job)

    assert [record.stage for record in records] == [
        "audio_ingest",
        "source_separation",
        "drum_transcription",
        "midi_quantizer",
        "drumset_mapper",
        "structure_segmenter",
        "openai_advisor",
        "bb_export_assistant",
        "evaluator",
    ]
    assert records[6].status == "skipped"
    assert (Path(job.output_dir) / "export_manifest.json").exists()
    assert (Path(job.output_dir) / "evaluation_report.json").exists()
    assert (Path(job.output_dir) / "logs" / "pipeline.log").exists()


def test_orchestrator_expands_dependencies_for_late_stage(tmp_path: Path) -> None:
    input_wav = tmp_path / "song.wav"
    write_wav(input_wav)
    orchestrator = Orchestrator(project_root=tmp_path, runner=FakeRunner())
    job = orchestrator.create_job(input_wav)

    records = orchestrator.run_job(job, stages=["bb_export_assistant"])

    assert [record.stage for record in records] == [
        "audio_ingest",
        "source_separation",
        "drum_transcription",
        "midi_quantizer",
        "drumset_mapper",
        "structure_segmenter",
        "bb_export_assistant",
    ]
    assert (Path(job.output_dir) / "export_manifest.json").exists()


def test_orchestrator_reruns_audio_ingest_when_source_analysis_is_missing(tmp_path: Path) -> None:
    input_wav = tmp_path / "song.wav"
    write_wav(input_wav)
    runner = FakeRunner()
    orchestrator = Orchestrator(project_root=tmp_path, runner=runner)
    job = orchestrator.create_job(input_wav)

    orchestrator.run_job(job)
    source_analysis = Path(job.output_dir) / "artifacts" / "source_analysis.json"
    source_analysis.unlink()

    record = orchestrator.run_stage(job, "structure_segmenter")

    assert record.status in {"success", "skipped"}
    assert source_analysis.exists()
    assert runner.ffmpeg_calls == 4


def test_run_job_logs_start_and_end(tmp_path: Path) -> None:
    input_wav = tmp_path / "song.wav"
    write_wav(input_wav)
    orchestrator = Orchestrator(project_root=tmp_path, runner=FakeRunner())
    job = orchestrator.create_job(input_wav)
    orchestrator.run_job(job)
    log_path = Path(job.output_dir) / "logs" / "pipeline.log"
    log_text = log_path.read_text(encoding="utf-8")
    assert "Job started" in log_text
    assert "Job completed" in log_text


def test_orchestrator_reruns_midi_quantizer_when_stats_sidecar_is_missing(tmp_path: Path) -> None:
    input_wav = tmp_path / "song.wav"
    write_wav(input_wav)
    orchestrator = Orchestrator(project_root=tmp_path, runner=FakeRunner())
    job = orchestrator.create_job(input_wav)

    orchestrator.run_job(job)
    stats_path = Path(job.output_dir) / "artifacts" / "quantization_stats.json"
    stats_path.unlink()

    record = orchestrator.run_stage(job, "evaluator")

    assert record.status in {"success", "skipped"}
    assert stats_path.exists()
