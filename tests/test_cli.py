from __future__ import annotations

import pytest

from beatbuddy.cli import build_parser, main


def test_build_parser_accepts_init_job() -> None:
    parser = build_parser()
    args = parser.parse_args(["init-job", "song.wav"])
    assert args.command == "init-job"
    assert args.input_file == "song.wav"


def test_build_parser_rejects_missing_command() -> None:
    parser = build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args([])


def test_main_exits_on_beatbuddy_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sys.argv", ["beatbuddy", "init-job", "nonexistent.wav"])
    from beatbuddy.exceptions import StageExecutionError

    monkeypatch.setattr(
        "beatbuddy.cli.Orchestrator.create_job",
        lambda *a, **kw: (_ for _ in ()).throw(StageExecutionError("test error")),
    )
    with pytest.raises(SystemExit) as exc_info:
        main()
    assert exc_info.value.code == 1
