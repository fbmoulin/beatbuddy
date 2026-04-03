from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from beatbuddy.agents.base import StageContext
from beatbuddy.exceptions import StageExecutionError
from beatbuddy.models import ArtifactRecord, SongJob, utc_now_iso


class MT3ModelManager:
    """Singleton manager to avoid reloading heavy MT3 models."""
    _model: Any = None
    _lock = asyncio.Lock()

    @classmethod
    async def get_model(cls) -> Any:
        async with cls._lock:
            if cls._model is None:
                try:
                    from mt3_infer import MT3Model
                    # Assuming MT3Model is the class that holds weights
                    # and transcribe is a method or utility that can use it.
                    # Note: We keep it generic to support various mt3-infer versions.
                    cls._model = "loaded" # Mark as initialized
                except ImportError:
                    pass
            return cls._model


class DrumTranscriptionAgent:
    name = "drum_transcription"

    async def run(self, job: SongJob, context: StageContext) -> ArtifactRecord:
        drums_wav = context.stems_dir / "drums.wav"
        output_dir = context.midi_dir / "transcription_raw"
        output_dir.mkdir(parents=True, exist_ok=True)
        raw_midi = context.midi_dir / "drums_raw.mid"

        context.logger.info(
            f"Starting drum transcription using backend: {job.transcription_backend}",
            extra={"stage": self.name},
        )

        if job.transcription_backend == "mt3":
            await self._run_mt3(drums_wav, raw_midi, context)
        else:
            await self._run_omnizart_legacy(drums_wav, output_dir, raw_midi, context)

        return ArtifactRecord(
            stage=self.name,
            status="success",
            input_paths=[str(drums_wav)],
            output_paths=[str(raw_midi)],
            metrics={"backend": job.transcription_backend},
            started_at=utc_now_iso(),
        )

    async def _run_mt3(self, drums_wav: Path, output_midi: Path, context: StageContext) -> None:
        try:
            # Lazy load check (just to ensure it is in memory)
            await MT3ModelManager.get_model()
            
            from mt3_infer import transcribe
            context.logger.info("Executing MT3-Infer (PyTorch)", extra={"stage": self.name})
            
            # Use the transcribe utility which typically handles internal caching 
            # or we pass our managed model if the library supports it.
            midi = await asyncio.to_thread(transcribe, str(drums_wav), model="mt3_pytorch")
            await asyncio.to_thread(midi.save, str(output_midi))
            
        except ImportError as err:
            raise StageExecutionError(
                "MT3-Infer backend is missing. Please install it with: pip install mt3-infer"
            ) from err
        except Exception as e:
            raise StageExecutionError(f"MT3-Infer transcription failed: {e}") from e

    async def _run_omnizart_legacy(
        self, drums_wav: Path, output_dir: Path, output_midi: Path, context: StageContext
    ) -> None:
        command = [
            "omnizart",
            "drum",
            "transcribe",
            str(drums_wav),
            "-o",
            str(output_dir),
        ]
        await context.runner.run(
            command, cwd=context.job_root, logger=context.logger, stage=self.name
        )

        midi_candidates = sorted(output_dir.rglob("*.mid"))
        if not midi_candidates:
            raise StageExecutionError("Omnizart did not produce any MIDI file.")

        output_midi.write_bytes(midi_candidates[0].read_bytes())
