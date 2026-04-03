from __future__ import annotations

import math
from pathlib import Path
from statistics import mean

import mido
from mido import Message, MetaMessage, MidiFile, MidiTrack, bpm2tempo, tick2second

GM_MINIMAL_MAP: dict[str, set[int]] = {
    "kick": {35, 36},
    "snare": {37, 38, 39, 40},
    "hihat_closed": {22, 42, 44},
    "hihat_open": {26, 46},
}

GM_TARGET_NOTES = {
    "kick": 36,
    "snare": 38,
    "hihat_closed": 42,
    "hihat_open": 46,
}


def tempo_from_midi(mid: MidiFile, fallback_bpm: float = 120.0) -> float:
    for track in mid.tracks:
        for msg in track:
            if msg.type == "set_tempo":
                return mido.tempo2bpm(msg.tempo)
    return fallback_bpm


def ticks_per_bar(mid: MidiFile, numerator: int = 4, denominator: int = 4) -> int:
    beat_factor = 4 / denominator
    return int(mid.ticks_per_beat * numerator * beat_factor)


def _collect_note_events(mid: MidiFile) -> list[tuple[int, Message]]:
    events: list[tuple[int, Message]] = []
    for track in mid.tracks:
        absolute = 0
        for msg in track:
            absolute += msg.time
            if msg.type in {"note_on", "note_off"}:
                events.append((absolute, msg))
    return sorted(events, key=lambda item: (item[0], 0 if item[1].type == "note_off" else 1))


def quantize_midi_file(
    input_path: Path,
    output_path: Path,
    bpm: float | None = None,
    division: int = 16,
    percussion_channel: int = 9,
    velocity_gain: float = 1.1,
    velocity_offset: int = 4,
) -> dict[str, float | int]:
    mid = MidiFile(str(input_path))
    tempo_bpm = bpm or tempo_from_midi(mid)
    grid = max(1, mid.ticks_per_beat // (division // 4))
    events = _collect_note_events(mid)

    out = MidiFile(type=0, ticks_per_beat=mid.ticks_per_beat)
    track = MidiTrack()
    out.tracks.append(track)
    track.append(MetaMessage("set_tempo", tempo=bpm2tempo(tempo_bpm), time=0))
    track.append(MetaMessage("time_signature", numerator=4, denominator=4, time=0))

    quantized_events: list[tuple[int, Message]] = []
    moved_ticks: list[int] = []
    velocities_before: list[int] = []
    velocities_after: list[int] = []
    for absolute, msg in events:
        quantized = int(round(absolute / grid) * grid)
        moved_ticks.append(abs(quantized - absolute))
        copied = msg.copy(channel=percussion_channel, time=0)
        if copied.type == "note_on" and copied.velocity > 0:
            velocities_before.append(copied.velocity)
            copied.velocity = min(
                127, max(1, int(copied.velocity * velocity_gain + velocity_offset))
            )
            velocities_after.append(copied.velocity)
        quantized_events.append((quantized, copied))

    quantized_events.sort(key=lambda item: (item[0], 0 if item[1].type == "note_off" else 1))
    last_tick = 0
    for absolute, msg in quantized_events:
        delta = absolute - last_tick
        last_tick = absolute
        track.append(msg.copy(time=delta))

    track.append(MetaMessage("end_of_track", time=0))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    out.save(str(output_path))

    return {
        "bpm": round(tempo_bpm, 3),
        "grid_ticks": grid,
        "event_count": len(quantized_events),
        "avg_tick_adjustment": round(mean(moved_ticks), 3) if moved_ticks else 0.0,
        "avg_velocity_before": round(mean(velocities_before), 3) if velocities_before else 0.0,
        "avg_velocity_after": round(mean(velocities_after), 3) if velocities_after else 0.0,
    }


def map_note_to_minimal_gm(note: int) -> int | None:
    for label, source_notes in GM_MINIMAL_MAP.items():
        if note in source_notes:
            return GM_TARGET_NOTES[label]
    return None


def remap_to_minimal_gm(input_path: Path, output_path: Path) -> dict[str, int]:
    mid = MidiFile(str(input_path))
    out = MidiFile(type=0, ticks_per_beat=mid.ticks_per_beat)
    out_track = MidiTrack()
    out.tracks.append(out_track)

    dropped = 0
    remapped = 0

    for msg in mid.tracks[0]:
        if msg.type in {"note_on", "note_off"}:
            mapped_note = map_note_to_minimal_gm(msg.note)
            if mapped_note is None:
                dropped += 1
                continue
            remapped += 1
            out_track.append(msg.copy(note=mapped_note, channel=9))
            continue
        out_track.append(msg.copy())

    output_path.parent.mkdir(parents=True, exist_ok=True)
    out.save(str(output_path))
    return {"remapped_events": remapped, "dropped_events": dropped}


def midi_total_ticks(mid: MidiFile) -> int:
    max_ticks = 0
    for track in mid.tracks:
        absolute = 0
        for msg in track:
            absolute += msg.time
        max_ticks = max(max_ticks, absolute)
    return max_ticks


def total_bars(mid: MidiFile) -> int:
    bar_ticks = ticks_per_bar(mid)
    if bar_ticks <= 0:
        return 1
    return max(1, math.ceil(midi_total_ticks(mid) / bar_ticks))


def bar_note_counts(mid: MidiFile) -> list[int]:
    counts = [0 for _ in range(total_bars(mid))]
    bar_ticks = ticks_per_bar(mid)
    for absolute, msg in _collect_note_events(mid):
        if msg.type == "note_on" and msg.velocity > 0:
            bar_index = min(len(counts) - 1, absolute // bar_ticks)
            counts[bar_index] += 1
    return counts


def slice_midi_by_bars(input_path: Path, start_bar: int, end_bar: int, output_path: Path) -> None:
    mid = MidiFile(str(input_path))
    start_bar = max(1, start_bar)
    end_bar = max(start_bar, end_bar)
    bar_ticks = ticks_per_bar(mid)
    start_tick = (start_bar - 1) * bar_ticks
    end_tick = end_bar * bar_ticks

    out = MidiFile(type=0, ticks_per_beat=mid.ticks_per_beat)
    track = MidiTrack()
    out.tracks.append(track)

    absolute_events = []
    for absolute, msg in _collect_note_events(mid):
        if start_tick <= absolute <= end_tick:
            adjusted = absolute - start_tick
            absolute_events.append((adjusted, msg.copy(time=0)))

    last_tick = 0
    for msg in mid.tracks[0]:
        if msg.type not in {"note_on", "note_off", "end_of_track"}:
            track.append(msg.copy(time=0))

    for absolute, msg in absolute_events:
        delta = absolute - last_tick
        last_tick = absolute
        track.append(msg.copy(time=delta))

    track.append(MetaMessage("end_of_track", time=0))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    out.save(str(output_path))


def midi_duration_seconds(path: Path) -> float:
    mid = MidiFile(str(path))
    tempo = bpm2tempo(tempo_from_midi(mid))
    return round(tick2second(midi_total_ticks(mid), mid.ticks_per_beat, tempo), 3)
