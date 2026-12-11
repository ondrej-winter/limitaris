import asyncio
import os
from pathlib import Path

import pytest

from limitaris.adapters.eventkit import EventKitCalendar
from limitaris.core.access import NativePermissionError, Source, SourceKind, UnavailableError
from limitaris.core.calendar import CalendarSource

CALENDAR = Source(SourceKind.CALENDAR, "fixture-calendar")


def _helper(path: Path, command: str) -> EventKitCalendar:
    path.write_text(f"#!/bin/sh\nIFS= read -r source\n{command}\n", encoding="utf-8")
    path.chmod(0o700)
    return EventKitCalendar(path)


def test_exact_lookup_reads_one_source_from_the_pipe(tmp_path: Path) -> None:
    helper = _helper(
        tmp_path / "calendar",
        """test "$#" -eq 1 && test "$1" = lookup || exit 1
printf '{"status":"ok","id":"%s","name":"Fixture"}\n' "$source" """,
    )
    assert asyncio.run(helper.calendar(CALENDAR)) == CalendarSource(CALENDAR, "Fixture")
    assert helper.select(CALENDAR) == CALENDAR


def test_missing_permission_is_distinct_from_an_unavailable_source(tmp_path: Path) -> None:
    helper = _helper(tmp_path / "calendar", """printf '{"status":"permission"}\n'""")
    with pytest.raises(NativePermissionError):
        asyncio.run(helper.calendar(CALENDAR))
    assert helper.select(CALENDAR) is None


@pytest.mark.parametrize(
    "command",
    [
        """printf '{"status":"ok","id":"replacement","name":"Fixture"}\n'""",
        """printf '{"status":"ok","id":"fixture-calendar","name":1}\n'""",
        """printf '{"status":"ok","id":"fixture-calendar","name":"Fixture"}\nsecond frame\n'""",
        """printf '%70000s\n' 'invalid'""",
    ],
)
def test_rejects_unexpected_helper_output(tmp_path: Path, command: str) -> None:
    helper = _helper(tmp_path / "calendar", command)
    with pytest.raises(UnavailableError):
        asyncio.run(helper.calendar(CALENDAR))


def test_cancelled_lookup_closes_the_supervisor_pipe(tmp_path: Path) -> None:
    child = tmp_path / "calendar"
    ready_pipe = child.with_suffix(".ready")
    os.mkfifo(ready_pipe, 0o600)
    helper = _helper(child, 'printf ready > "$0.ready"\nIFS= read -r ignored || touch "$0.stopped"')

    async def cancel() -> None:
        fd = os.open(ready_pipe, os.O_RDWR | os.O_NONBLOCK)
        loop = asyncio.get_running_loop()
        ready = asyncio.Event()
        loop.add_reader(fd, ready.set)
        try:
            task = asyncio.create_task(helper.calendar(CALENDAR))
            async with asyncio.timeout(2):
                await ready.wait()
        finally:
            loop.remove_reader(fd)
            os.close(fd)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(cancel())
    assert child.with_suffix(".stopped").is_file()
