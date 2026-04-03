from pathlib import Path

from mido import Message, MetaMessage, MidiFile, MidiTrack, bpm2tempo

from beatbuddy.agents.bb_export_assistant import BeatBuddyExportAssistantAgent
from beatbuddy.agents.base import StageContext
from beatbuddy.models import SkillDefinition, SongJob
from beatbuddy.shell import SubprocessRunner
from beatbuddy.store import ensure_dir, write_json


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
            "warnings": [],
            "sections": [
                {"name": "intro", "start_bar": 1, "end_bar": 1, "midi_path": None, "beatbuddy_role": "intro"},
                {"name": "part_a_main", "start_bar": 2, "end_bar": 2, "midi_path": None, "beatbuddy_role": "main_beat"},
                {"name": "part_a_fill", "start_bar": 2, "end_bar": 2, "midi_path": None, "beatbuddy_role": "fill"},
                {"name": "part_b_main", "start_bar": 2, "end_bar": 2, "midi_path": None, "beatbuddy_role": "main_beat"},
                {"name": "part_b_transition", "start_bar": 3, "end_bar": 3, "midi_path": None, "beatbuddy_role": "transition_fill"},
                {"name": "outro", "start_bar": 4, "end_bar": 4, "midi_path": None, "beatbuddy_role": "outro"},
            ],
        },
    )

    context = StageContext(
        project_root=tmp_path,
        job_root=job_root,
        runner=SubprocessRunner(),
        skills={"bb_export_assistant": SkillDefinition(name="bb_export_assistant", responsibility="test")},
    )
    job = SongJob(id="sample", input_path="song.wav", output_dir=str(job_root))

    record = BeatBuddyExportAssistantAgent().run(job, context)

    assert record.status == "success"
    assert (job_root / "export_manifest.json").exists()
    assert (job_root / "sections" / "intro.mid").exists()
    assert (job_root / "operator_checklist.md").exists()
