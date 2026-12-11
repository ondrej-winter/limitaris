"""Disposable MCP probe for explicitly attested synthetic VM fixtures."""

from __future__ import annotations

import re
import subprocess
import sys
import time
from pathlib import Path

from mcp.server import MCPServer

_ATTESTATION = "limitaris-utm-synthetic-only"
_MAIL = Path(__file__).with_name("native") / "mail_probe.applescript"
_FIXTURE_LIMIT = 16
_MAX_REPORT_BYTES = 64
_ARG_COUNT = 3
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


def _mail_server(marker: Path, account: str) -> None:
    server = MCPServer("limitaris-disposable-mail")

    @server.tool()
    def probe_mail() -> Report:
        """Measure known synthetic fixtures without returning message data."""
        if not probe_allowed(marker):
            return {"status": "not-attested"}
        start = time.monotonic()
        try:
            result = subprocess.run(  # noqa: S603 - fixed executable/script and argv, no shell
                ["/usr/bin/osascript", str(_MAIL), _ATTESTATION, account],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=12,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {"status": "timeout"}
        except OSError:
            return {"status": "failed"}
        if result.returncode or len(result.stdout) > _MAX_REPORT_BYTES:
            return {"status": "failed"}
        return {
            **mail_report(result.stdout.decode("ascii", errors="replace")),
            "elapsed_ms": int((time.monotonic() - start) * 1000),
        }

    server.run(transport="stdio")


def main() -> int:
    """Start only an explicitly configured disposable probe."""
    args = sys.argv[1:]
    if len(args) != _ARG_COUNT or args[0] != "mail" or not 1 <= len(args[2]) <= _MAX_ACCOUNT_KEY:
        sys.stderr.write("native probe: invalid configuration\n")
        return 2
    marker = Path(args[1])
    if not probe_allowed(marker):
        sys.stderr.write("native probe: missing VM attestation\n")
        return 2
    _mail_server(marker, args[2])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
