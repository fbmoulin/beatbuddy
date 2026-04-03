from __future__ import annotations

import asyncio
import wave
from pathlib import Path

from beatbuddy.agents.base import StageContext
from beatbuddy.analysis import detect_bpm
from beatbuddy.exceptions import StageExecutionError
from beatbuddy.models import ArtifactRecord, SongJob, utc_now_iso
from beatbuddy.openai_integration import OpenAIAdvisor
from beatbuddy.reference import recommend_drumsets_for_label, canonicalize_drumset_name
from beatbuddy.store import write_json


class AudioIngestAgent:
    name = "audio_ingest"

    async def run(self, job: SongJob, context: StageContext) -> ArtifactRecord:
        input_path = Path(job.input_path)
        if not input_path.exists():
            raise StageExecutionError(f"Input file not found: {job.input_path}")
        if not input_path.is_file():
            raise StageExecutionError(f"Input path is not a file: {job.input_path}")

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

        # Silence/Volume detection
        vol_cmd = ["ffmpeg", "-i", str(output_wav), "-af", "volumedetect", "-f", "null", "-"]
        vol_res = await context.runner.run(
            vol_cmd, cwd=context.job_root, logger=context.logger, stage=self.name
        )
        if "mean_volume: -inf" in vol_res.stderr or "mean_volume: -91" in vol_res.stderr:
            raise StageExecutionError("Input audio is silent or too quiet to process.")

        frame_rate, duration_seconds = await asyncio.to_thread(self._inspect_wav, output_wav)
        if duration_seconds < 1.0:
            raise StageExecutionError(
                f"Input audio too short ({duration_seconds}s); minimum 1s required."
            )

        bpm, warnings = await detect_bpm(output_wav)
        
        # Heuristic recommendations
        detected_drumset, candidate_drumsets, detected_style = await asyncio.to_thread(
            recommend_drumsets_for_label,
            context.project_root,
            job.input_path,
            job.drumset_preset,
        )

        # AI Enrichment: Predição baseada no filename
        if job.openai_enabled:
            context.logger.info("Enriching metadata via OpenAI", extra={"stage": self.name})
            advisor = OpenAIAdvisor()
            ai_meta = await advisor.predict_ingest_metadata(input_path.name, context.project_root)
            if ai_meta.get("style"):
                detected_style = ai_meta["style"]
            if ai_meta.get("recommended_drumset"):
                detected_drumset = canonicalize_drumset_name(
                    context.project_root, 
                    ai_meta["recommended_drumset"],
                    fallback=detected_drumset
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
