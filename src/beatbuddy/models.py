from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

StageStatus = Literal["pending", "running", "success", "failed", "skipped"]
JobRunStatus = Literal["running", "completed", "failed"]
ExportMode = Literal["multi-part", "opb"]


def utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


class SongJob(BaseModel):
    id: str
    input_path: str
    output_dir: str
    source_separator: Literal["demucs", "spleeter"] = "demucs"
    transcription_backend: Literal["omnizart", "mt3"] = "mt3"
    target_bpm: float | None = None
    drumset_preset: str = "Standard"
    drumset_locked: bool = False
    preferred_song_category: str | None = None
    song_category_locked: bool = False
    export_mode: ExportMode = "multi-part"
    humanize: bool = False
    humanize_strength: float = 0.5
    openai_enabled: bool = True
    openai_model: str = "gpt-5-mini"
    created_at: str = Field(default_factory=utc_now_iso)


class ArtifactRecord(BaseModel):
    stage: str
    status: StageStatus
    input_paths: list[str] = Field(default_factory=list)
    input_hash: str | None = None
    output_paths: list[str] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    started_at: str = Field(default_factory=utc_now_iso)
    finished_at: str | None = None


class SectionArtifact(BaseModel):
    name: str
    start_bar: int
    end_bar: int
    midi_path: str | None = None
    beatbuddy_role: str
    requires_crash: bool = False
    semantic_label: str | None = None


class ExportManifest(BaseModel):
    song_name: str
    bpm: float
    drumset_name: str
    ordered_sections: list[SectionArtifact]
    expected_song_parts: list[str]
    genre: str | None = None
    suggested_song_category: str | None = None
    candidate_song_categories: list[str] = Field(default_factory=list)
    ai_recommendation: dict[str, Any] = Field(default_factory=dict)


class EvaluationReport(BaseModel):
    onset_f1: dict[str, float | None] = Field(
        default_factory=lambda: {"kick": None, "snare": None, "hihat": None}
    )
    quantization_stats: dict[str, Any] = Field(default_factory=dict)
    structural_warnings: list[str] = Field(default_factory=list)
    export_readiness: bool = False
    generated_files: list[str] = Field(default_factory=list)
    ai_summary: dict[str, Any] = Field(default_factory=dict)
    ai_critique: str | None = None
    detected_style: str | None = None
    segmenter_profile: dict[str, Any] = Field(default_factory=dict)
    recommended_categories: list[str] = Field(default_factory=list)
    recommended_drumsets: list[str] = Field(default_factory=list)
    selected_drumset: str | None = None
    suggested_song_category: str | None = None
    song_category_source: str | None = None


class OpenAIArrangementAdvice(BaseModel):
    model: str
    genre: str | None = None
    recommended_drumset_preset: str | None = None
    confidence: float = 0.0
    arrangement_summary: str = ""
    operator_notes: list[str] = Field(default_factory=list)
    section_notes: dict[str, str] = Field(default_factory=dict)
    semantic_map: dict[str, str] = Field(default_factory=dict)


class SkillDefinition(BaseModel):
    name: str
    responsibility: str
    inputs: list[str] = Field(default_factory=list)
    outputs: list[str] = Field(default_factory=list)
    recoverable_errors: list[str] = Field(default_factory=list)
    success_criteria: list[str] = Field(default_factory=list)


class CommandResult(BaseModel):
    command: list[str]
    returncode: int
    stdout: str = ""
    stderr: str = ""


class HealthResponse(BaseModel):
    status: str
    version: str


class CreateJobResponse(BaseModel):
    job_id: str


class JobSummary(BaseModel):
    id: str
    created_at: str
    input: str


class JobStatusResponse(BaseModel):
    job_id: str
    status: JobRunStatus
    progress_pct: float
    current_stage: str | None = None
    stages: dict[str, StageStatus]
