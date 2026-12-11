import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, stdio_client

from limitaris.adapters.policy_file import FilePolicyStore
from limitaris.core.access import Grant, Operation
from tests.transport.operations_entry import (
    CALENDAR_DENIED,
    CALENDAR_FIRST,
    CALENDAR_NAME,
    CALENDAR_NO_PERMISSION,
    CALENDAR_SECOND,
    DENIED_NAME,
)
from tests.transport.test_mail_operations import ROOT, call_cli


def test_calendar_list_exact_scope_and_partial_permission_match_in_both_paths(
    tmp_path: Path,
) -> None:
    operation = Operation.CALENDAR_LIST
    store = FilePolicyStore(tmp_path / "policy")
    for source in (CALENDAR_FIRST, CALENDAR_SECOND, CALENDAR_NO_PERMISSION):
        store.change(Grant(operation, source), enabled=True)
    child = ["-m", "tests.transport.operations_entry", str(tmp_path)]

    async def compare() -> None:
        params = StdioServerParameters(command=sys.executable, args=[*child, "mcp"], cwd=ROOT)
        async with (
            asyncio.timeout(10),
            stdio_client(params) as (receive, send),
            ClientSession(receive, send) as session,
        ):
            await session.initialize()
            for query, outcome in (
                (
                    {},
                    {
                        "data": {
                            "calendars": [
                                {"name": CALENDAR_NAME, "reference": CALENDAR_FIRST.key},
                                {"name": CALENDAR_NAME, "reference": CALENDAR_SECOND.key},
                            ]
                        },
                        "coverage": "incomplete",
                        "omitted_matches": False,
                    },
                ),
                ({"sources": [CALENDAR_NO_PERMISSION.key]}, {"error": "permission_unavailable"}),
                ({"sources": [CALENDAR_FIRST.key, CALENDAR_DENIED.key]}, {"error": "unavailable"}),
            ):
                mcp = await session.call_tool(operation.value, query)
                local = await asyncio.to_thread(call_cli, child, operation, query)
                assert mcp.structured_content == json.loads(local.stdout) == outcome
                assert DENIED_NAME not in local.stdout + local.stderr + mcp.model_dump_json()

    asyncio.run(compare())
    visited = (tmp_path / "calendar-reads").read_text().splitlines()
    assert CALENDAR_DENIED.key not in visited
