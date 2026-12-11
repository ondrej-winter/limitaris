from __future__ import annotations

import json
import subprocess
from contextlib import contextmanager
from selectors import EVENT_READ, DefaultSelector
from typing import TYPE_CHECKING

import pytest

from limitaris.adapters.policy_file import FilePolicyStore
from limitaris.core.access import Grant, PolicyBusyError
from tests.transport.fixture_entry import CONTENT, OPERATION, OTHER, OTHER_REF, REF, SOURCE
from tests.transport.test_dispatch import ROOT, cli, command

if TYPE_CHECKING:
    from collections.abc import Generator
    from pathlib import Path
    from typing import IO


@contextmanager
def _child(root: Path, mode: str, *args: str) -> Generator[subprocess.Popen[bytes]]:
    with subprocess.Popen(  # noqa: S603
        command(root, mode, *args),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=ROOT,
        bufsize=0,
    ) as process:
        try:
            yield process
        finally:
            if process.poll() is None:
                process.kill()
            process.wait(timeout=10)


def _line(stream: IO[bytes]) -> bytes:
    with DefaultSelector() as selector:
        selector.register(stream, EVENT_READ)
        assert selector.select(10), "fixture barrier timed out"
        return stream.readline()


def _send(process: subprocess.Popen[bytes], **message: object) -> None:
    assert process.stdin is not None
    data = json.dumps({"jsonrpc": "2.0", **message}) + "\n"
    process.stdin.write(data.encode())
    process.stdin.flush()


def _initialize(process: subprocess.Popen[bytes]) -> None:
    assert process.stdout is not None
    _send(
        process,
        id=1,
        method="initialize",
        params={
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {"name": "fixture", "version": "0"},
        },
    )
    assert "result" in json.loads(_line(process.stdout))
    _send(process, method="notifications/initialized")


def _tool(process: subprocess.Popen[bytes], arguments: dict[str, str]) -> None:
    _send(
        process,
        id=2,
        method="tools/call",
        params={"name": OPERATION.value, "arguments": arguments},
    )


def test_stop_both_interfaces_before_policy_change_and_restart(tmp_path: Path) -> None:
    store = FilePolicyStore(tmp_path / "policy")
    grant = Grant(OPERATION, SOURCE)
    store.change(grant, enabled=True)
    store.change(Grant(OPERATION, OTHER), enabled=True)
    saved = (store.directory / "policy.json").read_bytes()
    args = {"reference": REF.key, "query": "pause"}
    with _child(tmp_path, "cli", OPERATION.value, json.dumps(args)) as local:
        assert local.stderr is not None
        assert _line(local.stderr) == b"fixture-before-output\n"
        with pytest.raises(PolicyBusyError):
            store.change(grant, enabled=False)
        with _child(tmp_path, "mcp") as server:
            assert server.stderr is not None
            assert _line(server.stderr) == b"limitaris: stdio started\n"
            _initialize(server)
            _tool(server, args)
            assert _line(server.stderr) == b"fixture-before-output\n"
            update = cli(tmp_path, "policy", "revoke", OPERATION.value, SOURCE.key)
            assert update.returncode == 1
            assert update.stdout == ""
            assert update.stderr == "limitaris: error: policy busy\n"
            local.terminate()
            assert local.communicate(timeout=10) == (b"", b"")
            with pytest.raises(PolicyBusyError):
                store.change(grant, enabled=False)
            assert (store.directory / "policy.json").read_bytes() == saved
            # Closing the input pipe lets the SDK observe EOF and cancel the paused call.
            output, error_log = server.communicate(timeout=10)
            assert error_log == b"limitaris: stdio stopped\n"
            assert server.returncode == 0
            # The SDK may send a protocol-level cancellation, never the paused result.
            for frame in output.splitlines():
                assert json.loads(frame) == {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "error": {"code": -32000, "message": "Connection closed"},
                }
            assert CONTENT.encode() not in output
    update = cli(tmp_path, "policy", "revoke", OPERATION.value, SOURCE.key)
    assert update.returncode == 0
    assert update.stdout == "policy changed\n"
    assert json.loads(cli(tmp_path, OPERATION.value, json.dumps(args)).stdout) == {
        "error": "unavailable"
    }
    assert (
        CONTENT in cli(tmp_path, OPERATION.value, json.dumps({"reference": OTHER_REF.key})).stdout
    )
    with _child(tmp_path, "mcp") as restarted:
        assert restarted.stdout is not None
        _initialize(restarted)
        _tool(restarted, args)
        reply = json.loads(_line(restarted.stdout))
        assert reply["result"]["structuredContent"] == {"error": "unavailable"}
        assert CONTENT not in json.dumps(reply)
