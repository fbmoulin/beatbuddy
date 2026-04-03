from __future__ import annotations

import asyncio
import re
import time
from collections.abc import Iterable
from pathlib import Path

import yaml

from beatbuddy.agents.audio_ingest import AudioIngestAgent
from beatbuddy.agents.base import StageAgent, StageContext
from beatbuddy.agents.bb_export_assistant import BeatBuddyExportAssistantAgent
from beatbuddy.agents.drum_transcription import DrumTranscriptionAgent
from beatbuddy.agents.drumset_mapper import DrumsetMapperAgent
from beatbuddy.agents.evaluator import EvaluatorAgent
from beatbuddy.agents.midi_quantizer import MidiQuantizerAgent
from beatbuddy.agents.openai_advisor import OpenAIAdvisorAgent
from beatbuddy.agents.source_separation import SourceSeparationAgent
from beatbuddy.agents.structure_segmenter import StructureSegmenterAgent
from beatbuddy.logging_utils import build_job_logger, close_job_logger
from beatbuddy.models import ArtifactRecord, SkillDefinition, SongJob, utc_now_iso
from beatbuddy.reference import (
    DEFAULT_DRUMSET_PRESET,
    canonicalize_drumset_name,
    canonicalize_song_category_name,
)
from beatbuddy.shell import Runner, SubprocessRunner
from beatbuddy.store import (
    artifact_file,
    calculate_file_hash,
    ensure_dir,
    job_file,
    job_root,
    load_artifact,
    load_job,
    read_model,
    write_model,
)
from beatbuddy.validation import validate_json_file, validate_midi_file

STAGE_SEQUENCE = [
    "audio_ingest",
    "source_separation",
    "drum_transcription",
    "midi_quantizer",
    "drumset_mapper",
    "structure_segmenter",
    "openai_advisor",
    "bb_export_assistant",
    "evaluator",
]

STAGE_PREREQUISITES: dict[str, list[str]] = {
    "audio_ingest": [],
    "source_separation": ["audio_ingest"],
    "drum_transcription": ["source_separation"],
    "midi_quantizer": ["drum_transcription"],
    "drumset_mapper": ["midi_quantizer"],
    "structure_segmenter": ["audio_ingest", "drumset_mapper"],
    "openai_advisor": ["audio_ingest", "structure_segmenter"],
    "bb_export_assistant": ["drumset_mapper", "structure_segmenter"],
    "evaluator": ["audio_ingest", "midi_quantizer", "structure_segmenter", "bb_export_assistant"],
}


def slugify(value: str) -> str:
    normalized = re.sub(r"[^a-zA-Z0-9]+", "-", value).strip("-").lower()
    return normalized or "job"


class Orchestrator:
    def __init__(self, project_root: Path, runner: Runner | None = None) -> None:
        self.project_root = project_root
        self.runner = runner or SubprocessRunner()
        self.skills = self._load_skills()
        self.stage_registry: dict[str, StageAgent] = {
            "audio_ingest": AudioIngestAgent(),
            "source_separation": SourceSeparationAgent(),
            "drum_transcription": DrumTranscriptionAgent(),
            "midi_quantizer": MidiQuantizerAgent(),
            "drumset_mapper": DrumsetMapperAgent(),
            "structure_segmenter": StructureSegmenterAgent(),
            "openai_advisor": OpenAIAdvisorAgent(),
            "bb_export_assistant": BeatBuddyExportAssistantAgent(),
            "evaluator": EvaluatorAgent(),
        }

    def create_job(
        self,
        input_path: Path,
        target_bpm: float | None = None,
        drumset_preset: str = DEFAULT_DRUMSET_PRESET,
        drumset_locked: bool = False,
        preferred_song_category: str | None = None,
        song_category_locked: bool = False,
        source_separator: str = "demucs",
        job_id: str | None = None,
        openai_model: str = "gpt-5-mini",
        openai_enabled: bool = True,
        export_mode: str = "multi-part",
        humanize: bool = False,
        humanize_strength: float = 0.5,
    ) -> SongJob:
        resolved_job_id = job_id or slugify(input_path.stem)
        output_dir = job_root(self.project_root, resolved_job_id)
        job = SongJob(
            id=resolved_job_id,
            input_path=str(input_path.resolve()),
            output_dir=str(output_dir),
            target_bpm=target_bpm,
            drumset_preset=canonicalize_drumset_name(
                self.project_root,
                drumset_preset,
                fallback=DEFAULT_DRUMSET_PRESET,
            ),
            drumset_locked=drumset_locked,
            preferred_song_category=(
                canonicalize_song_category_name(
                    self.project_root,
                    preferred_song_category,
                )
                if preferred_song_category
                else None
            ),
            song_category_locked=song_category_locked,
            source_separator=source_separator,
            openai_model=openai_model,
            openai_enabled=openai_enabled,
            export_mode=export_mode,
            humanize=humanize,
            humanize_strength=humanize_strength,
        )
        write_model(job_file(self.project_root, job.id), job)
        return job

    def register_job(self, job: SongJob) -> SongJob:
        # Force refresh output_dir based on current project_root for portability
        output_dir = job_root(self.project_root, job.id)
        job = job.model_copy(update={"output_dir": str(output_dir)})
        if job.preferred_song_category:
            job = job.model_copy(
                update={
                    "preferred_song_category": canonicalize_song_category_name(
                        self.project_root,
                        job.preferred_song_category,
                    )
                }
            )
        ensure_dir(output_dir)
        write_model(job_file(self.project_root, job.id), job)
        return job

    def load_job_manifest(self, manifest_path: Path) -> SongJob:
        manifest_job = read_model(manifest_path, SongJob)
        # Try to resolve input_path relative to manifest if it does not exist as absolute
        input_path = Path(manifest_job.input_path)
        if not input_path.exists():
            relative_input = manifest_path.parent / input_path.name
            if relative_input.exists():
                input_path = relative_input

        normalized = manifest_job.model_copy(
            update={
                "input_path": str(input_path.resolve()),
                "output_dir": str(job_root(self.project_root, manifest_job.id)),
            }
        )
        return self.register_job(normalized)

    def load_job(self, job_id: str) -> SongJob:
        return load_job(self.project_root, job_id)

    def run_job(self, job: SongJob, stages: Iterable[str] | None = None) -> list[ArtifactRecord]:
        return asyncio.run(self.run_job_async(job, stages))

    async def run_job_async(
        self,
        job: SongJob,
        stages: Iterable[str] | None = None,
    ) -> list[ArtifactRecord]:
        chosen_stages = self._expand_stage_dependencies(list(stages) if stages else STAGE_SEQUENCE)
        job_root_path = ensure_dir(Path(job.output_dir))
        logger = build_job_logger(job_root_path, job.id)
        logger.info(
            "Job started",
            extra={"job_id": job.id, "total_stages": len(chosen_stages), "stages": chosen_stages},
        )
        records: list[ArtifactRecord] = []
        try:
            for stage_name in chosen_stages:
                records.append(await self.run_stage_async(job, stage_name, logger=logger))

            success_count = sum(1 for r in records if r.status == "success")
            logger.info(
                "Job completed",
                extra={"job_id": job.id, "success_count": success_count, "total": len(records)},
            )
            return records
        finally:
            close_job_logger(logger)

    def run_stage(self, job: SongJob, stage_name: str) -> ArtifactRecord:
        return asyncio.run(self.run_stage_async(job, stage_name))

    async def run_stage_async(
        self,
        job: SongJob,
        stage_name: str,
        logger: object | None = None,
    ) -> ArtifactRecord:
        for prerequisite in STAGE_PREREQUISITES.get(stage_name, []):
            await self.run_stage_async(job, prerequisite, logger=logger)

        prior = load_artifact(self.project_root, job.id, stage_name)
        job_root_path = ensure_dir(Path(job.output_dir))

        # Use provided logger or create a temporary one (for single stage runs)
        should_close = False
        if logger is None:
            logger = build_job_logger(job_root_path, job.id)
            should_close = True

        try:
            # 1. Calculate input hash for cache validation
            current_input_hash = None
            if stage_name == "audio_ingest":
                current_input_hash = calculate_file_hash(Path(job.input_path))
            else:
                # For other stages, hash the main output of their primary prerequisite
                prereqs = STAGE_PREREQUISITES.get(stage_name, [])
                if prereqs:
                    main_prereq = load_artifact(self.project_root, job.id, prereqs[0])
                    if main_prereq and main_prereq.output_paths:
                        current_input_hash = calculate_file_hash(Path(main_prereq.output_paths[0]))

            if (
                prior
                and prior.status == "success"
                and all(Path(path).exists() for path in prior.output_paths)
                and (current_input_hash is None or prior.input_hash == current_input_hash)
            ):
                logger.info(
                    "Skipping stage because cached artifacts are valid",
                    extra={"job_id": job.id, "stage": stage_name, "status": "skipped"},
                )
                return prior.model_copy(update={"status": "skipped", "finished_at": utc_now_iso()})

            context = StageContext(
                project_root=self.project_root,
                job_root=job_root_path,
                runner=self.runner,
                skills=self.skills,
                logger=logger,
            )
            agent = self.stage_registry[stage_name]
            started = time.perf_counter()
            logger.info(
                "Starting stage",
                extra={"job_id": job.id, "stage": stage_name, "status": "running"},
            )
            record = await agent.run(job, context)
            record.finished_at = utc_now_iso()
            record.input_hash = current_input_hash

            # NEW: Post-stage artifact validation
            if record.status == "success":
                for path_str in record.output_paths:
                    path = Path(path_str)
                    if path.suffix.lower() == ".mid":
                        await asyncio.to_thread(validate_midi_file, path)
                    elif path.suffix.lower() == ".json":
                        await asyncio.to_thread(validate_json_file, path)

            logger.info(
                "Finished stage",
                extra={
                    "job_id": job.id,
                    "stage": stage_name,
                    "status": record.status,
                    "duration_seconds": round(time.perf_counter() - started, 3),
                },
            )
            write_model(artifact_file(self.project_root, job.id, stage_name), record)
            return record
        finally:
            if should_close:
                close_job_logger(logger)

    def evaluate(self, job_id: str) -> ArtifactRecord:
        return asyncio.run(self.evaluate_async(job_id))

    async def evaluate_async(self, job_id: str) -> ArtifactRecord:
        return await self.run_stage_async(self.load_job(job_id), "evaluator")

    def _load_skills(self) -> dict[str, SkillDefinition]:
        skills_dir = self.project_root / "configs" / "skills"
        definitions: dict[str, SkillDefinition] = {}
        if skills_dir.exists():
            for path in sorted(skills_dir.glob("*.yaml")):
                payload = yaml.safe_load(path.read_text(encoding="utf-8"))
                skill = SkillDefinition.model_validate(payload)
                definitions[skill.name] = skill
        return definitions

    def _expand_stage_dependencies(self, target_stages: list[str]) -> list[str]:
        expanded = set()
        requested = set(target_stages)

        def visit(stage_name: str) -> None:
            if stage_name in expanded:
                return
            for prerequisite in STAGE_PREREQUISITES.get(stage_name, []):
                visit(prerequisite)
            expanded.add(stage_name)

        for stage_name in target_stages:
            visit(stage_name)

        return [stage for stage in STAGE_SEQUENCE if stage in expanded or stage in requested]
