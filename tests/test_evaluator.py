from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

from beatbuddy.agents.base import StageContext
from beatbuddy.agents.evaluator import EvaluatorAgent
from beatbuddy.models import ArtifactRecord, SkillDefinition, SongJob
from beatbuddy.shell import SubprocessRunner
from beatbuddy.store import ensure_dir, write_json, write_model


def test_evaluator_includes_taxonomy_summary(tmp_path: Path) -> None:
    job_root = ensure_dir(tmp_path / "work" / "jobs" / "sample")
    artifacts_dir = ensure_dir(job_root / "artifacts")
    write_json(
        artifacts_dir / "source_analysis.json",
        {
            "detected_style": "worship",
            "candidate_drumsets": ["Worship Kit", "Rock", "Standard"],
        },
    )
    write_json(
        artifacts_dir / "sections_plan.json",
        {
            "segmenter_profile": {"profile_name": "worship", "fill_ratio_threshold": 1.2},
            "recommended_categories": ["English", "Ballad-mini"],
            "warnings": [],
            "sections": [],
            "total_bars": 8,
        },
    )
    write_json(
        job_root / "export_manifest.json",
        {
            "drumset_name": "Worship Kit",
            "suggested_song_category": "English",
            "ai_recommendation": {"selected_song_category_source": "structure_segmenter"},
            "ordered_sections": [],
            "expected_song_parts": [],
            "song_name": "sample",
            "bpm": 120,
        },
    )
    write_model(
        artifacts_dir / "midi_quantizer.json",
        ArtifactRecord(
            stage="midi_quantizer",
            status="success",
            metrics={"quantized_notes": 32},
        ),
    )
    write_model(
        artifacts_dir / "structure_segmenter.json",
        ArtifactRecord(
            stage="structure_segmenter",
            status="success",
            warnings=[],
        ),
    )
    write_model(
        artifacts_dir / "bb_export_assistant.json",
        ArtifactRecord(
            stage="bb_export_assistant",
            status="success",
            output_paths=[str(job_root / "export_manifest.json")],
        ),
    )

    context = StageContext(
        project_root=tmp_path,
        job_root=job_root,
        runner=SubprocessRunner(),
        skills={
            "evaluator": SkillDefinition(name="evaluator", responsibility="test"),
        },
        logger=logging.getLogger("test.evaluator"),
    )
    job = SongJob(id="sample", input_path="song.wav", output_dir=str(job_root))

    record = asyncio.run(EvaluatorAgent().run(job, context))

    assert record.status == "success"
    payload = json.loads((job_root / "evaluation_report.json").read_text(encoding="utf-8"))
    assert payload["detected_style"] == "worship"
    assert payload["recommended_categories"] == ["English", "Ballad-mini"]
    assert payload["recommended_drumsets"][0] == "Worship Kit"
    assert payload["selected_drumset"] == "Worship Kit"
    assert payload["suggested_song_category"] == "English"
    assert payload["song_category_source"] == "structure_segmenter"
