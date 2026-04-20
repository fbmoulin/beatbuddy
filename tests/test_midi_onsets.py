from __future__ import annotations

import pytest

from beatbuddy.midi import _find_closest_onset


def test_find_closest_onset_standard() -> None:
    onsets = [1.0, 2.0, 3.0, 4.0]
    assert _find_closest_onset(2.0, onsets) == 2.0
    assert _find_closest_onset(2.1, onsets) == 2.0
    assert _find_closest_onset(2.9, onsets) == 3.0
    assert _find_closest_onset(2.5, onsets) == 3.0


def test_find_closest_onset_out_of_bounds() -> None:
    onsets = [10.0, 20.0]
    assert _find_closest_onset(5.0, onsets) == 10.0
    assert _find_closest_onset(25.0, onsets) == 20.0


def test_find_closest_onset_single() -> None:
    onsets = [5.0]
    assert _find_closest_onset(1.0, onsets) == 5.0
    assert _find_closest_onset(10.0, onsets) == 5.0


def test_find_closest_onset_empty() -> None:
    with pytest.raises(IndexError):
        _find_closest_onset(1.0, [])
