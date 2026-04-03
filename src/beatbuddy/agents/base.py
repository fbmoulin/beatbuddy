from __future__ import annotations

from dataclasses import dataclass
from logging import Logger
from pathlib import Path
from typing import Protocol

from beatbuddy.models import ArtifactRecord, SkillDefinition, SongJob
from beatbuddy.shell import Runner
from beatbuddy.store import ensure_dir


@dataclass(slots=True)
class StageContext:
    project_root: Path
    job_root: Path
    runner: Runner
    skills: dict[str, SkillDefinition]
    logger: Logger

    @property
    def artifacts_dir(self) -> Path:
        return ensure_dir(self.job_root / "artifacts")

    @property
    def midi_dir(self) -> Path:
        return ensure_dir(self.job_root / "midi")

    @property
    def stems_dir(self) -> Path:
        return ensure_dir(self.job_root / "stems")

    @property
    def sections_dir(self) -> Path:
        return ensure_dir(self.job_root / "sections")

    def skill(self, name: str) -> SkillDefinition | None:
        return self.skills.get(name)


class StageAgent(Protocol):
    name: str

    async def run(self, job: SongJob, context: StageContext) -> ArtifactRecord: ...
