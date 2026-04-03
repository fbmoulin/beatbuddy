import asyncio
import json
import logging
import sys
from pathlib import Path
from types import ModuleType

from beatbuddy.agents.base import StageContext
from beatbuddy.agents.openai_advisor import OpenAIAdvisorAgent
from beatbuddy.models import SongJob
from beatbuddy.shell import SubprocessRunner
from beatbuddy.store import ensure_dir, write_json


def test_openai_advisor_skips_without_api_key(tmp_path: Path) -> None:
    job_root = ensure_dir(tmp_path / "work" / "jobs" / "sample")
    artifacts_dir = ensure_dir(job_root / "artifacts")
    write_json(
        artifacts_dir / "source_analysis.json",
        {"detected_bpm": 120, "detected_drumset": "Standard"},
    )
    write_json(
        artifacts_dir / "sections_plan.json",
        {"sections": [], "warnings": [], "total_bars": 4},
    )

    context = StageContext(
        project_root=tmp_path,
        job_root=job_root,
        runner=SubprocessRunner(),
        skills={},
        logger=logging.getLogger("test.openai"),
    )
    job = SongJob(id="sample", input_path="song.wav", output_dir=str(job_root))

    record = asyncio.run(OpenAIAdvisorAgent().run(job, context))

    assert record.status == "skipped"
    assert "OPENAI_API_KEY not set" in record.warnings[0]


def test_openai_advisor_skips_invalid_json_response(tmp_path: Path, monkeypatch) -> None:
    job_root = ensure_dir(tmp_path / "work" / "jobs" / "sample")
    artifacts_dir = ensure_dir(job_root / "artifacts")
    write_json(
        artifacts_dir / "source_analysis.json",
        {"detected_bpm": 120, "detected_drumset": "Standard"},
    )
    write_json(
        artifacts_dir / "sections_plan.json",
        {"sections": [], "warnings": [], "total_bars": 4},
    )

    fake_openai = ModuleType("openai")
    fake_openai.OpenAI = object
    monkeypatch.setitem(sys.modules, "openai", fake_openai)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    context = StageContext(
        project_root=tmp_path,
        job_root=job_root,
        runner=SubprocessRunner(),
        skills={},
        logger=logging.getLogger("test.openai.invalid_json"),
    )
    job = SongJob(id="sample", input_path="song.wav", output_dir=str(job_root))
    agent = OpenAIAdvisorAgent()
    monkeypatch.setattr(
        agent.advisor,
        "_create_response",
        lambda *args, **kwargs: type("Response", (), {"output_text": "{not-json"})(),
    )

    record = asyncio.run(agent.run(job, context))

    assert record.status == "skipped"
    assert "invalid JSON" in record.warnings[0]


def test_openai_advisor_normalizes_recommended_drumset(tmp_path: Path, monkeypatch) -> None:
    job_root = ensure_dir(tmp_path / "work" / "jobs" / "sample")
    artifacts_dir = ensure_dir(job_root / "artifacts")
    write_json(
        artifacts_dir / "source_analysis.json",
        {
            "detected_bpm": 120,
            "detected_drumset": "Standard",
            "candidate_drumsets": ["Rock", "Standard"],
            "detected_style": "pop_rock",
        },
    )
    write_json(
        artifacts_dir / "sections_plan.json",
        {"sections": [], "warnings": [], "total_bars": 4},
    )

    fake_openai = ModuleType("openai")
    fake_openai.OpenAI = object
    monkeypatch.setitem(sys.modules, "openai", fake_openai)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    context = StageContext(
        project_root=tmp_path,
        job_root=job_root,
        runner=SubprocessRunner(),
        skills={},
        logger=logging.getLogger("test.openai.normalize"),
    )
    job = SongJob(id="sample", input_path="song.wav", output_dir=str(job_root))
    agent = OpenAIAdvisorAgent()
    monkeypatch.setattr(
        agent.advisor,
        "_create_response",
        lambda *args, **kwargs: type(
            "Response",
            (),
            {
                "output_text": json.dumps(
                    {
                        "genre": "rock",
                        "recommended_drumset_preset": "Rock 1",
                        "confidence": 0.9,
                        "arrangement_summary": "Use a tighter rock kit.",
                        "operator_notes": ["Lean on a stronger backbeat."],
                        "section_notes": {},
                    }
                )
            },
        )(),
    )

    record = asyncio.run(agent.run(job, context))

    assert record.status == "success"
    assert "normalized" in record.warnings[0]
    payload = json.loads((artifacts_dir / "openai_arrangement.json").read_text(encoding="utf-8"))
    assert payload["recommended_drumset_preset"] == "Rock"
