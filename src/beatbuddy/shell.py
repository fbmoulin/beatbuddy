from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Protocol

from beatbuddy.exceptions import StageExecutionError
from beatbuddy.models import CommandResult


class Runner(Protocol):
    def run(self, command: list[str], cwd: Path | None = None) -> CommandResult: ...


class SubprocessRunner:
    """Thin wrapper around subprocess to keep tests injectable."""

    def run(self, command: list[str], cwd: Path | None = None) -> CommandResult:
        completed = subprocess.run(
            command,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            check=False,
        )
        result = CommandResult(
            command=command,
            returncode=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
        )
        if completed.returncode != 0:
            joined = " ".join(command)
            raise StageExecutionError(
                f"Command failed ({completed.returncode}): {joined}\n{completed.stderr}".strip()
            )
        return result
