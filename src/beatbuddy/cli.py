from __future__ import annotations

import argparse
from pathlib import Path

from beatbuddy.orchestrator import Orchestrator, STAGE_SEQUENCE


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="beatbuddy")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init-job", help="Create a persisted song_job.json without executing stages.")
    init_parser.add_argument("input_file")
    init_parser.add_argument("--job-id", default=None)
    init_parser.add_argument("--target-bpm", type=float, default=None)
    init_parser.add_argument("--drumset-preset", default="GM Standard")
    init_parser.add_argument("--source-separator", choices=["demucs", "spleeter"], default="demucs")

    run_parser = subparsers.add_parser("run", help="Create and execute a full job.")
    run_parser.add_argument("input_file", nargs="?")
    run_parser.add_argument("--job-file", default=None)
    run_parser.add_argument("--job-id", default=None)
    run_parser.add_argument("--target-bpm", type=float, default=None)
    run_parser.add_argument("--drumset-preset", default="GM Standard")
    run_parser.add_argument("--source-separator", choices=["demucs", "spleeter"], default="demucs")

    stage_parser = subparsers.add_parser("stage", help="Run a single stage for an existing job.")
    stage_parser.add_argument("stage", choices=STAGE_SEQUENCE)
    stage_parser.add_argument("--job", required=True)

    evaluate_parser = subparsers.add_parser("evaluate", help="Regenerate evaluation outputs.")
    evaluate_parser.add_argument("--job", required=True)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    orchestrator = Orchestrator(project_root=Path.cwd())

    if args.command == "init-job":
        job = orchestrator.create_job(
            input_path=Path(args.input_file),
            target_bpm=args.target_bpm,
            drumset_preset=args.drumset_preset,
            source_separator=args.source_separator,
            job_id=args.job_id,
        )
        print(f"job_id={job.id}")
        print(f"job_file={Path(job.output_dir) / 'song_job.json'}")
        return

    if args.command == "run":
        if args.job_file:
            job = orchestrator.load_job_manifest(Path(args.job_file))
        else:
            if not args.input_file:
                parser.error("run requires either <input_file> or --job-file")
            job = orchestrator.create_job(
                input_path=Path(args.input_file),
                target_bpm=args.target_bpm,
                drumset_preset=args.drumset_preset,
                source_separator=args.source_separator,
                job_id=args.job_id,
            )
        records = orchestrator.run_job(job)
        print(f"job_id={job.id}")
        for record in records:
            print(f"{record.stage}: {record.status}")
        return

    if args.command == "stage":
        job = orchestrator.load_job(args.job)
        record = orchestrator.run_stage(job, args.stage)
        print(f"{record.stage}: {record.status}")
        return

    if args.command == "evaluate":
        record = orchestrator.evaluate(args.job)
        print(f"{record.stage}: {record.status}")


if __name__ == "__main__":
    main()
