from __future__ import annotations

from beatbuddy.agents.base import StageContext
from beatbuddy.midi import remap_to_minimal_gm
from beatbuddy.models import ArtifactRecord, SongJob, utc_now_iso


class DrumsetMapperAgent:
    name = "drumset_mapper"

    def run(self, job: SongJob, context: StageContext) -> ArtifactRecord:
        input_midi = context.midi_dir / "drums_type0_q.mid"
        output_midi = context.midi_dir / "drums_gm.mid"
        metrics = remap_to_minimal_gm(input_midi, output_midi)
        return ArtifactRecord(
            stage=self.name,
            status="success",
            input_paths=[str(input_midi)],
            output_paths=[str(output_midi)],
            metrics=metrics,
            started_at=utc_now_iso(),
        )
