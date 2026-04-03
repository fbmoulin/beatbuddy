from __future__ import annotations

from pathlib import Path


GENRE_TO_DRUMSET = {
    "metal": "Metal",
    "hard-rock": "Rock 1",
    "rock": "Rock 1",
    "punk": "Rock 1",
    "blues": "Blues",
    "jazz": "Jazz",
    "latin": "Latin",
    "funk": "Funk",
}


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


def infer_drumset_preset(source_label: str, fallback: str = "GM Standard") -> str:
    normalized = source_label.lower().replace("_", "-").replace(" ", "-")
    for keyword, drumset in GENRE_TO_DRUMSET.items():
        if keyword in normalized:
            return drumset
    return fallback
