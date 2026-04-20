from __future__ import annotations

import json
from pathlib import Path

from mido import MidiFile

from beatbuddy.exceptions import StageExecutionError


def validate_midi_file(path: Path) -> None:
    """Check if MIDI file is valid and contains at least one note."""
    if not path.exists():
        raise StageExecutionError(f"MIDI file missing: {path}")
    try:
        mid = MidiFile(str(path))
        has_notes = False
        for track in mid.tracks:
            for msg in track:
                if msg.type == "note_on":
                    has_notes = True
                    break
            if has_notes:
                break
        if not has_notes:
            raise StageExecutionError(f"MIDI file contains no notes: {path}")
    except Exception as err:
        raise StageExecutionError(f"Invalid MIDI file: {err}") from err


def validate_json_file(path: Path) -> None:
    """Check if JSON file is valid and non-empty."""
    if not path.exists():
        raise StageExecutionError(f"JSON file missing: {path}")
    try:
        content = path.read_text(encoding="utf-8")
        if not content.strip():
            raise StageExecutionError(f"JSON file is empty: {path}")
        json.loads(content)
    except Exception as err:
        raise StageExecutionError(f"Invalid JSON file: {err}") from err
