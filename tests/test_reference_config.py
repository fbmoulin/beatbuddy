from __future__ import annotations

import json
from pathlib import Path


def test_reference_config_has_expected_sections() -> None:
    reference_path = Path("configs/beatbuddy_reference.json")
    payload = json.loads(reference_path.read_text(encoding="utf-8"))

    assert payload["version"] == 1
    assert "worship_snapshot" in payload["song_categories"]
    assert "default_content_2_1" in payload["song_categories"]
    assert any(drumset["name"] == "Worship Kit" for drumset in payload["drumsets"])
    assert "Overcome" in payload["seed_dataset"]["priority_songs"]
    assert "SONGS" in payload["sd_card_snapshot"]["expected_root_entries"]
