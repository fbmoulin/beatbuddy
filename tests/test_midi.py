from pathlib import Path

from mido import Message, MidiFile, MidiTrack

from beatbuddy.midi import quantize_midi_file, remap_to_minimal_gm


def build_test_midi(path: Path) -> None:
    midi = MidiFile(type=1, ticks_per_beat=480)
    track = MidiTrack()
    midi.tracks.append(track)
    track.append(Message("note_on", note=36, velocity=60, time=119, channel=0))
    track.append(Message("note_off", note=36, velocity=0, time=121, channel=0))
    track.append(Message("note_on", note=42, velocity=70, time=120, channel=2))
    track.append(Message("note_off", note=42, velocity=0, time=120, channel=2))
    midi.save(path)


def test_quantize_converts_to_type0_and_channel_10(tmp_path: Path) -> None:
    raw = tmp_path / "raw.mid"
    out = tmp_path / "quantized.mid"
    build_test_midi(raw)

    stats = quantize_midi_file(raw, out, bpm=128)
    quantized = MidiFile(str(out))

    assert quantized.type == 0
    assert stats["bpm"] == 128
    for msg in quantized.tracks[0]:
        if msg.type in {"note_on", "note_off"}:
            assert msg.channel == 9
    note_on = [msg for msg in quantized.tracks[0] if msg.type == "note_on"]
    assert note_on[0].velocity > 60


def test_remap_to_minimal_gm_drops_unsupported_notes(tmp_path: Path) -> None:
    raw = tmp_path / "raw.mid"
    quantized = tmp_path / "quantized.mid"
    mapped = tmp_path / "mapped.mid"
    build_test_midi(raw)
    quantize_midi_file(raw, quantized, bpm=120)

    stats = remap_to_minimal_gm(quantized, mapped)
    result = MidiFile(str(mapped))
    notes = [msg.note for msg in result.tracks[0] if msg.type == "note_on"]

    assert set(notes) <= {36, 38, 42, 46}
    assert stats["remapped_events"] >= 2
