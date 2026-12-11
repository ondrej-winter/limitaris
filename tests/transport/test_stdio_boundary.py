import asyncio
import json
import subprocess
import sys
from pathlib import Path
from selectors import EVENT_READ, DefaultSelector

from mcp import ClientSession, StdioServerParameters, stdio_client

ROOT = Path(__file__).resolve().parents[2]


def test_production_stdio_exposes_only_calendar_listing(tmp_path: Path) -> None:
    async def exercise() -> None:
        # The child uses an injected temporary store, but the production registration.
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "tests.transport.fixture_entry", str(tmp_path), "empty"],
            cwd=ROOT,
        )
        with (tmp_path / "stderr").open("w+", encoding="utf-8") as diagnostics:
            async with (
                asyncio.timeout(10),
                stdio_client(params, errlog=diagnostics) as (receive, send),
                ClientSession(receive, send) as session,
            ):
                await session.initialize()
                tools = (await session.list_tools()).tools
                assert [tool.name for tool in tools] == ["calendar_list"]
                denied = await session.call_tool("calendar_list", {})
                assert denied.is_error
                assert denied.structured_content == {"error": "unavailable"}
                reply = await session.call_tool("policy_grant_marker", {})
                assert reply.is_error
                assert reply.structured_content == {"error": "invalid_request"}
                assert "policy_grant_marker" not in reply.model_dump_json()
            diagnostics.seek(0)
            assert "policy_grant_marker" not in diagnostics.read()

    asyncio.run(exercise())


def test_production_cli_help_exposes_listing_without_fixture_commands(tmp_path: Path) -> None:
    output = subprocess.run(
        [sys.executable, "-m", "limitaris.interfaces.cli", "--help"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )
    assert "policy" in output.stdout
    assert "calendar_list" in output.stdout
    assert "mail_read" not in output.stdout
    assert "fixture" not in output.stdout
    assert output.stderr == ""


def test_pre_core_sdk_validation_never_echoes_submitted_markers(tmp_path: Path) -> None:
    requests = [
        {
            "id": 0,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "fixture", "version": "0"},
            },
        },
        {"method": "notifications/initialized"},
        {
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "fixture-tool-name-marker",
                "arguments": ["malformed-query-marker", "secret-reference-marker"],
            },
        },
        {"id": 2, "method": "unknown-method-marker"},
        {"id": 3, "method": "tools/list"},
        {"id": 4, "method": "tools/call", "params": {"name": "unregistered-tool-marker"}},
    ]
    with subprocess.Popen(  # noqa: S603
        [sys.executable, "-m", "tests.transport.fixture_entry", str(tmp_path), "empty"],
        cwd=ROOT,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        bufsize=0,
    ) as process:
        assert process.stdin is not None
        responses = []
        try:
            for request in requests:
                process.stdin.write((json.dumps({"jsonrpc": "2.0", **request}) + "\n").encode())
                if "id" in request:
                    responses.append(json.loads(_readline(process)))
            _, stderr = process.communicate(timeout=10)
        finally:
            if process.poll() is None:
                process.kill()
        assert process.returncode == 0
    assert "result" in responses[0]
    assert all("error" in response for response in responses[1:3])
    assert [tool["name"] for tool in responses[3]["result"]["tools"]] == ["calendar_list"]
    assert responses[4]["result"]["structuredContent"] == {"error": "invalid_request"}
    for marker in (
        "fixture-tool-name-marker",
        "malformed-query-marker",
        "secret-reference-marker",
        "unknown-method-marker",
        "unregistered-tool-marker",
    ):
        assert marker not in json.dumps(responses) + stderr.decode()
    assert b"invalid_request" in stderr


def _readline(process: subprocess.Popen[bytes]) -> bytes:
    assert process.stdout is not None
    with DefaultSelector() as selector:
        selector.register(process.stdout, EVENT_READ)
        assert selector.select(10), "no stdio frame"
        return process.stdout.readline()
