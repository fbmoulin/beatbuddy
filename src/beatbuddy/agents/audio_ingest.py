from __future__ import annotations

import wave

from beatbuddy.analysis import detect_bpm, infer_drumset_preset
from beatbuddy.agents.base import StageContext
from beatbuddy.models import ArtifactRecord, SongJob, utc_now_iso
from beatbuddy.store import write_json


class AudioIngestAgent:
    name = "audio_ingest"

    def run(self, job: SongJob, context: StageContext) -> ArtifactRecord:
        output_wav = context.job_root / "input.wav"
        command = [
            "ffmpeg",
            "-y",
            "-i",
            job.input_path,
            "-ac",
            "1",
            "-ar",
            "44100",
            "-sample_fmt",
            "s16",
            str(output_wav),
        ]
        context.runner.run(command, cwd=context.job_root)

        with wave.open(str(output_wav), "rb") as handle:
            frame_rate = handle.getframerate()
            frames = handle.getnframes()
            duration_seconds = round(frames / float(frame_rate), 3)
        bpm, warnings = detect_bpm(output_wav)
        detected_drumset = infer_drumset_preset(job.input_path, fallback=job.drumset_preset)
        analysis = {
            "duration_seconds": duration_seconds,
            "sample_rate": frame_rate,
            "detected_bpm": round(bpm, 3) if bpm else None,
            "detected_drumset": detected_drumset,
            "warnings": warnings,
        }
        write_json(context.artifacts_dir / "source_analysis.json", analysis)

        return ArtifactRecord(
            stage=self.name,
            status="success",
            input_paths=[job.input_path],
            output_paths=[str(output_wav)],
            metrics=analysis,
            warnings=warnings,
            started_at=utc_now_iso(),
        )
