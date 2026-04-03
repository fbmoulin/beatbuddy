from __future__ import annotations

import asyncio
import wave

from beatbuddy.agents.base import StageContext
from beatbuddy.analysis import detect_bpm
from beatbuddy.models import ArtifactRecord, SongJob, utc_now_iso
from beatbuddy.reference import recommend_drumsets_for_label
from beatbuddy.store import write_json


class AudioIngestAgent:
    name = "audio_ingest"

    async def run(self, job: SongJob, context: StageContext) -> ArtifactRecord:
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
        context.logger.info("Starting audio ingest", extra={"stage": self.name})
        await context.runner.run(
            command, cwd=context.job_root, logger=context.logger, stage=self.name
        )

        frame_rate, duration_seconds = await asyncio.to_thread(self._inspect_wav, output_wav)
        bpm, warnings = await asyncio.to_thread(detect_bpm, output_wav)
        detected_drumset, candidate_drumsets, detected_style = await asyncio.to_thread(
            recommend_drumsets_for_label,
            context.project_root,
            job.input_path,
            job.drumset_preset,
        )
        analysis = {
            "duration_seconds": duration_seconds,
            "sample_rate": frame_rate,
            "detected_bpm": round(bpm, 3) if bpm else None,
            "detected_drumset": detected_drumset,
            "candidate_drumsets": candidate_drumsets,
            "detected_style": detected_style,
            "warnings": warnings,
        }
        analysis_path = context.artifacts_dir / "source_analysis.json"
        write_json(analysis_path, analysis)

        return ArtifactRecord(
            stage=self.name,
            status="success",
            input_paths=[job.input_path],
            output_paths=[str(output_wav), str(analysis_path)],
            metrics=analysis,
            warnings=warnings,
            started_at=utc_now_iso(),
        )

    def _inspect_wav(self, output_wav: str) -> tuple[int, float]:
        with wave.open(str(output_wav), "rb") as handle:
            frame_rate = handle.getframerate()
            frames = handle.getnframes()
            duration_seconds = round(frames / float(frame_rate), 3)
        return frame_rate, duration_seconds
