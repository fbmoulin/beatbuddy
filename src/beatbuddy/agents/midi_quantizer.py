from __future__ import annotations

from pathlib import Path

from beatbuddy.agents.base import StageContext
from beatbuddy.midi import quantize_midi_file
from beatbuddy.models import ArtifactRecord, SongJob, utc_now_iso
from beatbuddy.store import write_json


class MidiQuantizerAgent:
    name = "midi_quantizer"

    def run(self, job: SongJob, context: StageContext) -> ArtifactRecord:
        input_midi = context.midi_dir / "drums_raw.mid"
        output_midi = context.midi_dir / "drums_type0_q.mid"
        metrics = quantize_midi_file(input_midi, output_midi, bpm=job.target_bpm)
        write_json(context.artifacts_dir / "quantization_stats.json", metrics)
        return ArtifactRecord(
            stage=self.name,
            status="success",
            input_paths=[str(input_midi)],
            output_paths=[str(output_midi)],
            metrics=metrics,
            started_at=utc_now_iso(),
        )
