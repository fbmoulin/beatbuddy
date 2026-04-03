from __future__ import annotations

from pathlib import Path


def detect_bpm(audio_path: Path) -> tuple[float | None, list[str]]:
    warnings: list[str] = []
    try:
        import librosa
    except ImportError:
        warnings.append("librosa is not installed; BPM analysis skipped.")
        return None, warnings

    y, sr = librosa.load(audio_path, mono=True)
    tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
    return float(tempo), warnings
