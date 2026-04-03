from __future__ import annotations

from pathlib import Path

from beatbuddy.agents.base import StageContext
from beatbuddy.exceptions import StageExecutionError
from beatbuddy.models import ArtifactRecord, SongJob, utc_now_iso


class SourceSeparationAgent:
    name = "source_separation"

    async def run(self, job: SongJob, context: StageContext) -> ArtifactRecord:
        input_wav = context.job_root / "input.wav"
        if job.source_separator == "spleeter":
            command = [
                "spleeter",
                "separate",
                "-p",
                "spleeter:4stems",
                "-o",
                str(context.stems_dir),
                str(input_wav),
            ]
        else:
            command = [
                "python",
                "-m",
                "demucs.separate",
                "-n",
                "htdemucs",
                "-o",
                str(context.stems_dir),
                str(input_wav),
            ]

        context.logger.info("Starting source separation", extra={"stage": self.name})
        await context.runner.run(
            command, cwd=context.job_root, logger=context.logger, stage=self.name
        )
        drums_path = self._find_drums_stem(context.stems_dir)
        if drums_path is None:
            raise StageExecutionError("Source separation completed but drums.wav was not found.")

        canonical_path = context.stems_dir / "drums.wav"
        if drums_path != canonical_path:
            canonical_path.write_bytes(drums_path.read_bytes())

        return ArtifactRecord(
            stage=self.name,
            status="success",
            input_paths=[str(input_wav)],
            output_paths=[str(canonical_path)],
            metrics={"backend": job.source_separator},
            started_at=utc_now_iso(),
        )

    def _find_drums_stem(self, stems_dir: Path) -> Path | None:
        for candidate in stems_dir.rglob("drums.wav"):
            return candidate
        return None
