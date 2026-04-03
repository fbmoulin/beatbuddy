from __future__ import annotations

import json
from pathlib import Path

from beatbuddy.agents.base import StageContext
from beatbuddy.models import ArtifactRecord, EvaluationReport, SongJob, utc_now_iso
from beatbuddy.openai_integration import OpenAIAdvisor
from beatbuddy.store import load_artifact, read_json, write_model


class EvaluatorAgent:
    name = "evaluator"

    async def run(self, job: SongJob, context: StageContext) -> ArtifactRecord:
        context.logger.info("Starting evaluator", extra={"stage": self.name})
        quantizer_record = load_artifact(context.project_root, job.id, "midi_quantizer")
        segmenter_record = load_artifact(context.project_root, job.id, "structure_segmenter")
        advisor_record = load_artifact(context.project_root, job.id, "openai_advisor")
        exporter_record = load_artifact(context.project_root, job.id, "bb_export_assistant")
        
        try:
            source_analysis = read_json(context.artifacts_dir / "source_analysis.json")
        except (FileNotFoundError, json.JSONDecodeError):
            source_analysis = {}
        try:
            sections_plan = read_json(context.artifacts_dir / "sections_plan.json")
        except (FileNotFoundError, json.JSONDecodeError):
            sections_plan = {}
        try:
            export_manifest = read_json(context.job_root / "export_manifest.json")
        except (FileNotFoundError, json.JSONDecodeError):
            export_manifest = {}

        generated_files: list[str] = []
        for record in [quantizer_record, segmenter_record, advisor_record, exporter_record]:
            if record:
                generated_files.extend(record.output_paths)

        # NEW: AI Qualitative Critique
        ai_critique = None
        if job.openai_enabled and quantizer_record and export_manifest:
            context.logger.info("Requesting AI qualitative critique", extra={"stage": self.name})
            advisor = OpenAIAdvisor()
            ai_critique = await advisor.critique_result(
                job,
                quantizer_record.metrics,
                export_manifest
            )

        report = EvaluationReport(
            quantization_stats=quantizer_record.metrics if quantizer_record else {},
            structural_warnings=segmenter_record.warnings if segmenter_record else [],
            export_readiness=bool(
                exporter_record
                and all(Path(path).exists() for path in exporter_record.output_paths)
            ),
            generated_files=generated_files,
            ai_summary=advisor_record.metrics if advisor_record else {},
            ai_critique=ai_critique,
            detected_style=source_analysis.get("detected_style"),
            segmenter_profile=sections_plan.get("segmenter_profile", {}),
            recommended_categories=list(sections_plan.get("recommended_categories", [])),
            recommended_drumsets=list(source_analysis.get("candidate_drumsets", [])),
            selected_drumset=export_manifest.get("drumset_name"),
            suggested_song_category=export_manifest.get("suggested_song_category"),
            song_category_source=export_manifest.get("ai_recommendation", {}).get(
                "selected_song_category_source"
            ),
        )
        report_json = context.job_root / "evaluation_report.json"
        write_model(report_json, report)
        report_md = context.job_root / "evaluation_report.md"
        report_md.write_text(self._to_markdown(report), encoding="utf-8")

        return ArtifactRecord(
            stage=self.name,
            status="success",
            input_paths=[],
            output_paths=[str(report_json), str(report_md)],
            metrics={"export_readiness": report.export_readiness},
            warnings=report.structural_warnings,
            started_at=utc_now_iso(),
        )

    def _to_markdown(self, report: EvaluationReport) -> str:
        lines = [
            "# Evaluation Report",
            "",
            f"- Export readiness: `{report.export_readiness}`",
            f"- Onset F1: `{report.onset_f1}`",
            f"- Quantization stats: `{report.quantization_stats}`",
            f"- Detected style: `{report.detected_style}`",
            f"- Segmenter profile: `{report.segmenter_profile}`",
            f"- Selected drumset: `{report.selected_drumset}`",
            f"- Suggested song category: `{report.suggested_song_category}`",
            f"- Song category source: `{report.song_category_source}`",
        ]
        
        if report.ai_critique:
            lines.extend([
                "",
                "## AI Musical Critique",
                report.ai_critique
            ])

        if report.structural_warnings:
            lines.extend(["", "## Structural warnings:"])
            for warning in report.structural_warnings:
                lines.append(f"- {warning}")
        
        lines.extend([
            "",
            "## Generated files:"
        ])
        for item in report.generated_files:
            lines.append(f"- {item}")
            
        return "\n".join(lines) + "\n"
