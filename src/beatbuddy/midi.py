from __future__ import annotations

import math
import random
from bisect import bisect_left
from pathlib import Path
from statistics import mean

import mido
from mido import Message, MetaMessage, MidiFile, MidiTrack, bpm2tempo, tick2second

GM_MINIMAL_MAP: dict[str, set[int]] = {
    "kick": {35, 36},
    "snare": {37, 38, 39, 40},
    "hihat_closed": {22, 42},
    "hihat_pedal": {44},
    "hihat_open": {26, 46},
    "tom_low": {41, 43},
    "tom_mid": {45, 47, 48},
    "tom_high": {50},
    "crash": {49, 52, 55, 57},
    "ride": {51, 53, 59},
}

GM_TARGET_NOTES = {
    "kick": 36,
    "snare": 38,
    "hihat_closed": 42,
    "hihat_pedal": 44,
    "hihat_open": 46,
    "tom_low": 41,
    "tom_mid": 45,
    "tom_high": 48,
    "crash": 49,
    "ride": 51,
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


def _find_closest_onset(target: float, onsets: list[float]) -> float:
    pos = bisect_left(onsets, target)
    if pos == 0:
        return onsets[0]
    if pos == len(onsets):
        return onsets[-1]
    before = onsets[pos - 1]
    after = onsets[pos]
    if after - target <= target - before:
        return after
    return before


def quantize_midi_file(
    input_path: Path,
    output_path: Path,
    bpm: float | None = None,
    division: int = 16,
    percussion_channel: int = 9,
    velocity_gain: float = 1.1,
    velocity_offset: int = 4,
    humanize: bool = False,
    humanize_strength: float = 0.5,
    adaptive_onsets: list[float] | None = None,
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

        # Humanize Timing: apply jitter or adaptive swing
        if humanize:
            jitter = 0
            if adaptive_onsets:
                # 1. Convert current absolute tick to seconds
                current_sec = tick2second(absolute, mid.ticks_per_beat, bpm2tempo(tempo_bpm))
                # 2. Find closest onset in audio (Binary Search O(log N))
                closest_onset = _find_closest_onset(current_sec, adaptive_onsets)
                diff_sec = closest_onset - current_sec
                # 3. Convert difference back to ticks
                jitter = int((diff_sec * mid.ticks_per_beat * tempo_bpm) / 60.0)
                # Cap jitter to not exceed half a grid
                max_allowed = int(grid * 0.4)
                jitter = max(-max_allowed, min(max_allowed, jitter))
            else:
                # Fallback to random jitter if no onsets available
                max_jitter = int(grid * 0.15 * humanize_strength)
                if max_jitter > 0:
                    jitter = random.randint(-max_jitter, max_jitter)

            quantized = int(quantized + (jitter * humanize_strength))
            quantized = max(0, quantized)

        moved_ticks.append(abs(quantized - absolute))
        copied = msg.copy(channel=percussion_channel, time=0)

        if copied.type == "note_on" and copied.velocity > 0:
            velocities_before.append(copied.velocity)
            new_vel = int(copied.velocity * velocity_gain + velocity_offset)
            if humanize:
                vel_jitter = int(10 * humanize_strength)
                if vel_jitter > 0:
                    new_vel += random.randint(-vel_jitter, vel_jitter)
            copied.velocity = min(127, max(1, new_vel))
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
        "humanized": humanize,
        "adaptive_humanization": bool(adaptive_onsets),
    }


def map_note_to_minimal_gm(note: int) -> int | None:
    for label, source_notes in GM_MINIMAL_MAP.items():
        if note in source_notes:
            return GM_TARGET_NOTES[label]
    return None


def remap_to_minimal_gm(
    input_path: Path,
    output_path: Path,
    custom_map: dict[int, int] | None = None,
) -> dict[str, int]:
    mid = MidiFile(str(input_path))
    out = MidiFile(type=0, ticks_per_beat=mid.ticks_per_beat)
    out_track = MidiTrack()
    out.tracks.append(out_track)

    for msg in mid.tracks[0]:
        if msg.is_meta or msg.type == "set_tempo":
            out_track.append(msg.copy(time=0))

    events = _collect_note_events(mid)
    dropped = 0
    remapped = 0

    mapped_events = []
    for absolute, msg in events:
        mapped_note = custom_map.get(msg.note) if custom_map else None
        if mapped_note is None:
            mapped_note = map_note_to_minimal_gm(msg.note)

        if mapped_note is None:
            dropped += 1
            continue
        remapped += 1
        mapped_events.append((absolute, msg.copy(note=mapped_note, channel=9)))

    last_tick = 0
    for absolute, msg in mapped_events:
        delta = absolute - last_tick
        last_tick = absolute
        out_track.append(msg.copy(time=delta))

    out_track.append(MetaMessage("end_of_track", time=0))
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
        if msg.is_meta or msg.type == "set_tempo":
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


def inject_note_at_start(midi_path: Path, note: int, velocity: int = 100, channel: int = 9) -> None:
    mid = MidiFile(str(midi_path))
    track = mid.tracks[0]
    absolute = 0
    for msg in track:
        absolute += msg.time
        if absolute > 10:
            break
        if msg.type == "note_on" and msg.note == note:
            return

    new_on = Message("note_on", note=note, velocity=velocity, channel=channel, time=0)
    new_off = Message("note_off", note=note, velocity=0, channel=channel, time=48)

    insert_idx = 0
    for i, msg in enumerate(track):
        if not msg.is_meta:
            insert_idx = i
            break

    track.insert(insert_idx, new_on)
    track.insert(insert_idx + 1, new_off)
    if len(track) > insert_idx + 2:
        orig_msg = track[insert_idx + 2]
        track[insert_idx + 2] = orig_msg.copy(time=max(0, orig_msg.time - 48))
    mid.save(str(midi_path))


def concatenate_midi_files(input_paths: list[Path], output_path: Path) -> None:
    if not input_paths:
        return

    first = MidiFile(str(input_paths[0]))
    out = MidiFile(type=0, ticks_per_beat=first.ticks_per_beat)
    out_track = MidiTrack()
    out.tracks.append(out_track)

    for msg in first.tracks[0]:
        if msg.is_meta or msg.type == "set_tempo":
            out_track.append(msg.copy(time=0))

    # Simplified but correct implementation using a global event list
    all_concatenated_events: list[tuple[int, Message]] = []
    current_tick_cursor = 0
    for path in input_paths:
        mid = MidiFile(str(path))
        bar_ticks = ticks_per_bar(mid)
        file_bars = total_bars(mid)
        for absolute, msg in _collect_note_events(mid):
            all_concatenated_events.append((current_tick_cursor + absolute, msg))
        current_tick_cursor += file_bars * bar_ticks

    all_concatenated_events.sort(key=lambda item: (item[0], 0 if item[1].type == "note_off" else 1))

    last_tick = 0
    for absolute, msg in all_concatenated_events:
        delta = absolute - last_tick
        out_track.append(msg.copy(time=delta))
        last_tick = absolute

    out_track.append(MetaMessage("end_of_track", time=0))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    out.save(str(output_path))
