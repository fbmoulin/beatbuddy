from __future__ import annotations

import asyncio

from beatbuddy.agents.base import StageContext
from beatbuddy.midi import quantize_midi_file
from beatbuddy.models import ArtifactRecord, SongJob, utc_now_iso
from beatbuddy.store import load_artifact, write_json


class MidiQuantizerAgent:
    name = "midi_quantizer"

    async def run(self, job: SongJob, context: StageContext) -> ArtifactRecord:
        input_midi = context.midi_dir / "drums_raw.mid"
        output_midi = context.midi_dir / "drums_type0_q.mid"
        context.logger.info("Starting MIDI quantization", extra={"stage": self.name})
        # Load onsets for adaptive humanization
        ingest_record = load_artifact(context.project_root, job.id, "source_separation")
        audio_onsets = ingest_record.metrics.get("onsets", []) if ingest_record else []

        metrics = await asyncio.to_thread(
            quantize_midi_file,
            input_midi,
            output_midi,
            job.target_bpm,
            humanize=job.humanize,
            humanize_strength=job.humanize_strength,
            adaptive_onsets=audio_onsets,
        )
        stats_path = context.artifacts_dir / "quantization_stats.json"
        write_json(stats_path, metrics)
        return ArtifactRecord(
            stage=self.name,
            status="success",
            input_paths=[str(input_midi)],
            output_paths=[str(output_midi), str(stats_path)],
            metrics=metrics,
            started_at=utc_now_iso(),
        )
