"""Use the installed, separately authorized Calendar app for exact metadata lookups."""

from __future__ import annotations

import asyncio
import json
import os
import pwd
from contextlib import suppress
from pathlib import Path

from limitaris.core.access import NativePermissionError, Source, SourceKind, UnavailableError
from limitaris.core.calendar import CalendarSource

_REPLY_BYTES = 32 * 1024
_HELPER_TIMEOUT = 4
_CLEANUP_TIMEOUT = 0.3
_APP_EXECUTABLE = "Applications/Limitaris Calendar.app/Contents/MacOS/LimitarisCalendar"


class EventKitCalendar:
    """Resolve and read one exact Calendar source at a time."""

    def __init__(self, executable: Path | None = None) -> None:
        self._executable = executable

    async def calendar(self, source: Source, /) -> CalendarSource | None:
        """Return metadata only when the helper used the requested native identity."""
        if source.kind is not SourceKind.CALENDAR:
            return None
        try:
            executable = self._executable or (
                Path(pwd.getpwuid(os.geteuid()).pw_dir) / _APP_EXECUTABLE
            )
            reply = await _lookup(executable, source.key)
        except (KeyError, OSError, TimeoutError, ValueError, RecursionError):
            raise UnavailableError from None
        if reply == {"status": "permission"}:
            raise NativePermissionError
        if (
            isinstance(reply, dict)
            and reply.keys() == {"status", "id", "name"}
            and reply["status"] == "ok"
            and reply["id"] == source.key
            and isinstance(reply["name"], str)
        ):
            return CalendarSource(source, reply["name"])
        raise UnavailableError

    def select(self, source: Source, /) -> Source | None:
        """Verify an operator's explicit identity before applying a grant."""
        try:
            result = asyncio.run(self.calendar(source))
        except (UnavailableError, NativePermissionError):
            return None
        return result.source if result is not None else None


async def _lookup(executable: Path, key: str) -> object:
    async with asyncio.timeout(_HELPER_TIMEOUT):
        process = await asyncio.create_subprocess_exec(
            executable,
            "lookup",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            limit=_REPLY_BYTES,
        )
        assert process.stdin is not None  # noqa: S101
        assert process.stdout is not None  # noqa: S101
        try:
            process.stdin.write(key.encode("ascii") + b"\n")
            await process.stdin.drain()
            reply = await process.stdout.readline()
            if not reply.endswith(b"\n") or await process.stdout.read(1) or await process.wait():
                raise UnavailableError
            return json.loads(reply)
        finally:
            # EOF tells the supervisor to stop its exact app instance if still running.
            process.stdin.close()
            if process.returncode is None:
                await _stop(process, process.stdout)


async def _stop(process: asyncio.subprocess.Process, stdout: asyncio.StreamReader) -> None:
    try:
        async with asyncio.timeout(_CLEANUP_TIMEOUT):
            while await stdout.read(_REPLY_BYTES):
                pass
            await process.wait()
    except TimeoutError:
        with suppress(ProcessLookupError):
            process.kill()
        with suppress(TimeoutError):
            async with asyncio.timeout(_CLEANUP_TIMEOUT):
                while await stdout.read(_REPLY_BYTES):
                    pass
                await process.wait()
