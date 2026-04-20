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


async def extract_onsets(audio_path: Path) -> tuple[list[float], list[str]]:
    warnings: list[str] = []
    try:
        import librosa
    except ImportError:
        warnings.append("librosa is not installed; onset extraction skipped.")
        return [], warnings

    def _extract() -> list[float]:
        y, sr = librosa.load(str(audio_path), mono=True)
        # Use onset_detect to find peaks in the drum track
        onset_frames = librosa.onset.onset_detect(
            y=y,
            sr=sr,
            wait=1,
            pre_avg=1,
            post_avg=1,
            pre_max=1,
            post_max=1,
        )
        onset_times = librosa.frames_to_time(onset_frames, sr=sr)
        return [float(t) for t in onset_times]

    try:
        times = await asyncio.to_thread(_extract)
        return times, warnings
    except Exception as err:
        warnings.append(f"Onset extraction failed: {err}")
        return [], warnings
