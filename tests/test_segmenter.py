from pathlib import Path

from mido import Message, MidiFile, MidiTrack

from beatbuddy.agents.structure_segmenter import StructureSegmenterAgent


def build_bars(path: Path, bars: int) -> None:
    midi = MidiFile(type=0, ticks_per_beat=480)
    track = MidiTrack()
    midi.tracks.append(track)
    ticks_per_bar = 1920
    for bar in range(bars):
        density = 4 if bar < bars // 2 else 10
        for hit in range(density):
            track.append(Message("note_on", note=36, velocity=90, time=0 if hit else ticks_per_bar))
            track.append(Message("note_off", note=36, velocity=0, time=60))
    midi.save(path)


def test_segmenter_duplicates_part_a_when_confidence_is_low(tmp_path: Path) -> None:
    agent = StructureSegmenterAgent()
    sections = agent._build_plan(total_bar_count=6, split_bar=None, fill_bar=5, transition_bar=5)
    by_name = {section.name: section for section in sections}

    assert by_name["part_b_main"].start_bar == by_name["part_a_main"].start_bar
    assert by_name["part_b_transition"].start_bar == by_name["part_a_fill"].start_bar


def test_segmenter_finds_split_for_longer_song() -> None:
    agent = StructureSegmenterAgent()
    split_bar, warnings = agent._find_split_bar([4, 4, 4, 5, 12, 12, 12, 12])

    assert split_bar is not None
    assert warnings == []


def test_segmenter_fill_threshold_is_style_aware() -> None:
    agent = StructureSegmenterAgent()
    fill_bar, transition_bar, warnings = agent._detect_fill_bars(
        [4, 4, 4, 5],
        fill_ratio_threshold=1.15,
    )

    assert fill_bar == 4
    assert transition_bar == 4
    assert warnings == []
