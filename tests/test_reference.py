from __future__ import annotations

from pathlib import Path

from beatbuddy.reference import (
    DEFAULT_DRUMSET_PRESET,
    canonicalize_drumset_name,
    canonicalize_song_category_name,
    recommend_drumsets_for_label,
)


def test_canonicalize_drumset_name_maps_known_aliases() -> None:
    project_root = Path.cwd()

    assert canonicalize_drumset_name(project_root, "GM Standard") == "Standard"
    assert canonicalize_drumset_name(project_root, "Rock 1") == "Rock"


def test_recommend_drumsets_for_label_uses_reference_styles() -> None:
    project_root = Path.cwd()

    detected, candidates, style = recommend_drumsets_for_label(
        project_root,
        "C:\\music\\Bethel Worship Anthem.wav",
        DEFAULT_DRUMSET_PRESET,
    )

    assert detected == "Worship Kit"
    assert candidates[0] == "Worship Kit"
    assert style == "worship"


def test_canonicalize_song_category_name_maps_known_category() -> None:
    project_root = Path.cwd()

    assert canonicalize_song_category_name(project_root, "english") == "English"
