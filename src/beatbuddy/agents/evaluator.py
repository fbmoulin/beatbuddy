from __future__ import annotations

from pathlib import Path

from beatbuddy.agents.base import StageContext
from beatbuddy.models import ArtifactRecord, EvaluationReport, SongJob, utc_now_iso
from beatbuddy.store import load_artifact, read_json, write_model


class EvaluatorAgent:
    name = "evaluator"

    def run(self, job: SongJob, context: StageContext) -> ArtifactRecord:
        quantizer_record = load_artifact(context.project_root, job.id, "midi_quantizer")
        segmenter_record = load_artifact(context.project_root, job.id, "structure_segmenter")
        exporter_record = load_artifact(context.project_root, job.id, "bb_export_assistant")

        generated_files: list[str] = []
        for record in [quantizer_record, segmenter_record, exporter_record]:
            if record:
                generated_files.extend(record.output_paths)

        report = EvaluationReport(
            quantization_stats=quantizer_record.metrics if quantizer_record else {},
            structural_warnings=segmenter_record.warnings if segmenter_record else [],
            export_readiness=bool(exporter_record and all(Path(path).exists() for path in exporter_record.output_paths)),
            generated_files=generated_files,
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
        ]
        if report.structural_warnings:
            lines.append("- Structural warnings:")
            for warning in report.structural_warnings:
                lines.append(f"  - {warning}")
        else:
            lines.append("- Structural warnings: none")
        lines.append("- Generated files:")
        for item in report.generated_files:
            lines.append(f"  - {item}")
        return "\n".join(lines) + "\n"
