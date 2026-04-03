from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from beatbuddy.store import read_json

REFERENCE_PATH = Path("configs") / "beatbuddy_reference.json"
DEFAULT_DRUMSET_PRESET = "Standard"
DEFAULT_SONG_CATEGORY = "English"

DRUMSET_ALIASES = {
    "gm standard": "Standard",
    "gm-standard": "Standard",
    "standard": "Standard",
    "standard pro": "Standard Pro",
    "standard-pro": "Standard Pro",
    "rock": "Rock",
    "rock 1": "Rock",
    "rock-1": "Rock",
    "brushes": "Brushes",
    "worship": "Worship Kit",
    "worship kit": "Worship Kit",
    "worship-kit": "Worship Kit",
    "percussion": "Percussion",
    "latin": "Latin",
    "metal": "Metal",
    "jazz": "Jazz",
    "dance": "Dance",
    "ethereal": "Ethereal",
    "voice": "Voice",
}

STYLE_KEYWORDS = {
    "worship": ["worship", "hillsong", "bethel", "passion", "elevation"],
    "ballad": ["ballad", "acoustic", "waltz", "slow"],
    "percussive_acoustic": ["percussion", "percussive", "shaker", "cajon"],
    "metal": ["metal", "hard rock", "hard-rock"],
    "jazz": ["jazz", "swing", "brush"],
    "latin": ["latin", "bossa", "samba"],
    "pop_rock": ["rock", "pop", "indie", "punk", "alt"],
}

STYLE_SEGMENTER_PROFILES = {
    "default": {
        "profile_name": "default",
        "fill_ratio_threshold": 1.3,
        "min_split_bars": 8,
        "category_candidates": ["English"],
    },
    "worship": {
        "profile_name": "worship",
        "fill_ratio_threshold": 1.2,
        "min_split_bars": 8,
        "category_candidates": ["English", "Ballad-mini", "Brushes Beats"],
    },
    "ballad": {
        "profile_name": "ballad",
        "fill_ratio_threshold": 1.15,
        "min_split_bars": 6,
        "category_candidates": ["Ballad-mini", "Brushes Beats"],
    },
    "percussive_acoustic": {
        "profile_name": "percussive_acoustic",
        "fill_ratio_threshold": 1.25,
        "min_split_bars": 6,
        "category_candidates": ["Hand Percussion BB Mini", "English"],
    },
    "metal": {
        "profile_name": "metal",
        "fill_ratio_threshold": 1.35,
        "min_split_bars": 8,
        "category_candidates": ["English"],
    },
    "jazz": {
        "profile_name": "jazz",
        "fill_ratio_threshold": 1.2,
        "min_split_bars": 6,
        "category_candidates": ["Brushes Beats", "English"],
    },
    "latin": {
        "profile_name": "latin",
        "fill_ratio_threshold": 1.25,
        "min_split_bars": 6,
        "category_candidates": ["Hand Percussion BB Mini", "English"],
    },
    "pop_rock": {
        "profile_name": "pop_rock",
        "fill_ratio_threshold": 1.3,
        "min_split_bars": 8,
        "category_candidates": ["English"],
    },
}


def _normalize(value: str) -> str:
    return " ".join(value.strip().lower().replace("_", " ").replace("-", " ").split())


@lru_cache(maxsize=8)
def _load_reference_cached(reference_path: str) -> dict:
    return read_json(Path(reference_path))


def load_reference(project_root: Path) -> dict:
    preferred_path = (project_root / REFERENCE_PATH).resolve()
    if preferred_path.exists():
        return _load_reference_cached(str(preferred_path))
    repo_root = Path(__file__).resolve().parents[2]
    return _load_reference_cached(str((repo_root / REFERENCE_PATH).resolve()))


def available_drumsets(project_root: Path) -> list[str]:
    reference = load_reference(project_root)
    return [item["name"] for item in reference["drumsets"]]


def available_song_categories(project_root: Path) -> list[str]:
    reference = load_reference(project_root)
    categories = reference["song_categories"].get("worship_snapshot", [])
    return [item["name"] for item in categories]


def canonicalize_drumset_name(
    project_root: Path,
    drumset_name: str | None,
    fallback: str = DEFAULT_DRUMSET_PRESET,
) -> str:
    available = {name.lower(): name for name in available_drumsets(project_root)}
    fallback_normalized = DRUMSET_ALIASES.get(_normalize(fallback), fallback)
    if not drumset_name:
        return available.get(fallback_normalized.lower(), fallback_normalized)

    normalized = _normalize(drumset_name)
    alias = DRUMSET_ALIASES.get(normalized, drumset_name)
    return available.get(
        alias.lower(),
        available.get(fallback_normalized.lower(), fallback_normalized),
    )


def infer_style_from_label(source_label: str) -> str | None:
    normalized = _normalize(source_label)
    for style, keywords in STYLE_KEYWORDS.items():
        if any(keyword in normalized for keyword in keywords):
            return style
    return None


def recommend_drumsets_for_label(
    project_root: Path,
    source_label: str,
    fallback: str = DEFAULT_DRUMSET_PRESET,
) -> tuple[str, list[str], str | None]:
    reference = load_reference(project_root)
    style = infer_style_from_label(source_label)
    candidates = []
    if style:
        candidates = reference["recommended_presets_by_style"].get(style, [])
    if not candidates:
        candidates = [canonicalize_drumset_name(project_root, fallback, fallback=fallback)]
    selected = canonicalize_drumset_name(project_root, candidates[0], fallback=fallback)
    canonical_candidates = [
        canonicalize_drumset_name(project_root, candidate, fallback=fallback)
        for candidate in candidates
    ]
    return selected, canonical_candidates, style


def segmenter_profile_for_style(style: str | None) -> dict[str, object]:
    if style and style in STYLE_SEGMENTER_PROFILES:
        return dict(STYLE_SEGMENTER_PROFILES[style])
    return dict(STYLE_SEGMENTER_PROFILES["default"])


def canonicalize_song_category_name(
    project_root: Path,
    category_name: str | None,
    fallback: str = DEFAULT_SONG_CATEGORY,
) -> str:
    available = {name.lower(): name for name in available_song_categories(project_root)}
    if not category_name:
        return available.get(fallback.lower(), fallback)

    normalized = _normalize(category_name)
    normalized_map = {_normalize(name): name for name in available.values()}
    if normalized in normalized_map:
        return normalized_map[normalized]
    return available.get(fallback.lower(), fallback)
