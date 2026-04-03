from __future__ import annotations

import asyncio
from pathlib import Path


async def detect_bpm(audio_path: Path) -> tuple[float | None, list[str]]:
    warnings: list[str] = []
    try:
        import librosa
    except ImportError:
        warnings.append("librosa is not installed; BPM analysis skipped.")
        return None, warnings

    def _analyze() -> float:
        y, sr = librosa.load(str(audio_path), mono=True)
        tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
        return float(tempo)

    try:
        tempo = await asyncio.to_thread(_analyze)
        return tempo, warnings
    except Exception as err:
        warnings.append(f"BPM analysis failed: {err}")
        return None, warnings
