import asyncio

from beatbuddy.shell import SubprocessRunner


class FakeProcess:
    returncode = 0

    async def communicate(self) -> tuple[bytes, bytes]:
        return "ação".encode("cp1252"), b""


def test_subprocess_runner_decodes_with_platform_encoding(monkeypatch) -> None:
    async def fake_create_subprocess_exec(*args, **kwargs):
        return FakeProcess()

    monkeypatch.setattr(
        "beatbuddy.shell.asyncio.create_subprocess_exec",
        fake_create_subprocess_exec,
    )
    monkeypatch.setattr(
        "beatbuddy.shell.locale.getpreferredencoding",
        lambda do_setlocale=False: "cp1252",
    )

    result = asyncio.run(SubprocessRunner().run(["fake-command"]))

    assert result.stdout == "ação"
