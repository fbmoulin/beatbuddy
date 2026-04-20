from __future__ import annotations

import asyncio
from pathlib import Path

from mido import MidiFile

from beatbuddy.agents.base import StageContext
from beatbuddy.midi import remap_to_minimal_gm
from beatbuddy.models import ArtifactRecord, SongJob, utc_now_iso
from beatbuddy.openai_integration import OpenAIAdvisor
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
        detected_style = "default"
        if source_analysis_path.exists():
            source_analysis = read_json(source_analysis_path)
            detected_style = source_analysis.get("detected_style", "default")
            if not job.drumset_locked:
                target_drumset = canonicalize_drumset_name(
                    context.project_root,
                    source_analysis.get("detected_drumset"),
                    fallback=target_drumset,
                )

        context.logger.info("Starting intelligent drumset remap", extra={"stage": self.name})

        # Smart Remapping logic
        smart_map: dict[int, int] = {}
        if job.openai_enabled:
            dist = await asyncio.to_thread(self._analyze_distribution, input_midi)
            context.logger.info(
                "Requesting AI smart mapping suggestion",
                extra={"stage": self.name},
            )
            advisor = OpenAIAdvisor()
            smart_map = await advisor.suggest_smart_mapping(dist, detected_style)

        # Apply remapping (using the smart map if available)
        metrics = await asyncio.to_thread(
            remap_to_minimal_gm,
            input_midi,
            output_midi,
            custom_map=smart_map,
        )

        metrics["target_drumset_preset"] = target_drumset
        metrics["ai_smart_mapping_used"] = bool(smart_map)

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

    def _analyze_distribution(self, midi_path: Path) -> dict[int, int]:
        """Count MIDI note occurrences."""
        try:
            mid = MidiFile(str(midi_path))
            counts = {}
            for track in mid.tracks:
                for msg in track:
                    if msg.type == "note_on" and msg.velocity > 0:
                        counts[msg.note] = counts.get(msg.note, 0) + 1
            return counts
        except Exception:
            return {}
