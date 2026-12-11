import asyncio
import json
import subprocess
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, stdio_client

from limitaris.adapters.policy_file import FilePolicyStore
from limitaris.core.access import Grant, Operation
from tests.transport.operations_entry import (
    ALLOWED_MAIL,
    BODY,
    DENIED_MAIL,
    EMPTY_MAIL,
    MESSAGE,
    MISSING_BODY_MAIL,
    READ_LIMIT,
)

ROOT = Path(__file__).resolve().parents[2]


def call_cli(
    child: list[str], operation: Operation, query: object
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed fixture command
        [sys.executable, *child, "cli", operation.value, json.dumps(query)],
        cwd=ROOT,
        capture_output=True,
        check=False,
        text=True,
        timeout=5,
    )


def test_both_transports_search_body_only_and_never_expose_it(tmp_path: Path) -> None:
    store = FilePolicyStore(tmp_path / "policy")
    store.change(Grant(Operation.MAIL_SEARCH, ALLOWED_MAIL), enabled=True)
    child = ["-m", "tests.transport.operations_entry", str(tmp_path)]

    async def compare() -> None:
        params = StdioServerParameters(command=sys.executable, args=[*child, "mcp"], cwd=ROOT)
        async with (
            asyncio.timeout(10),
            stdio_client(params) as (receive, send),
            ClientSession(receive, send) as session,
        ):
            await session.initialize()
            for query, expected_error in (
                ({"body": BODY, "received_from": "2026-12-11T00:00:00Z"}, None),
                ({"body": BODY, "sources": [ALLOWED_MAIL.key, DENIED_MAIL.key]}, "unavailable"),
                ({"sender": 42}, "invalid_request"),
                ({"received_before": "2026-12-11"}, "invalid_request"),
                ({"received_from": "2026-02-30T00:00:00Z"}, "invalid_request"),
            ):
                mcp = await session.call_tool(Operation.MAIL_SEARCH.value, query)
                local = await asyncio.to_thread(call_cli, child, Operation.MAIL_SEARCH, query)
                assert BODY not in local.stdout + local.stderr + mcp.model_dump_json()
                result = json.loads(local.stdout)
                assert mcp.structured_content == result
                if expected_error is not None:
                    assert result == {"error": expected_error}
                else:
                    assert result["data"]["matches"] == [
                        {
                            "sender": "Fixture sender",
                            "subject": "Fixture subject",
                            "received": "2026-12-11T12:00:00+00:00",
                            "reference": MESSAGE.key,
                        }
                    ]

    asyncio.run(compare())
    assert (tmp_path / "scans").read_text().splitlines() == [ALLOWED_MAIL.key] * 2


def test_mail_search_reference_survives_process_restart_but_confers_no_read_grant(
    tmp_path: Path,
) -> None:
    store = FilePolicyStore(tmp_path / "policy")
    store.change(Grant(Operation.MAIL_SEARCH, ALLOWED_MAIL), enabled=True)
    child = ["-m", "tests.transport.operations_entry", str(tmp_path)]
    found = call_cli(child, Operation.MAIL_SEARCH, {"body": BODY})
    reference = json.loads(found.stdout)["data"]["matches"][0]["reference"]
    assert reference == MESSAGE.key
    arguments = {"reference": reference}
    denied = call_cli(child, Operation.MAIL_READ, arguments)
    assert json.loads(denied.stdout) == {"error": "unavailable"}
    store.change(Grant(Operation.MAIL_READ, ALLOWED_MAIL), enabled=True)
    allowed = call_cli(child, Operation.MAIL_READ, arguments)
    assert json.loads(allowed.stdout)["data"] == {
        "text": BODY[:READ_LIMIT],
        "truncated": True,
        "body_available": True,
    }
    assert BODY not in allowed.stdout + allowed.stderr


def test_mail_read_wire_formats_and_unknown_references_match_in_both_transports(
    tmp_path: Path,
) -> None:
    store = FilePolicyStore(tmp_path / "policy")
    store.change(Grant(Operation.MAIL_READ, ALLOWED_MAIL), enabled=True)
    child = ["-m", "tests.transport.operations_entry", str(tmp_path)]

    async def compare() -> None:
        params = StdioServerParameters(command=sys.executable, args=[*child, "mcp"], cwd=ROOT)
        async with (
            asyncio.timeout(10),
            stdio_client(params) as (receive, send),
            ClientSession(receive, send) as session,
        ):
            await session.initialize()
            for reference, text in ((EMPTY_MAIL, ""), (MISSING_BODY_MAIL, None)):
                args = {"reference": reference.key}
                mcp = await session.call_tool(Operation.MAIL_READ.value, args)
                local = await asyncio.to_thread(call_cli, child, Operation.MAIL_READ, args)
                payload = json.loads(local.stdout)
                assert mcp.structured_content == payload
                assert payload["data"] == {
                    "text": text,
                    "truncated": False,
                    "body_available": text is not None,
                }
            for key, error in (("bad space", "invalid_request"), ("unknown", "unavailable")):
                args = {"reference": key}
                mcp = await session.call_tool(Operation.MAIL_READ.value, args)
                local = await asyncio.to_thread(call_cli, child, Operation.MAIL_READ, args)
                assert mcp.structured_content == json.loads(local.stdout) == {"error": error}

    asyncio.run(compare())
