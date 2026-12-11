import asyncio
import json
import subprocess
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, stdio_client

from limitaris.adapters.policy_file import FilePolicyStore
from limitaris.core.access import Grant, Operation
from tests.transport.operations_entry import ALLOWED_MAIL, BODY, DENIED_MAIL, MESSAGE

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
