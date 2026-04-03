import wave
from pathlib import Path

from mido import Message, MidiFile, MidiTrack

from beatbuddy.models import CommandResult
from beatbuddy.orchestrator import Orchestrator


def write_wav(path: Path, seconds: float = 1.0) -> None:
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(44100)
        handle.writeframes(b"\x00\x00" * int(44100 * seconds))


def write_midi(path: Path) -> None:
    midi = MidiFile(type=0, ticks_per_beat=480)
    track = MidiTrack()
    midi.tracks.append(track)
    track.append(Message("note_on", note=36, velocity=80, time=120, channel=0))
    track.append(Message("note_off", note=36, velocity=0, time=120, channel=0))
    track.append(Message("note_on", note=42, velocity=75, time=120, channel=0))
    track.append(Message("note_off", note=42, velocity=0, time=120, channel=0))
    midi.save(path)


class FakeRunner:
    def __init__(self) -> None:
        self.ffmpeg_calls = 0

    async def run(
        self,
        command: list[str],
        cwd: Path | None = None,
        logger=None,
        stage: str | None = None,
    ) -> CommandResult:
        cwd = cwd or Path.cwd()
        joined = " ".join(command)
        if command[0] == "ffmpeg":
            self.ffmpeg_calls += 1
            write_wav(Path(command[-1]))
        elif "demucs.separate" in joined:
            target = cwd / "stems" / "htdemucs" / "input" / "drums.wav"
            target.parent.mkdir(parents=True, exist_ok=True)
            write_wav(target)
        elif command[0] == "omnizart":
            output_dir = Path(command[-1])
            output_dir.mkdir(parents=True, exist_ok=True)
            write_midi(output_dir / "result.mid")
        return CommandResult(command=command, returncode=0, stdout="", stderr="")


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
    assert runner.ffmpeg_calls == 2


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
