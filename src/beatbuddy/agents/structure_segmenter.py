from __future__ import annotations

import asyncio

from mido import MidiFile

from beatbuddy.agents.base import StageContext
from beatbuddy.midi import bar_note_counts, total_bars
from beatbuddy.models import ArtifactRecord, SectionArtifact, SongJob, utc_now_iso
from beatbuddy.reference import segmenter_profile_for_style
from beatbuddy.store import read_json, write_json


class StructureSegmenterAgent:
    name = "structure_segmenter"

    async def run(self, job: SongJob, context: StageContext) -> ArtifactRecord:
        midi_path = context.midi_dir / "drums_gm.mid"
        context.logger.info("Starting structure segmentation", extra={"stage": self.name})
        mid = await asyncio.to_thread(MidiFile, str(midi_path))
        bars = await asyncio.to_thread(total_bars, mid)
        counts = await asyncio.to_thread(bar_note_counts, mid)
        source_analysis = read_json(context.artifacts_dir / "source_analysis.json")
        detected_style = source_analysis.get("detected_style")
        profile = segmenter_profile_for_style(detected_style)
        split_bar, warnings = self._find_split_bar(
            counts,
            min_split_bars=int(profile["min_split_bars"]),
        )
        fill_bar, transition_bar, density_warnings = self._detect_fill_bars(
            counts,
            fill_ratio_threshold=float(profile["fill_ratio_threshold"]),
        )
        warnings.extend(density_warnings)
        plan = self._build_plan(bars, split_bar, fill_bar, transition_bar)

        plan_path = context.artifacts_dir / "sections_plan.json"
        write_json(
            plan_path,
            {
                "total_bars": bars,
                "bar_note_counts": counts,
                "detected_style": detected_style,
                "segmenter_profile": profile,
                "recommended_categories": profile["category_candidates"],
                "warnings": warnings,
                "sections": [section.model_dump() for section in plan],
            },
        )
        return ArtifactRecord(
            stage=self.name,
            status="success",
            input_paths=[str(midi_path)],
            output_paths=[str(plan_path)],
            metrics={
                "total_bars": bars,
                "split_bar": split_bar or 0,
                "fill_bar": fill_bar,
                "transition_bar": transition_bar,
                "detected_style": detected_style,
                "segmenter_profile": profile["profile_name"],
            },
            warnings=warnings,
            started_at=utc_now_iso(),
        )

    def _find_split_bar(
        self,
        counts: list[int],
        min_split_bars: int = 8,
    ) -> tuple[int | None, list[str]]:
        warnings: list[str] = []
        if len(counts) < min_split_bars:
            warnings.append("Not enough bars for confident part B detection; duplicating part A.")
            return None, warnings

        best_score = 0
        best_bar: int | None = None
        for idx in range(3, len(counts) - 2):
            left = counts[max(0, idx - 2) : idx]
            right = counts[idx : min(len(counts), idx + 2)]
            score = abs(sum(left) - sum(right))
            if score > best_score:
                best_score = score
                best_bar = idx + 1

        if best_score < 4:
            warnings.append("Structural split confidence was low; duplicating part A.")
            return None, warnings
        return best_bar, warnings

    def _detect_fill_bars(
        self,
        counts: list[int],
        fill_ratio_threshold: float = 1.3,
    ) -> tuple[int, int, list[str]]:
        warnings: list[str] = []
        if not counts:
            return 1, 1, ["No rhythmic density information was available."]

        if len(counts) < 4:
            fallback = max(1, len(counts) - 1)
            warnings.append("Not enough bars for fill detection; using fallback last core bar.")
            return fallback, fallback, warnings

        best_fill_bar = 1
        best_ratio = 1.0
        for idx in range(3, len(counts)):
            previous_window = counts[max(0, idx - 3) : idx]
            baseline = sum(previous_window) / max(1, len(previous_window))
            current = counts[idx]
            ratio = (current / baseline) if baseline else 0.0
            if ratio > best_ratio:
                best_ratio = ratio
                best_fill_bar = idx + 1

        if best_ratio < fill_ratio_threshold:
            warnings.append(
                "No bar exceeded the fill density threshold; using fallback fill placement."
            )
            fallback = max(2, len(counts) - 1)
            return fallback, fallback, warnings
        return best_fill_bar, max(best_fill_bar, len(counts) - 1), warnings

    def _build_plan(
        self,
        total_bar_count: int,
        split_bar: int | None,
        fill_bar: int,
        transition_bar: int,
    ) -> list[SectionArtifact]:
        intro_bar = 1
        outro_bar = max(1, total_bar_count)
        core_start = min(2, outro_bar)
        core_end = max(core_start, outro_bar - 1)

        if split_bar is None or split_bar >= core_end:
            part_a_start = core_start
            part_a_end = max(part_a_start, core_end - 1)
            part_b_start = part_a_start
            part_b_end = part_a_end
            fill_bar = max(part_a_start, min(fill_bar, core_end))
            transition_bar = max(fill_bar, min(transition_bar, core_end))
        else:
            part_a_start = core_start
            part_a_end = max(part_a_start, split_bar - 2)
            fill_bar = max(part_a_end + 1, min(fill_bar, split_bar - 1))
            part_b_start = split_bar
            part_b_end = max(part_b_start, core_end - 1)
            transition_bar = max(part_b_start, min(transition_bar, core_end))

        sections = [
            SectionArtifact(
                name="intro",
                start_bar=intro_bar,
                end_bar=intro_bar,
                beatbuddy_role="intro",
            ),
            SectionArtifact(
                name="part_a_main",
                start_bar=part_a_start,
                end_bar=part_a_end,
                beatbuddy_role="main_beat",
            ),
            SectionArtifact(
                name="part_a_fill",
                start_bar=fill_bar,
                end_bar=fill_bar,
                beatbuddy_role="fill",
            ),
            SectionArtifact(
                name="part_b_main",
                start_bar=part_b_start,
                end_bar=part_b_end,
                beatbuddy_role="main_beat",
            ),
            SectionArtifact(
                name="part_b_transition",
                start_bar=transition_bar,
                end_bar=transition_bar,
                beatbuddy_role="transition_fill",
            ),
            SectionArtifact(
                name="outro",
                start_bar=outro_bar,
                end_bar=outro_bar,
                beatbuddy_role="outro",
            ),
        ]
        return sections
