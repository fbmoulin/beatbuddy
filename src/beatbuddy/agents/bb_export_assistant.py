from __future__ import annotations
from pathlib import Path

from mido import MidiFile

from beatbuddy.agents.base import StageContext
from beatbuddy.midi import midi_duration_seconds, slice_midi_by_bars, tempo_from_midi
from beatbuddy.models import ArtifactRecord, ExportManifest, SectionArtifact, SongJob, utc_now_iso
from beatbuddy.store import load_artifact, read_json, write_model


class BeatBuddyExportAssistantAgent:
    name = "bb_export_assistant"

    def run(self, job: SongJob, context: StageContext) -> ArtifactRecord:
        source_midi = context.midi_dir / "drums_gm.mid"
        sections_payload = read_json(context.artifacts_dir / "sections_plan.json")
        sections = [SectionArtifact.model_validate(item) for item in sections_payload["sections"]]

        rendered_sections: list[SectionArtifact] = []
        for section in sections:
            section_path = context.sections_dir / f"{section.name}.mid"
            slice_midi_by_bars(source_midi, section.start_bar, section.end_bar, section_path)
            rendered_sections.append(section.model_copy(update={"midi_path": str(section_path)}))

        midi = MidiFile(str(source_midi))
        ingest_record = load_artifact(context.project_root, job.id, "audio_ingest")
        detected_bpm = None
        detected_drumset = job.drumset_preset
        if ingest_record:
            detected_bpm = ingest_record.metrics.get("detected_bpm")
            detected_drumset = ingest_record.metrics.get("detected_drumset", detected_drumset)
        manifest = ExportManifest(
            song_name=Path(job.input_path).stem,
            bpm=round(job.target_bpm or detected_bpm or tempo_from_midi(midi), 3),
            drumset_name=detected_drumset,
            ordered_sections=rendered_sections,
            expected_song_parts=[
                "intro",
                "part_a_main",
                "part_a_fill",
                "part_b_main",
                "part_b_transition",
                "outro",
            ],
        )

        manifest_path = context.job_root / "export_manifest.json"
        write_model(manifest_path, manifest)
        checklist_path = context.job_root / "operator_checklist.md"
        checklist_path.write_text(self._build_checklist(manifest), encoding="utf-8")

        return ArtifactRecord(
            stage=self.name,
            status="success",
            input_paths=[str(source_midi)],
            output_paths=[str(manifest_path), str(checklist_path), *[s.midi_path for s in rendered_sections if s.midi_path]],
            metrics={"section_count": len(rendered_sections), "duration_seconds": midi_duration_seconds(source_midi)},
            started_at=utc_now_iso(),
        )

    def _build_checklist(self, manifest: ExportManifest) -> str:
        lines = [
            "# BeatBuddy Operator Checklist",
            "",
            f"- Song name: `{manifest.song_name}`",
            f"- BPM expected: `{manifest.bpm}`",
            f"- Drumset preset: `{manifest.drumset_name}`",
            "",
            "## Import order in BBMO",
        ]
        for section in manifest.ordered_sections:
            lines.append(
                f"- `{section.name}` -> role `{section.beatbuddy_role}` -> `{section.midi_path}`"
            )
        lines.extend(
            [
                "",
                "## Visual validation",
                "- Confirm project BPM matches the manifest.",
                "- Confirm all imported files stay on channel 10 and play the intended groove.",
                "- Use `part_a_fill` as the regular fill and `part_b_transition` as the transition fill.",
                "- If `part_b_main` sounds identical to `part_a_main`, treat it as an intentional fallback.",
            ]
        )
        return "\n".join(lines) + "\n"
