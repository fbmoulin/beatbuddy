from __future__ import annotations

from beatbuddy.agents.base import StageContext
from beatbuddy.exceptions import StageExecutionError
from beatbuddy.models import ArtifactRecord, SongJob, utc_now_iso


class DrumTranscriptionAgent:
    name = "drum_transcription"

    async def run(self, job: SongJob, context: StageContext) -> ArtifactRecord:
        drums_wav = context.stems_dir / "drums.wav"
        output_dir = context.midi_dir / "omnizart_raw"
        output_dir.mkdir(parents=True, exist_ok=True)
        command = [
            "omnizart",
            "drum",
            "transcribe",
            str(drums_wav),
            "-o",
            str(output_dir),
        ]
        context.logger.info("Starting drum transcription", extra={"stage": self.name})
        await context.runner.run(
            command, cwd=context.job_root, logger=context.logger, stage=self.name
        )

        midi_candidates = sorted(output_dir.rglob("*.mid"))
        if not midi_candidates:
            raise StageExecutionError("Omnizart did not produce any MIDI file.")

        raw_midi = context.midi_dir / "drums_raw.mid"
        raw_midi.write_bytes(midi_candidates[0].read_bytes())

        return ArtifactRecord(
            stage=self.name,
            status="success",
            input_paths=[str(drums_wav)],
            output_paths=[str(raw_midi)],
            metrics={"backend": job.transcription_backend},
            started_at=utc_now_iso(),
        )
