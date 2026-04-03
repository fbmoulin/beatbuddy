import asyncio
import json
import logging
from pathlib import Path

from mido import Message, MetaMessage, MidiFile, MidiTrack, bpm2tempo

from beatbuddy.agents.base import StageContext
from beatbuddy.agents.bb_export_assistant import BeatBuddyExportAssistantAgent
from beatbuddy.models import ArtifactRecord, SkillDefinition, SongJob
from beatbuddy.shell import SubprocessRunner
from beatbuddy.store import ensure_dir, write_json, write_model


def build_gm_midi(path: Path) -> None:
    midi = MidiFile(type=0, ticks_per_beat=480)
    track = MidiTrack()
    midi.tracks.append(track)
    track.append(MetaMessage("set_tempo", tempo=bpm2tempo(120), time=0))
    track.append(MetaMessage("time_signature", numerator=4, denominator=4, time=0))
    for _ in range(8):
        track.append(Message("note_on", note=36, velocity=100, time=480, channel=9))
        track.append(Message("note_off", note=36, velocity=0, time=120, channel=9))
    midi.save(path)


def test_export_assistant_generates_manifest_and_sections(tmp_path: Path) -> None:
    job_root = ensure_dir(tmp_path / "work" / "jobs" / "sample")
    midi_dir = ensure_dir(job_root / "midi")
    artifacts_dir = ensure_dir(job_root / "artifacts")
    build_gm_midi(midi_dir / "drums_gm.mid")
    write_json(
        artifacts_dir / "sections_plan.json",
        {
            "total_bars": 4,
            "bar_note_counts": [4, 4, 4, 4],
            "recommended_categories": ["English", "Ballad-mini"],
            "warnings": [],
            "sections": [
                {
                    "name": "intro",
                    "start_bar": 1,
                    "end_bar": 1,
                    "midi_path": None,
                    "beatbuddy_role": "intro",
                },
                {
                    "name": "part_a_main",
                    "start_bar": 2,
                    "end_bar": 2,
                    "midi_path": None,
                    "beatbuddy_role": "main_beat",
                },
                {
                    "name": "part_a_fill",
                    "start_bar": 2,
                    "end_bar": 2,
                    "midi_path": None,
                    "beatbuddy_role": "fill",
                },
                {
                    "name": "part_b_main",
                    "start_bar": 2,
                    "end_bar": 2,
                    "midi_path": None,
                    "beatbuddy_role": "main_beat",
                },
                {
                    "name": "part_b_transition",
                    "start_bar": 3,
                    "end_bar": 3,
                    "midi_path": None,
                    "beatbuddy_role": "transition_fill",
                },
                {
                    "name": "outro",
                    "start_bar": 4,
                    "end_bar": 4,
                    "midi_path": None,
                    "beatbuddy_role": "outro",
                },
            ],
        },
    )
    write_model(
        artifacts_dir / "openai_advisor.json",
        ArtifactRecord(
            stage="openai_advisor",
            status="success",
            output_paths=[str(artifacts_dir / "openai_arrangement.json")],
            metrics={"enabled": True},
        ),
    )
    (artifacts_dir / "openai_arrangement.json").write_text(
        json.dumps(
            {
                "model": "gpt-5-mini",
                "genre": "rock",
                "recommended_drumset_preset": "Rock 1",
                "confidence": 0.9,
                "arrangement_summary": "Use a tighter rock kit.",
                "operator_notes": ["Prefer a stronger backbeat on part A."],
                "section_notes": {},
            }
        ),
        encoding="utf-8",
    )

    context = StageContext(
        project_root=tmp_path,
        job_root=job_root,
        runner=SubprocessRunner(),
        skills={
            "bb_export_assistant": SkillDefinition(
                name="bb_export_assistant",
                responsibility="test",
            )
        },
        logger=logging.getLogger("test.export"),
    )
    job = SongJob(id="sample", input_path="song.wav", output_dir=str(job_root))

    record = asyncio.run(BeatBuddyExportAssistantAgent().run(job, context))

    assert record.status == "success"
    assert (job_root / "export_manifest.json").exists()
    assert (job_root / "sections" / "intro.mid").exists()
    assert (job_root / "operator_checklist.md").exists()
    manifest = json.loads((job_root / "export_manifest.json").read_text(encoding="utf-8"))
    checklist = (job_root / "operator_checklist.md").read_text(encoding="utf-8")
    assert manifest["drumset_name"] == "Rock"
    assert manifest["genre"] == "rock"
    assert manifest["suggested_song_category"] == "English"
    assert manifest["candidate_song_categories"] == ["English", "Ballad-mini"]
    assert manifest["ai_recommendation"]["selected_drumset_source"] == "openai_advisor"
    assert manifest["ai_recommendation"]["selected_song_category_source"] == "structure_segmenter"
    assert "Suggested BeatBuddy category: `English`" in checklist


def test_export_assistant_respects_preferred_song_category(tmp_path: Path) -> None:
    job_root = ensure_dir(tmp_path / "work" / "jobs" / "sample")
    midi_dir = ensure_dir(job_root / "midi")
    artifacts_dir = ensure_dir(job_root / "artifacts")
    build_gm_midi(midi_dir / "drums_gm.mid")
    write_json(
        artifacts_dir / "sections_plan.json",
        {
            "total_bars": 4,
            "bar_note_counts": [4, 4, 4, 4],
            "recommended_categories": ["English", "Ballad-mini"],
            "warnings": [],
            "sections": [
                {
                    "name": "intro",
                    "start_bar": 1,
                    "end_bar": 1,
                    "midi_path": None,
                    "beatbuddy_role": "intro",
                }
            ],
        },
    )

    context = StageContext(
        project_root=tmp_path,
        job_root=job_root,
        runner=SubprocessRunner(),
        skills={
            "bb_export_assistant": SkillDefinition(
                name="bb_export_assistant",
                responsibility="test",
            )
        },
        logger=logging.getLogger("test.export.category"),
    )
    job = SongJob(
        id="sample",
        input_path="song.wav",
        output_dir=str(job_root),
        preferred_song_category="ballad mini",
        song_category_locked=True,
    )

    asyncio.run(BeatBuddyExportAssistantAgent().run(job, context))

    manifest = json.loads((job_root / "export_manifest.json").read_text(encoding="utf-8"))
    assert manifest["suggested_song_category"] == "Ballad-mini"
    assert manifest["candidate_song_categories"][0] == "Ballad-mini"
    assert manifest["ai_recommendation"]["selected_song_category_source"] == "job"


def test_export_assistant_treats_preferred_song_category_as_hint_without_lock(
    tmp_path: Path,
) -> None:
    job_root = ensure_dir(tmp_path / "work" / "jobs" / "sample")
    midi_dir = ensure_dir(job_root / "midi")
    artifacts_dir = ensure_dir(job_root / "artifacts")
    build_gm_midi(midi_dir / "drums_gm.mid")
    write_json(
        artifacts_dir / "sections_plan.json",
        {
            "total_bars": 4,
            "bar_note_counts": [4, 4, 4, 4],
            "recommended_categories": ["English", "Ballad-mini"],
            "warnings": [],
            "sections": [
                {
                    "name": "intro",
                    "start_bar": 1,
                    "end_bar": 1,
                    "midi_path": None,
                    "beatbuddy_role": "intro",
                }
            ],
        },
    )

    context = StageContext(
        project_root=tmp_path,
        job_root=job_root,
        runner=SubprocessRunner(),
        skills={
            "bb_export_assistant": SkillDefinition(
                name="bb_export_assistant",
                responsibility="test",
            )
        },
        logger=logging.getLogger("test.export.category_hint"),
    )
    job = SongJob(
        id="sample",
        input_path="song.wav",
        output_dir=str(job_root),
        preferred_song_category="ballad mini",
        song_category_locked=False,
    )

    asyncio.run(BeatBuddyExportAssistantAgent().run(job, context))

    manifest = json.loads((job_root / "export_manifest.json").read_text(encoding="utf-8"))
    assert manifest["suggested_song_category"] == "English"
    assert manifest["candidate_song_categories"][0] == "Ballad-mini"
    assert manifest["ai_recommendation"]["selected_song_category_source"] == "structure_segmenter"
