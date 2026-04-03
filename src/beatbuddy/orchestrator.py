from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

import yaml

from beatbuddy.agents.audio_ingest import AudioIngestAgent
from beatbuddy.agents.base import StageAgent, StageContext
from beatbuddy.agents.bb_export_assistant import BeatBuddyExportAssistantAgent
from beatbuddy.agents.drum_transcription import DrumTranscriptionAgent
from beatbuddy.agents.drumset_mapper import DrumsetMapperAgent
from beatbuddy.agents.evaluator import EvaluatorAgent
from beatbuddy.agents.midi_quantizer import MidiQuantizerAgent
from beatbuddy.agents.source_separation import SourceSeparationAgent
from beatbuddy.agents.structure_segmenter import StructureSegmenterAgent
from beatbuddy.models import ArtifactRecord, SkillDefinition, SongJob, utc_now_iso
from beatbuddy.shell import Runner, SubprocessRunner
from beatbuddy.store import (
    artifact_file,
    ensure_dir,
    job_file,
    job_root,
    load_artifact,
    load_job,
    read_model,
    write_model,
)

STAGE_SEQUENCE = [
    "audio_ingest",
    "source_separation",
    "drum_transcription",
    "midi_quantizer",
    "drumset_mapper",
    "structure_segmenter",
    "bb_export_assistant",
    "evaluator",
]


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
            "bb_export_assistant": BeatBuddyExportAssistantAgent(),
            "evaluator": EvaluatorAgent(),
        }

    def create_job(
        self,
        input_path: Path,
        target_bpm: float | None = None,
        drumset_preset: str = "GM Standard",
        source_separator: str = "demucs",
        job_id: str | None = None,
    ) -> SongJob:
        resolved_job_id = job_id or slugify(input_path.stem)
        output_dir = job_root(self.project_root, resolved_job_id)
        job = SongJob(
            id=resolved_job_id,
            input_path=str(input_path.resolve()),
            output_dir=str(output_dir),
            target_bpm=target_bpm,
            drumset_preset=drumset_preset,
            source_separator=source_separator,
        )
        write_model(job_file(self.project_root, job.id), job)
        return job

    def register_job(self, job: SongJob) -> SongJob:
        output_dir = Path(job.output_dir)
        if not output_dir.is_absolute():
            output_dir = job_root(self.project_root, job.id)
            job = job.model_copy(update={"output_dir": str(output_dir)})
        ensure_dir(output_dir)
        write_model(job_file(self.project_root, job.id), job)
        return job

    def load_job_manifest(self, manifest_path: Path) -> SongJob:
        manifest_job = read_model(manifest_path, SongJob)
        normalized = manifest_job.model_copy(
            update={
                "input_path": str(Path(manifest_job.input_path).resolve()),
                "output_dir": str(job_root(self.project_root, manifest_job.id)),
            }
        )
        return self.register_job(normalized)

    def load_job(self, job_id: str) -> SongJob:
        return load_job(self.project_root, job_id)

    def run_job(self, job: SongJob, stages: Iterable[str] | None = None) -> list[ArtifactRecord]:
        chosen_stages = list(stages) if stages else STAGE_SEQUENCE
        return [self.run_stage(job, stage_name) for stage_name in chosen_stages]

    def run_stage(self, job: SongJob, stage_name: str) -> ArtifactRecord:
        prior = load_artifact(self.project_root, job.id, stage_name)
        if prior and prior.status == "success" and all(Path(path).exists() for path in prior.output_paths):
            return prior.model_copy(update={"status": "skipped", "finished_at": utc_now_iso()})

        context = StageContext(
            project_root=self.project_root,
            job_root=ensure_dir(Path(job.output_dir)),
            runner=self.runner,
            skills=self.skills,
        )
        agent = self.stage_registry[stage_name]
        record = agent.run(job, context)
        record.finished_at = utc_now_iso()
        write_model(artifact_file(self.project_root, job.id, stage_name), record)
        return record

    def evaluate(self, job_id: str) -> ArtifactRecord:
        return self.run_stage(self.load_job(job_id), "evaluator")

    def _load_skills(self) -> dict[str, SkillDefinition]:
        skills_dir = self.project_root / "configs" / "skills"
        definitions: dict[str, SkillDefinition] = {}
        for path in sorted(skills_dir.glob("*.yaml")):
            payload = yaml.safe_load(path.read_text(encoding="utf-8"))
            skill = SkillDefinition.model_validate(payload)
            definitions[skill.name] = skill
        return definitions
