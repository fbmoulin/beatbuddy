from __future__ import annotations

import asyncio
from pathlib import Path

from mido import MidiFile

from beatbuddy.agents.base import StageContext
from beatbuddy.midi import (
    concatenate_midi_files,
    inject_note_at_start,
    midi_duration_seconds,
    slice_midi_by_bars,
    tempo_from_midi,
)
from beatbuddy.models import (
    ArtifactRecord,
    ExportManifest,
    OpenAIArrangementAdvice,
    SectionArtifact,
    SongJob,
    utc_now_iso,
)
from beatbuddy.reference import canonicalize_drumset_name, canonicalize_song_category_name
from beatbuddy.store import load_artifact, read_json, write_model


class BeatBuddyExportAssistantAgent:
    name = "bb_export_assistant"

    async def run(self, job: SongJob, context: StageContext) -> ArtifactRecord:
        source_midi = context.midi_dir / "drums_gm.mid"
        sections_payload = read_json(context.artifacts_dir / "sections_plan.json")
        sections = [SectionArtifact.model_validate(item) for item in sections_payload["sections"]]

        # Pre-load advisor record for semantic labeling
        advisor_record = load_artifact(context.project_root, job.id, "openai_advisor")
        semantic_labels: dict[int, str] = {}
        advice: OpenAIArrangementAdvice | None = None

        if advisor_record and advisor_record.status == "success" and advisor_record.output_paths:
            try:
                advice = OpenAIArrangementAdvice.model_validate_json(
                    Path(advisor_record.output_paths[0]).read_text(encoding="utf-8")
                )
                for range_str, label in advice.semantic_map.items():
                    try:
                        start, end = map(int, range_str.split("-"))
                        for b in range(start, end + 1):
                            semantic_labels[b] = label
                    except Exception:
                        continue
            except Exception:
                pass

        rendered_sections: list[SectionArtifact] = []
        context.logger.info("Starting BeatBuddy export assistant", extra={"stage": self.name})
        for section in sections:
            section_path = context.sections_dir / f"{section.name}.mid"
            await asyncio.to_thread(
                slice_midi_by_bars,
                source_midi,
                section.start_bar,
                section.end_bar,
                section_path,
            )
            # Smart Downbeat: Inject crash if requested by segmenter
            if section.requires_crash:
                context.logger.info(
                    f"Injecting downbeat crash into {section.name}", extra={"stage": self.name}
                )
                await asyncio.to_thread(inject_note_at_start, section_path, 49)  # 49 is Crash 1

            # Apply semantic labeling if available
            label = semantic_labels.get(section.start_bar)
            if label:
                context.logger.info(
                    f"Applying semantic label '{label}' to {section.name}",
                    extra={"stage": self.name},
                )
                section = section.model_copy(update={"semantic_label": label})
                new_name = f"{section.name}_{label.lower().replace(' ', '_')}.mid"
                new_path = section_path.parent / new_name
                section_path.replace(new_path)
                section_path = new_path

            rendered_sections.append(section.model_copy(update={"midi_path": str(section_path)}))

        # OPB Mode Support: Concatenate sections if job mode is set to OPB
        opb_path = None
        if job.export_mode == "opb":
            context.logger.info("Generating One-Press (OPB) MIDI file", extra={"stage": self.name})
            opb_path = context.job_root / "song_opb.mid"
            opb_sources = [
                Path(s.midi_path)
                for s in rendered_sections
                if s.midi_path and s.beatbuddy_role in ("intro", "main_beat", "outro")
            ]
            await asyncio.to_thread(concatenate_midi_files, opb_sources, opb_path)

        midi = await asyncio.to_thread(MidiFile, str(source_midi))
        ingest_record = load_artifact(context.project_root, job.id, "audio_ingest")
        
        detected_bpm = None
        candidate_song_categories = list(sections_payload.get("recommended_categories", []))
        selected_song_category = candidate_song_categories[0] if candidate_song_categories else None
        category_source = "structure_segmenter" if selected_song_category else "default"
        
        if job.preferred_song_category:
            preferred_category = canonicalize_song_category_name(
                context.project_root,
                job.preferred_song_category,
            )
            candidate_song_categories = [preferred_category, *candidate_song_categories]
            candidate_song_categories = list(dict.fromkeys(candidate_song_categories))
            if job.song_category_locked or selected_song_category is None:
                selected_song_category = preferred_category
                category_source = "job"
        
        selected_drumset = canonicalize_drumset_name(
            context.project_root,
            job.drumset_preset,
            fallback=job.drumset_preset,
        )
        drumset_source = "job"
        genre: str | None = None
        ai_recommendation: dict[str, object] = {}
        
        if ingest_record:
            detected_bpm = ingest_record.metrics.get("detected_bpm")
            if not job.drumset_locked:
                selected_drumset = canonicalize_drumset_name(
                    context.project_root,
                    ingest_record.metrics.get("detected_drumset"),
                    fallback=selected_drumset,
                )
                drumset_source = "audio_ingest"
        
        if advice:
            genre = advice.genre
            ai_recommendation = advice.model_dump()
            if (
                not job.drumset_locked
                and advice.recommended_drumset_preset
                and advice.confidence >= 0.5
            ):
                selected_drumset = canonicalize_drumset_name(
                    context.project_root,
                    advice.recommended_drumset_preset,
                    fallback=selected_drumset,
                )
                drumset_source = "openai_advisor"

        ordered_candidate_categories = candidate_song_categories
        if selected_song_category and (
            job.song_category_locked or selected_song_category not in ordered_candidate_categories
        ):
            ordered_candidate_categories = [selected_song_category, *candidate_song_categories]
            ordered_candidate_categories = list(dict.fromkeys(ordered_candidate_categories))

        manifest = ExportManifest(
            song_name=Path(job.input_path).stem,
            bpm=round(job.target_bpm or detected_bpm or tempo_from_midi(midi), 3),
            drumset_name=selected_drumset,
            ordered_sections=rendered_sections,
            expected_song_parts=[
                "intro",
                "part_a_main",
                "part_a_fill",
                "part_b_main",
                "part_b_transition",
                "outro",
            ],
            genre=genre,
            suggested_song_category=selected_song_category,
            candidate_song_categories=ordered_candidate_categories,
            ai_recommendation={
                **ai_recommendation,
                "selected_drumset_source": drumset_source,
                "selected_song_category_source": category_source,
            },
        )

        manifest_path = context.job_root / "export_manifest.json"
        write_model(manifest_path, manifest)
        checklist_path = context.job_root / "operator_checklist.md"
        checklist_path.write_text(self._build_checklist(manifest), encoding="utf-8")

        return ArtifactRecord(
            stage=self.name,
            status="success",
            input_paths=[str(source_midi)],
            output_paths=[
                str(manifest_path),
                str(checklist_path),
                *([str(opb_path)] if opb_path else []),
                *[s.midi_path for s in rendered_sections if s.midi_path],
            ],
            metrics={
                "section_count": len(rendered_sections),
                "duration_seconds": await asyncio.to_thread(midi_duration_seconds, source_midi),
                "export_mode": job.export_mode,
            },
            started_at=utc_now_iso(),
        )

    def _build_checklist(self, manifest: ExportManifest) -> str:
        lines = [
            "# BeatBuddy Operator Checklist",
            "",
            f"- Song name: `{manifest.song_name}`",
            f"- BPM expected: `{manifest.bpm}`",
            f"- Drumset preset: `{manifest.drumset_name}`",
        ]
        if manifest.suggested_song_category:
            lines.append(f"- Suggested BeatBuddy category: `{manifest.suggested_song_category}`")
        if manifest.candidate_song_categories:
            lines.append(
                f"- Candidate categories: `{', '.join(manifest.candidate_song_categories)}`"
            )
        if manifest.ai_recommendation.get("selected_song_category_source"):
            lines.append(
                "- Category source: "
                f"`{manifest.ai_recommendation['selected_song_category_source']}`"
            )
        if manifest.genre:
            lines.append(f"- Genre hint: `{manifest.genre}`")
        if manifest.ai_recommendation:
            lines.append(f"- OpenAI model: `{manifest.ai_recommendation.get('model', 'unknown')}`")
        lines.extend(
            [
                "",
                "## Import order in BBMO",
            ]
        )
        for section in manifest.ordered_sections:
            display_name = section.name
            if section.semantic_label:
                display_name += f" ({section.semantic_label})"
            lines.append(
                f"- `{display_name}` -> role `{section.beatbuddy_role}` -> `{section.midi_path}`"
            )
        operator_notes = (
            manifest.ai_recommendation.get("operator_notes", [])
            if manifest.ai_recommendation
            else []
        )
        if operator_notes:
            lines.extend(["", "## AI operator notes"])
            for note in operator_notes:
                lines.append(f"- {note}")
        lines.extend(
            [
                "",
                "## Visual validation",
                "- Confirm project BPM matches the manifest.",
                "- Confirm the song is imported into the suggested BeatBuddy category.",
                "- Confirm all imported files stay on channel 10 and play the intended groove.",
                (
                    "- Use `part_a_fill` as the regular fill and "
                    "`part_b_transition` as the transition fill."
                ),
                (
                    "- If `part_b_main` sounds identical to `part_a_main`, "
                    "treat it as an intentional fallback."
                ),
            ]
        )
        return "\n".join(lines) + "\n"
