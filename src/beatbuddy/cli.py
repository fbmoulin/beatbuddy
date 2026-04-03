from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from beatbuddy.exceptions import BeatBuddyError
from beatbuddy.orchestrator import STAGE_SEQUENCE, Orchestrator
from beatbuddy.reference import DEFAULT_DRUMSET_PRESET


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="beatbuddy")
    subparsers = parser.add_subparsers(dest="command", required=True)

    def add_common_args(p: argparse.ArgumentParser) -> None:
        p.add_argument("--job-id", default=None)
        p.add_argument("--target-bpm", type=float, default=None)
        p.add_argument("--drumset-preset", default=DEFAULT_DRUMSET_PRESET)
        p.add_argument("--preferred-song-category", default=None)
        p.add_argument("--lock-song-category", action="store_true")
        p.add_argument("--source-separator", choices=["demucs", "spleeter"], default="demucs")
        p.add_argument("--openai-model", default="gpt-5-mini")
        p.add_argument("--disable-openai", action="store_true")
        p.add_argument("--opb", action="store_true", help="One-Press (OPB) export mode.")
        p.add_argument(
            "--humanize",
            action="store_true",
            help="Apply micro-timing jitter and velocity variation.",
        )
        p.add_argument(
            "--humanize-strength",
            type=float,
            default=0.5,
            help="Strength of humanization (0.0 to 1.0).",
        )

    init_parser = subparsers.add_parser(
        "init-job",
        help="Create a persisted song_job.json without executing stages.",
    )
    init_parser.add_argument("input_file")
    add_common_args(init_parser)

    run_parser = subparsers.add_parser("run", help="Create and execute a full job.")
    run_parser.add_argument("input_file", nargs="?")
    run_parser.add_argument("--job-file", default=None)
    add_common_args(run_parser)

    stage_parser = subparsers.add_parser("stage", help="Run a single stage for an existing job.")
    stage_parser.add_argument("stage", choices=STAGE_SEQUENCE)
    stage_parser.add_argument("--job", required=True)

    evaluate_parser = subparsers.add_parser("evaluate", help="Regenerate evaluation outputs.")
    evaluate_parser.add_argument("--job", required=True)

    return parser


async def run_command(args: argparse.Namespace) -> None:
    orchestrator = Orchestrator(project_root=Path.cwd())

    if args.command in ("init-job", "run"):
        if args.command == "run" and args.job_file:
            job = orchestrator.load_job_manifest(Path(args.job_file))
        else:
            if not getattr(args, "input_file", None):
                raise BeatBuddyError(
                    f"{args.command} requires an <input_file> if --job-file is not provided."
                )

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
                export_mode="opb" if args.opb else "multi-part",
                humanize=args.humanize,
                humanize_strength=args.humanize_strength,
            )

        if args.command == "init-job":
            print(f"job_id={job.id}")
            print(f"job_file={Path(job.output_dir) / 'song_job.json'}")
        else:
            await orchestrator.run_job_async(job)
        return

    if args.command == "stage":
        job = orchestrator.load_job(args.job)
        await orchestrator.run_stage_async(job, args.stage)
        return

    if args.command == "evaluate":
        await orchestrator.evaluate_async(args.job)
        return


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    try:
        asyncio.run(run_command(args))
    except BeatBuddyError as err:
        print(f"Error: {err}", file=sys.stderr)
        sys.exit(1)
    except Exception as err:
        print(f"An unexpected error occurred: {err}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
