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
    def run(self, command: list[str], cwd: Path | None = None) -> CommandResult:
        cwd = cwd or Path.cwd()
        joined = " ".join(command)
        if command[0] == "ffmpeg":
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
        "bb_export_assistant",
        "evaluator",
    ]
    assert (Path(job.output_dir) / "export_manifest.json").exists()
    assert (Path(job.output_dir) / "evaluation_report.json").exists()
