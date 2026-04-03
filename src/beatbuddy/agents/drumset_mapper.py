from __future__ import annotations

import asyncio

from beatbuddy.agents.base import StageContext
from beatbuddy.midi import remap_to_minimal_gm
from beatbuddy.models import ArtifactRecord, SongJob, utc_now_iso
from beatbuddy.reference import canonicalize_drumset_name
from beatbuddy.store import read_json


class DrumsetMapperAgent:
    name = "drumset_mapper"

    async def run(self, job: SongJob, context: StageContext) -> ArtifactRecord:
        input_midi = context.midi_dir / "drums_type0_q.mid"
        output_midi = context.midi_dir / "drums_gm.mid"
        source_analysis_path = context.artifacts_dir / "source_analysis.json"
        target_drumset = canonicalize_drumset_name(
            context.project_root,
            job.drumset_preset,
            fallback=job.drumset_preset,
        )
        if source_analysis_path.exists() and not job.drumset_locked:
            source_analysis = read_json(source_analysis_path)
            target_drumset = canonicalize_drumset_name(
                context.project_root,
                source_analysis.get("detected_drumset"),
                fallback=target_drumset,
            )
        context.logger.info("Starting drumset remap", extra={"stage": self.name})
        metrics = await asyncio.to_thread(remap_to_minimal_gm, input_midi, output_midi)
        metrics["target_drumset_preset"] = target_drumset
        warnings: list[str] = []
        total_events = metrics.get("remapped_events", 0) + metrics.get("dropped_events", 0)
        if total_events > 0:
            drop_pct = metrics.get("dropped_events", 0) / total_events * 100
            if drop_pct > 10:
                warnings.append(
                    f"{drop_pct:.1f}% of MIDI note events were dropped during GM remapping."
                )
        return ArtifactRecord(
            stage=self.name,
            status="success",
            input_paths=[str(input_midi)],
            output_paths=[str(output_midi)],
            metrics=metrics,
            warnings=warnings,
            started_at=utc_now_iso(),
        )
