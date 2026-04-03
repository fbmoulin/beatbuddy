from __future__ import annotations
import sys

import wave
from pathlib import Path

from mido import Message, MidiFile, MidiTrack

from beatbuddy.models import CommandResult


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
        timeout: float | None = None,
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

import pytest
from unittest.mock import MagicMock


@pytest.fixture(autouse=True)
def mock_mt3_infer(monkeypatch):
    mock_mt3 = MagicMock()
    
    def fake_transcribe(audio_path, model=None):
        # Determine where to save based on context or common naming
        # But here the agent calls transcribe and then midi.save(output_midi)
        mock_midi = MagicMock()
        def save_midi(path):
            write_midi(Path(path))
        mock_midi.save.side_effect = save_midi
        return mock_midi

    mock_mt3.transcribe.side_effect = fake_transcribe
    monkeypatch.setitem(sys.modules, "mt3_infer", mock_mt3)
    return mock_mt3

