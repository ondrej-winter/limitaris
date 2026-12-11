import asyncio
import json
import subprocess
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, stdio_client

from limitaris.adapters.policy_file import FilePolicyStore
from limitaris.core.access import Grant
from tests.transport.fixture_entry import (
    CONTENT,
    NATIVE_ERROR,
    NATIVE_STDERR,
    OPERATION,
    QUERY,
    REF,
    SOURCE,
)

ROOT = Path(__file__).resolve().parents[2]
MARKERS = (CONTENT, NATIVE_ERROR, NATIVE_STDERR, QUERY, REF.key, SOURCE.key, "denied-source-marker")
REQUEST = {"reference": REF.key, "query": QUERY}


def _success(*, coverage: str = "complete", omitted: bool = False) -> dict[str, object]:
    return {"data": {"text": CONTENT}, "coverage": coverage, "omitted_matches": omitted}


CASES = (
    (REQUEST, _success(), 0, True),
    (
        {**REQUEST, "sources": [SOURCE.key, "denied-source-marker"]},
        {"error": "unavailable"},
        1,
        False,
    ),
    ({**REQUEST, "sources": [SOURCE.key, SOURCE.key]}, {"error": "invalid_request"}, 2, False),
    ({**REQUEST, "reference": "leak\n"}, {"error": "invalid_request"}, 2, False),
    ({"policy_override": SOURCE.key, **REQUEST}, {"error": "invalid_request"}, 2, False),
    ({**REQUEST, "sources": []}, {"error": "invalid_request"}, 2, False),
    ({**REQUEST, "query": "fail"}, {"error": "operation_failed"}, 1, False),
    ({**REQUEST, "query": "permission"}, {"error": "permission_unavailable"}, 1, False),
    ({**REQUEST, "query": "incomplete"}, _success(coverage="incomplete"), 0, True),
    ({**REQUEST, "query": "omitted"}, _success(omitted=True), 0, True),
    ({**REQUEST, "query": "both"}, _success(coverage="incomplete", omitted=True), 0, True),
    ({"reference": "not-found", "query": QUERY}, {"error": "unavailable"}, 1, False),
)


def command(root: Path, mode: str, *args: str) -> list[str]:
    return [sys.executable, "-m", "tests.transport.fixture_entry", str(root), mode, *args]


def cli(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        command(root, "cli", *args),
        check=False,
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=10,
    )


def test_cli_and_sdk_share_dispatch_validation_and_results(tmp_path: Path) -> None:
    store = FilePolicyStore(tmp_path / "policy")
    store.change(Grant(OPERATION, SOURCE), enabled=True)
    trace = tmp_path / "dispatch"

    async def verify() -> None:
        params = StdioServerParameters(
            command=sys.executable, args=command(tmp_path, "mcp")[1:], cwd=ROOT
        )
        with (tmp_path / "stderr").open("w+", encoding="utf-8") as diagnostic:
            async with (
                asyncio.timeout(15),
                stdio_client(params, errlog=diagnostic) as (receive, send),
                ClientSession(receive, send) as session,
            ):
                await session.initialize()
                (tool,) = (await session.list_tools()).tools
                assert tool.name == OPERATION.value
                assert tool.annotations is not None
                assert tool.annotations.read_only_hint
                assert tool.input_schema["additionalProperties"] is False
                assert set(tool.input_schema["properties"]) == {"sources", "reference", "query"}
                assert tool.input_schema["required"] == ["reference"]
                for arguments, expected, status, did_read in CASES:
                    trace.write_bytes(b"")
                    result = await session.call_tool(OPERATION.value, arguments)
                    assert result.structured_content == expected
                    assert bool(result.is_error) == bool(status)
                    assert trace.read_bytes() == (b"read\n" if did_read else b"")
                    trace.write_bytes(b"")
                    output = cli(tmp_path, OPERATION.value, json.dumps(arguments))
                    assert output.returncode == status
                    assert json.loads(output.stdout) == expected
                    assert trace.read_bytes() == (b"read\n" if did_read else b"")
                    label = expected.get("error", "allowed")
                    assert f"{OPERATION} {label}" in output.stderr
                    assert all(marker not in output.stderr for marker in MARKERS)
            diagnostic.seek(0)
            logs = diagnostic.read()
            assert "stdio started" in logs
            assert "stdio stopped" in logs
            for _, expected, _, _ in CASES:
                assert f"{OPERATION} {expected.get('error', 'allowed')}" in logs
            assert all(marker not in logs for marker in MARKERS)

    asyncio.run(verify())


def test_cli_parser_does_not_echo_invalid_arguments(tmp_path: Path) -> None:
    unknown = cli(tmp_path, f"--{QUERY}")
    malformed = cli(tmp_path, OPERATION.value, f'{{"reference":"{REF.key}", "query":"{QUERY}"')
    duplicate = cli(tmp_path, OPERATION.value, f'{{"reference":"ignored","reference":"{REF.key}"}}')
    invalid_exit = 2
    assert {output.returncode for output in (unknown, malformed, duplicate)} == {invalid_exit}
    assert unknown.stdout == ""
    assert (
        json.loads(malformed.stdout) == json.loads(duplicate.stdout) == {"error": "invalid_request"}
    )
    for output in (unknown, malformed, duplicate):
        assert all(marker not in output.stdout + output.stderr for marker in MARKERS)
    assert not (tmp_path / "dispatch").exists()
