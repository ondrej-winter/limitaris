"""Disposable MCP probe for explicitly attested synthetic VM fixtures."""

from __future__ import annotations

import re
import subprocess
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING

from mcp.server import MCPServer

if TYPE_CHECKING:
    from collections.abc import Callable

_ATTESTATION = "limitaris-utm-synthetic-only"
_MAIL = Path(__file__).with_name("native") / "mail_probe.applescript"
_FIXTURE_LIMIT = 16
_MAX_REPORT_BYTES = 64
_ARG_COUNT = 3
_CALENDAR_MIN_ARGS = 4
_SCAN_ARGS = 4
_CALENDAR_LIMIT = 32
_MAX_ACCOUNT_KEY = 256
_MAIL_STATUS = {"scope-unavailable", "fixture-limit", "permission", "timeout", "failed", "invalid"}
type Report = dict[str, int | bool | str]


def probe_allowed(marker: Path) -> bool:
    """Require the operator's VM attestation; this is not VM detection."""
    try:
        if not marker.is_absolute() or not marker.is_file():
            return False
        with marker.open("rb") as stream:
            return stream.read(64) == (_ATTESTATION + "\n").encode()
    except OSError:
        return False


def mail_report(raw: str) -> Report:
    """Publish only fixed categories and bounded numeric counters."""
    text = raw.strip()
    if text in _MAIL_STATUS:
        return {"status": text}
    match = re.fullmatch(r"ok:([0-9]{1,2}):([0-9]{1,2}):([0-9]{1,2}):([01]):([01])", text)
    if match is None:
        return {"status": "failed"}
    examined, hits, unavailable, read_stable, flag_stable = map(int, match.groups())
    if examined > _FIXTURE_LIMIT or hits + unavailable > examined:
        return {"status": "failed"}
    return {
        "status": "ok",
        "examined": examined,
        "body_matches": hits,
        "unavailable": unavailable,
        "read_state_unchanged": bool(read_stable),
        "flag_state_unchanged": bool(flag_stable),
    }


def calendar_report(raw: str, *, exact_window: bool = False) -> Report:
    """Reduce EventKit observations to synthetic counts and known states."""
    text = raw.strip()
    if text in _MAIL_STATUS:
        return {"status": text}
    status = text.removeprefix("status:")
    if text != status and status in {
        "full-access",
        "write-only",
        "not-determined",
        "denied",
        "restricted",
        "unknown",
    }:
        return {"status": status}
    pattern = r"ok:([0-9]{1,2}):([0-9]{1,2}):([0-9]{1,2}):([0-9]{1,2}):([0-9]{1,2}):([01])"
    if exact_window:
        pattern += r":([0-9]{1,2})"
    match = re.fullmatch(pattern, text)
    if match is None:
        return {"status": "failed"}
    examined, all_day, detached, original, wrong, capped, *matches = map(int, match.groups())
    matched = matches[0] if matches else examined - wrong
    if (
        examined > _CALENDAR_LIMIT
        or not max(all_day, detached, original) <= matched <= examined - wrong
    ):
        return {"status": "failed"}
    report: Report = {
        "status": "ok",
        "examined": examined,
        "all_day": all_day,
        "detached": detached,
        "original_occurrence_date": original,
        "wrong_calendar": wrong,
        "capped": bool(capped),
    }
    if exact_window:
        report["matched"] = matched
    return report


def _run(command: list[str], timeout: float, decode: Callable[[str], Report]) -> Report:
    start = time.monotonic()
    try:
        result = subprocess.run(  # noqa: S603 - fixed operator configuration, no shell
            command,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"status": "timeout"}
    except OSError:
        return {"status": "failed"}
    if result.returncode or len(result.stdout) > _MAX_REPORT_BYTES:
        return {"status": "failed"}
    return {
        **decode(result.stdout.decode("ascii", errors="replace")),
        "elapsed_ms": int((time.monotonic() - start) * 1000),
    }


def _mail_server(marker: Path, account: str) -> None:
    server = MCPServer("limitaris-disposable-mail")

    @server.tool()
    def probe_mail() -> Report:
        """Measure known synthetic fixtures without returning message data."""
        if not probe_allowed(marker):
            return {"status": "not-attested"}
        return _run(["/usr/bin/osascript", str(_MAIL), _ATTESTATION, account], 12, mail_report)

    server.run(transport="stdio")


def _calendar_server(marker: Path, binary: Path, options: list[str]) -> None:
    server = MCPServer("limitaris-disposable-calendar")

    @server.tool()
    def probe_calendar() -> Report:
        """Run one preconfigured EventKit probe; report no event content."""
        if not probe_allowed(marker):
            return {"status": "not-attested"}
        timeout = 45 if options[0].startswith("request-") else 12
        return _run(
            [str(binary), _ATTESTATION, *options],
            timeout,
            lambda raw: calendar_report(raw, exact_window=options[0] == "scan-window"),
        )

    server.run(transport="stdio")


def _launch(args: list[str], marker: Path) -> bool:
    if len(args) == _ARG_COUNT and args[0] == "mail" and 1 <= len(args[2]) <= _MAX_ACCOUNT_KEY:
        _mail_server(marker, args[2])
        return True
    if len(args) < _CALENDAR_MIN_ARGS or args[0] != "calendar":
        return False
    binary = Path(args[2])
    if not binary.is_absolute() or binary.name != "CalendarProbe" or not binary.is_file():
        return False
    options = args[3:]
    if options not in (["status"], ["request-read"], ["request-write-only"]) and (
        options[0],
        len(options),
    ) not in {("scan", _SCAN_ARGS), ("scan-window", _SCAN_ARGS + 1)}:
        return False
    _calendar_server(marker, binary, options)
    return True


def main() -> int:
    """Start only an explicitly configured disposable probe."""
    args = sys.argv[1:]
    if len(args) < _ARG_COUNT:
        sys.stderr.write("native probe: invalid configuration\n")
        return 2
    marker = Path(args[1])
    if not probe_allowed(marker):
        sys.stderr.write("native probe: missing VM attestation\n")
        return 2
    if not _launch(args, marker):
        sys.stderr.write("native probe: invalid configuration\n")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
