import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, stdio_client

from limitaris.adapters.policy_file import FilePolicyStore
from limitaris.core.access import Grant, Operation
from tests.transport.operations_entry import (
    CALENDAR_ALL_DAY,
    CALENDAR_DENIED,
    CALENDAR_FIRST,
    CALENDAR_LATER,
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


def test_calendar_search_preserves_dates_instants_and_effective_windows(tmp_path: Path) -> None:
    store = FilePolicyStore(tmp_path / "policy")
    operation = Operation.CALENDAR_SEARCH
    store.change(Grant(operation, CALENDAR_FIRST), enabled=True)
    child = ["-m", "tests.transport.operations_entry", str(tmp_path)]

    async def compare() -> None:
        params = StdioServerParameters(command=sys.executable, args=[*child, "mcp"], cwd=ROOT)
        async with (
            asyncio.timeout(10),
            stdio_client(params) as (receive, send),
            ClientSession(receive, send) as session,
        ):
            await session.initialize()
            args = {"start": "2026-03-29", "end": "2026-03-30", "time_zone": "Europe/Prague"}
            response = await session.call_tool(operation.value, args)
            local = await asyncio.to_thread(call_cli, child, operation, args)
            assert response.structured_content == json.loads(local.stdout)
            assert response.structured_content is not None
            assert response.structured_content["data"]["events"] == [
                {
                    "reference": CALENDAR_ALL_DAY.key,
                    "calendar_reference": CALENDAR_FIRST.key,
                    "summary": "All-day fixture",
                    "timing": {
                        "kind": "all_day",
                        "start_date": "2026-03-29",
                        "end_date": "2026-03-30",
                    },
                },
                {
                    "reference": CALENDAR_LATER.key,
                    "calendar_reference": CALENDAR_FIRST.key,
                    "summary": "Later detached fixture",
                    "timing": {
                        "kind": "timed",
                        "start": "2026-03-29T00:30:00+01:00",
                        "end": "2026-03-29T04:00:00+02:00",
                        "time_zone": "Europe/Prague",
                    },
                },
            ]
            original = {**args, "start": "2026-03-28", "end": "2026-03-29"}
            response = await session.call_tool(operation.value, original)
            assert response.structured_content == {
                "data": {"events": []},
                "coverage": "complete",
                "omitted_matches": False,
            }
            for invalid in (
                {**args, "time_zone": "Invalid/Zone"},
                {**args, "time_zone": 17},
                {**args, "start": False},
                {**args, "start": "2026-02-31"},
                {**args, "start": "2026-03-29T00:00:00+00:60"},
                {**args, "end": "2026-05-01"},
            ):
                response = await session.call_tool(operation.value, invalid)
                local = await asyncio.to_thread(call_cli, child, operation, invalid)
                assert (
                    response.structured_content
                    == json.loads(local.stdout)
                    == {"error": "invalid_request"}
                )

    asyncio.run(compare())


def test_calendar_reference_roundtrip_reads_the_later_exact_instance(tmp_path: Path) -> None:
    store = FilePolicyStore(tmp_path / "policy")
    store.change(Grant(Operation.CALENDAR_SEARCH, CALENDAR_FIRST), enabled=True)
    child = ["-m", "tests.transport.operations_entry", str(tmp_path)]
    request = {"start": "2026-03-29", "end": "2026-03-30", "time_zone": "Europe/Prague"}
    result = call_cli(child, Operation.CALENDAR_SEARCH, request)
    events = json.loads(result.stdout)["data"]["events"]
    dated, later = events
    assert later["reference"] == CALENDAR_LATER.key
    rejected = call_cli(child, Operation.CALENDAR_READ, {"reference": later["reference"]})
    assert json.loads(rejected.stdout) == {"error": "unavailable"}
    store.change(Grant(Operation.CALENDAR_READ, CALENDAR_FIRST), enabled=True)

    async def compare() -> None:
        params = StdioServerParameters(command=sys.executable, args=[*child, "mcp"], cwd=ROOT)
        async with (
            asyncio.timeout(10),
            stdio_client(params) as (receive, send),
            ClientSession(receive, send) as session,
        ):
            await session.initialize()
            for event in (later, dated):
                query = {"reference": event["reference"]}
                response = await session.call_tool(Operation.CALENDAR_READ.value, query)
                local = await asyncio.to_thread(call_cli, child, Operation.CALENDAR_READ, query)
                payload = json.loads(local.stdout)
                assert response.structured_content == payload
                assert payload["data"] == {"summary": event["summary"], "timing": event["timing"]}
            for reference, error in (("absent", "unavailable"), (1, "invalid_request")):
                query = {"reference": reference}
                response = await session.call_tool(Operation.CALENDAR_READ.value, query)
                local = await asyncio.to_thread(call_cli, child, Operation.CALENDAR_READ, query)
                assert response.structured_content == json.loads(local.stdout) == {"error": error}

    asyncio.run(compare())
