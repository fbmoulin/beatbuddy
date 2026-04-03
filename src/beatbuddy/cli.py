from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from beatbuddy.orchestrator import STAGE_SEQUENCE, Orchestrator
from beatbuddy.reference import DEFAULT_DRUMSET_PRESET


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="beatbuddy")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser(
        "init-job",
        help="Create a persisted song_job.json without executing stages.",
    )
    init_parser.add_argument("input_file")
    init_parser.add_argument("--job-id", default=None)
    init_parser.add_argument("--target-bpm", type=float, default=None)
    init_parser.add_argument("--drumset-preset", default=DEFAULT_DRUMSET_PRESET)
    init_parser.add_argument("--preferred-song-category", default=None)
    init_parser.add_argument("--lock-song-category", action="store_true")
    init_parser.add_argument("--source-separator", choices=["demucs", "spleeter"], default="demucs")
    init_parser.add_argument("--openai-model", default="gpt-5-mini")
    init_parser.add_argument("--disable-openai", action="store_true")

    run_parser = subparsers.add_parser("run", help="Create and execute a full job.")
    run_parser.add_argument("input_file", nargs="?")
    run_parser.add_argument("--job-file", default=None)
    run_parser.add_argument("--job-id", default=None)
    run_parser.add_argument("--target-bpm", type=float, default=None)
    run_parser.add_argument("--drumset-preset", default=DEFAULT_DRUMSET_PRESET)
    run_parser.add_argument("--preferred-song-category", default=None)
    run_parser.add_argument("--lock-song-category", action="store_true")
    run_parser.add_argument("--source-separator", choices=["demucs", "spleeter"], default="demucs")
    run_parser.add_argument("--openai-model", default="gpt-5-mini")
    run_parser.add_argument("--disable-openai", action="store_true")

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
            drumset_locked=args.drumset_preset != DEFAULT_DRUMSET_PRESET,
            preferred_song_category=args.preferred_song_category,
            song_category_locked=args.lock_song_category,
            source_separator=args.source_separator,
            job_id=args.job_id,
            openai_model=args.openai_model,
            openai_enabled=not args.disable_openai,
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
                drumset_locked=args.drumset_preset != DEFAULT_DRUMSET_PRESET,
                preferred_song_category=args.preferred_song_category,
                song_category_locked=args.lock_song_category,
                source_separator=args.source_separator,
                job_id=args.job_id,
                openai_model=args.openai_model,
                openai_enabled=not args.disable_openai,
            )
        records = asyncio.run(orchestrator.run_job_async(job))
        print(f"job_id={job.id}")
        for record in records:
            print(f"{record.stage}: {record.status}")
        return

    if args.command == "stage":
        job = orchestrator.load_job(args.job)
        record = asyncio.run(orchestrator.run_stage_async(job, args.stage))
        print(f"{record.stage}: {record.status}")
        return

    if args.command == "evaluate":
        record = asyncio.run(orchestrator.evaluate_async(args.job))
        print(f"{record.stage}: {record.status}")


if __name__ == "__main__":
    main()
