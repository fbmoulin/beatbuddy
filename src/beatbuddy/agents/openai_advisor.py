from __future__ import annotations

from beatbuddy.agents.base import StageContext
from beatbuddy.models import ArtifactRecord, SongJob, utc_now_iso
from beatbuddy.openai_integration import OpenAIAdvisor
from beatbuddy.store import read_json, write_model


class OpenAIAdvisorAgent:
    name = "openai_advisor"

    def __init__(self, advisor: OpenAIAdvisor | None = None) -> None:
        self.advisor = advisor or OpenAIAdvisor()

    async def run(self, job: SongJob, context: StageContext) -> ArtifactRecord:
        source_analysis = read_json(context.artifacts_dir / "source_analysis.json")
        sections_plan = read_json(context.artifacts_dir / "sections_plan.json")
        context.logger.info("Starting OpenAI advisor", extra={"stage": self.name})
        advice, warnings = await self.advisor.analyze(
            job,
            source_analysis,
            sections_plan,
            context.project_root,
        )
        output_path = context.artifacts_dir / "openai_arrangement.json"

        if advice is None:
            return ArtifactRecord(
                stage=self.name,
                status="skipped",
                input_paths=[
                    str(context.artifacts_dir / "source_analysis.json"),
                    str(context.artifacts_dir / "sections_plan.json"),
                ],
                output_paths=[],
                metrics={"enabled": False, "model": job.openai_model},
                warnings=warnings,
                started_at=utc_now_iso(),
            )

        write_model(output_path, advice)
        return ArtifactRecord(
            stage=self.name,
            status="success",
            input_paths=[
                str(context.artifacts_dir / "source_analysis.json"),
                str(context.artifacts_dir / "sections_plan.json"),
            ],
            output_paths=[str(output_path)],
            metrics={
                "enabled": True,
                "model": advice.model,
                "confidence": advice.confidence,
                "recommended_drumset_preset": advice.recommended_drumset_preset,
            },
            warnings=warnings,
            started_at=utc_now_iso(),
        )
