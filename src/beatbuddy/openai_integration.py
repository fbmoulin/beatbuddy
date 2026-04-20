from __future__ import annotations

import asyncio
import json
import os
from json import JSONDecodeError
from pathlib import Path
from typing import Any

from tenacity import retry, stop_after_attempt, wait_exponential

from beatbuddy.models import OpenAIArrangementAdvice, SongJob
from beatbuddy.reference import available_drumsets, canonicalize_drumset_name


class OpenAIAdvisor:
    """Optional OpenAI-backed advisor for metadata and arrangement hints."""

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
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
            raise  # Reraise for tenacity retry

        def _ensure_dict(val):
            return val if isinstance(val, dict) else {}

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
            section_notes=_ensure_dict(parsed.get("section_notes", {})),
            semantic_map=_ensure_dict(parsed.get("semantic_map", {})),
        )
        if parsed.get("recommended_drumset_preset") != advice.recommended_drumset_preset:
            warnings.append(
                "OpenAI drumset recommendation was normalized to a known BeatBuddy preset."
            )
        return advice, warnings

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=6),
        reraise=False,
    )
    async def predict_ingest_metadata(self, filename: str, project_root: Path) -> dict[str, Any]:
        """Infer style and drumset from filename before audio processing."""
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            return {}
        try:
            from openai import OpenAI

            client = OpenAI(api_key=api_key)
            allowed = available_drumsets(project_root)
            response = await asyncio.to_thread(
                client.chat.completions.create,
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a music metadata expert. Return JSON with keys: "
                            "style, recommended_drumset (must be from the list)."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Filename: {filename}\nAllowed kits: {allowed}",
                    },
                ],
                response_format={"type": "json_object"},
            )
            return json.loads(response.choices[0].message.content)
        except Exception:
            return {}

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=1, min=2, max=4),
        reraise=False,
    )
    async def suggest_smart_mapping(
        self,
        note_distribution: dict[int, int],
        style: str,
    ) -> dict[int, int]:
        """Suggest MIDI remapping based on note frequency and style."""
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            return {}
        try:
            from openai import OpenAI

            client = OpenAI(api_key=api_key)
            response = await asyncio.to_thread(
                client.chat.completions.create,
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a MIDI engineer. Return a JSON map of "
                            "{source_note: target_note} to fix common drum transcription "
                            "misplacements for the given style."
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            f"Style: {style}\n"
                            f"Note Distribution (note:count): {note_distribution}"
                        ),
                    },
                ],
                response_format={"type": "json_object"},
            )
            mapping = json.loads(response.choices[0].message.content)
            return {int(k): int(v) for k, v in mapping.items() if str(k).isdigit()}
        except Exception:
            return {}

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=1, min=2, max=4),
        reraise=False,
    )
    async def critique_result(
        self,
        job: SongJob,
        quantization_stats: dict[str, Any],
        export_manifest: dict[str, Any],
    ) -> str | None:
        """Provide a qualitative AI critique of the final pipeline output."""
        if not job.openai_enabled:
            return None

        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            return None

        try:
            from openai import OpenAI
        except ImportError:
            return None

        payload = {
            "quantization": quantization_stats,
            "manifest": export_manifest,
            "humanization_params": {
                "enabled": job.humanize,
                "strength": job.humanize_strength,
            },
        }

        try:
            client = OpenAI(api_key=api_key)
            response = await asyncio.to_thread(
                client.chat.completions.create,
                model=job.openai_model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a professional music producer reviewing a drum MIDI "
                            "transcription for the BeatBuddy pedal. Provide a 2-3 sentence "
                            "qualitative critique focusing on rhythmic integrity and musicality."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Review this output data: {json.dumps(payload)}",
                    },
                ],
                max_tokens=150,
            )
            return response.choices[0].message.content.strip()
        except Exception:
            return "AI critique unavailable."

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
                        "Return only valid JSON with keys: genre, "
                        "recommended_drumset_preset, confidence, arrangement_summary, "
                        "operator_notes, section_notes, semantic_map. "
                        "The semantic_map should map bar ranges (e.g., \"1-8\") "
                        "to musical labels (e.g., \"Verse\", \"Chorus\", \"Bridge\") "
                        "based on the provided density counts. "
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
