from __future__ import annotations

import asyncio
import locale
import time
from logging import Logger
from pathlib import Path
from typing import Protocol

from beatbuddy.exceptions import CommandTimeoutError, StageExecutionError
from beatbuddy.models import CommandResult


class Runner(Protocol):
    async def run(
        self,
        command: list[str],
        cwd: Path | None = None,
        logger: Logger | None = None,
        stage: str | None = None,
        timeout: float | None = 600,
    ) -> CommandResult: ...


class SubprocessRunner:
    """Thin wrapper around subprocess to keep tests injectable."""

    async def run(
        self,
        command: list[str],
        cwd: Path | None = None,
        logger: Logger | None = None,
        stage: str | None = None,
        timeout: float | None = 600,
    ) -> CommandResult:
        started = time.perf_counter()
        if logger:
            logger.info(
                "Executing external command",
                extra={"stage": stage or "unknown", "command": command},
            )
        process = await asyncio.create_subprocess_exec(
            *command,
            cwd=str(cwd) if cwd else None,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            if timeout is None:
                stdout, stderr = await process.communicate()
            else:
                stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)
        except TimeoutError as err:
            process.kill()
            raise CommandTimeoutError(
                f"Command timed out after {timeout}s: {' '.join(command)}"
            ) from err
        encoding = locale.getpreferredencoding(False) or "utf-8"
        result = CommandResult(
            command=command,
            returncode=process.returncode or 0,
            stdout=stdout.decode(encoding=encoding, errors="replace"),
            stderr=stderr.decode(encoding=encoding, errors="replace"),
        )
        duration_seconds = round(time.perf_counter() - started, 3)
        if logger:
            logger.info(
                "External command finished",
                extra={
                    "stage": stage or "unknown",
                    "command": command,
                    "status": "success" if result.returncode == 0 else "failed",
                    "duration_seconds": duration_seconds,
                },
            )
        if result.returncode != 0:
            joined = " ".join(command)
            raise StageExecutionError(
                f"Command failed ({result.returncode}): {joined}\n{result.stderr}".strip()
            )
        return result
