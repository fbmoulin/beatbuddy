from __future__ import annotations

import asyncio
import json
import os
from json import JSONDecodeError
from pathlib import Path
from typing import Any

from beatbuddy.models import OpenAIArrangementAdvice, SongJob
from beatbuddy.reference import available_drumsets, canonicalize_drumset_name


class OpenAIAdvisor:
    """Optional OpenAI-backed advisor for metadata and arrangement hints."""

    async def analyze(
        self,
        job: SongJob,
        source_analysis: dict[str, Any],
        sections_plan: dict[str, Any],
        project_root: Path,
    ) -> tuple[OpenAIArrangementAdvice | None, list[str]]:
        warnings: list[str] = []
        if not job.openai_enabled:
            warnings.append("OpenAI advisor disabled in job configuration.")
            return None, warnings

        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            warnings.append("OPENAI_API_KEY not set; OpenAI advisor skipped.")
            return None, warnings

        try:
            from openai import OpenAI
        except ImportError:
            warnings.append(
                "openai package not installed; install with `pip install -e .[openai]`."
            )
            return None, warnings

        allowed_drumsets = available_drumsets(project_root)
        fallback_drumset = canonicalize_drumset_name(
            project_root,
            job.drumset_preset,
            fallback=job.drumset_preset,
        )
        payload = {
            "job": {
                "id": job.id,
                "input_path": job.input_path,
                "target_bpm": job.target_bpm,
                "fallback_drumset": fallback_drumset,
                "drumset_locked": job.drumset_locked,
            },
            "source_analysis": source_analysis,
            "sections_plan": sections_plan,
            "beatbuddy_reference": {
                "allowed_drumsets": allowed_drumsets,
                "candidate_drumsets": source_analysis.get("candidate_drumsets", []),
                "detected_style": source_analysis.get("detected_style"),
                "detected_drumset": source_analysis.get("detected_drumset"),
            },
        }

        try:
            response = await asyncio.to_thread(
                self._create_response,
                OpenAI,
                api_key,
                job.openai_model,
                payload,
            )
            text = getattr(response, "output_text", "") or self._extract_text(response)
            parsed = json.loads(text)
        except JSONDecodeError:
            warnings.append("OpenAI advisor returned invalid JSON; skipping optional advice.")
            return None, warnings
        except Exception as exc:
            warnings.append(f"OpenAI advisor request failed: {exc}")
            return None, warnings

        advice = OpenAIArrangementAdvice(
            model=job.openai_model,
            genre=parsed.get("genre"),
            recommended_drumset_preset=canonicalize_drumset_name(
                project_root,
                parsed.get("recommended_drumset_preset"),
                fallback=fallback_drumset,
            ),
            confidence=float(parsed.get("confidence", 0.0) or 0.0),
            arrangement_summary=parsed.get("arrangement_summary", ""),
            operator_notes=list(parsed.get("operator_notes", [])),
            section_notes=dict(parsed.get("section_notes", {})),
            semantic_map=dict(parsed.get("semantic_map", {})),
        )
        if parsed.get("recommended_drumset_preset") != advice.recommended_drumset_preset:
            warnings.append(
                "OpenAI drumset recommendation was normalized to a known BeatBuddy preset."
            )
        return advice, warnings

    def _create_response(
        self,
        client_factory: Any,
        api_key: str,
        model: str,
        payload: dict[str, Any],
    ) -> Any:
        client = client_factory(api_key=api_key)
        return client.responses.create(
            model=model,
            input=[
                {
                    "role": "system",
                    "content": (
                        "You are a BeatBuddy drum arrangement advisor. "
                        "Return only valid JSON with keys: genre, recommended_drumset_preset, "
                        "confidence, arrangement_summary, operator_notes, section_notes, semantic_map. "
                        "The semantic_map should map bar ranges (e.g., \"1-8\") to musical labels "
                        "(e.g., \"Verse\", \"Chorus\", \"Bridge\") based on the provided density counts. "
                        "Use only the BeatBuddy drumsets listed in "
                        "beatbuddy_reference.allowed_drumsets. "
                        "Prefer beatbuddy_reference.candidate_drumsets when they fit "
                        "the detected style. "
                        "If uncertain, keep confidence low and preserve the fallback drumset."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        "Analyze this BeatBuddy job and return JSON only:\n"
                        f"{json.dumps(payload, indent=2)}"
                    ),
                },
            ],
            text={"format": {"type": "json_object"}},
        )

    def _extract_text(self, response: Any) -> str:
        output = getattr(response, "output", None) or []
        collected: list[str] = []
        for item in output:
            for content in getattr(item, "content", []) or []:
                text = getattr(content, "text", None)
                if text:
                    collected.append(text)
        return "\n".join(collected)
