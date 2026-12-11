from __future__ import annotations

import json
import os
import sys
from typing import TYPE_CHECKING
from unittest.mock import Mock, patch

import pytest

from limitaris.adapters.policy_file import FilePolicyStore
from limitaris.core.access import (
    Grant,
    InvalidRequestError,
    Operation,
    PolicyBusyError,
    PolicyUnavailableError,
)
from limitaris.interfaces import mcp_entry, mcp_stdio
from limitaris.interfaces.cli import run_cli
from limitaris.interfaces.contract import decode_cli
from tests.transport.fixture_entry import NATIVE_ERROR, OPERATION, REF, SOURCE, _entry

if TYPE_CHECKING:
    from pathlib import Path

BAD_ARGUMENTS_EXIT = 2


def test_stdio_entry_uses_only_production_registration(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr(sys, "argv", ["limitaris-mcp"])
    store = FilePolicyStore(tmp_path / "policy")
    monkeypatch.setattr(FilePolicyStore, "for_user", lambda: store)
    server = Mock(return_value=0)
    monkeypatch.setattr(mcp_stdio, "run_stdio", server)
    assert mcp_entry.main() == 0
    server.assert_called_once_with(store, mcp_entry.PRODUCTION_ENDPOINTS)
    assert capsys.readouterr() == ("", "")


def test_stdio_entry_rejects_flags_and_missing_sdk_without_policy_access(
    monkeypatch, capsys
) -> None:
    monkeypatch.setattr(sys, "argv", ["limitaris-mcp", "--policy", NATIVE_ERROR])
    assert mcp_entry.main() == BAD_ARGUMENTS_EXIT
    assert capsys.readouterr() == ("", "limitaris: stdio invalid_request\n")
    monkeypatch.setattr(sys, "argv", ["limitaris-mcp"])
    with patch.dict(sys.modules, {"limitaris.interfaces.mcp_stdio": None}):
        assert mcp_entry.main() == 1
    assert capsys.readouterr() == ("", "limitaris: stdio unavailable\n")


def _account_lookup_failed() -> FilePolicyStore:
    raise KeyError(NATIVE_ERROR)


def test_cli_and_stdio_handle_user_lookup_failure(monkeypatch, capsys) -> None:
    monkeypatch.setattr(sys, "argv", ["limitaris-mcp"])
    monkeypatch.setattr(FilePolicyStore, "for_user", _account_lookup_failed)
    assert mcp_entry.main() == 1
    assert capsys.readouterr() == ("", "limitaris: stdio policy_unavailable\n")
    assert run_cli(["policy", "revoke", OPERATION.value, SOURCE.key]) == 1
    assert capsys.readouterr() == ("", "limitaris: error: policy unavailable\n")


@pytest.mark.parametrize(
    ("error", "category"),
    [
        (PolicyBusyError(), "policy_busy"),
        (PolicyUnavailableError(), "policy_unavailable"),
        (OSError(NATIVE_ERROR), "operation_failed"),
    ],
)
def test_stdio_startup_failure_is_safe(error: Exception, category: str, capsys) -> None:
    store = Mock(spec=FilePolicyStore)
    store.serve.side_effect = error
    assert mcp_stdio.run_stdio(store, ()) == 1
    assert capsys.readouterr() == ("", f"limitaris: stdio {category}\n")


def test_bad_production_registration_never_enters_protocol(tmp_path: Path, capsys) -> None:
    store = FilePolicyStore(tmp_path / "policy")
    entry = _entry(tmp_path)
    assert mcp_stdio.run_stdio(store, (entry, entry)) == 1
    result = capsys.readouterr()
    assert result.out == ""
    assert result.err.splitlines() == [
        "limitaris: stdio started",
        "limitaris: stdio stopped",
        "limitaris: stdio operation_failed",
    ]
    # A failed startup cannot keep blocking operators after it exits.
    store.change(Grant(OPERATION, SOURCE), enabled=True)


def test_cli_data_cannot_start_without_guard(tmp_path: Path, capfd) -> None:
    args = [OPERATION.value, json.dumps({"reference": REF.key})]
    store = Mock(spec=FilePolicyStore)
    store.serve.side_effect = PolicyBusyError
    assert run_cli(args, store=store, endpoints=(_entry(tmp_path),)) == 1
    assert capfd.readouterr() == ("", f"limitaris: {OPERATION} policy_busy\n")
    store.serve.side_effect = PolicyUnavailableError
    assert run_cli(args, store=store, endpoints=(_entry(tmp_path),)) == 1
    assert capfd.readouterr() == ("", f"limitaris: {OPERATION} policy_unavailable\n")
    assert not (tmp_path / "dispatch").exists()


def test_cli_broken_pipe_does_not_log_reply_and_releases_lock(
    tmp_path: Path, monkeypatch, capfd
) -> None:
    def broken_pipe(_fd: int, _data: memoryview) -> int:
        raise BrokenPipeError(NATIVE_ERROR)

    store = FilePolicyStore(tmp_path / "policy")
    grant = Grant(OPERATION, SOURCE)
    store.change(grant, enabled=True)
    with monkeypatch.context() as patches:
        patches.setattr(os, "write", broken_pipe)
        status = run_cli(
            [OPERATION.value, json.dumps({"reference": REF.key})],
            store=store,
            endpoints=(_entry(tmp_path),),
        )
    assert status == 1
    output = capfd.readouterr()
    assert output.out == ""
    assert f"{OPERATION} operation_failed" in output.err
    assert NATIVE_ERROR not in output.err
    store.change(grant, enabled=False)


def test_native_selector_errors_are_not_exposed(tmp_path: Path, capsys) -> None:
    def failed_selection(_source: object) -> None:
        raise OSError(NATIVE_ERROR)

    store = FilePolicyStore(tmp_path / "policy")
    grant = ["policy", "grant", Operation.MAIL_READ.value, SOURCE.key]
    assert run_cli(grant, store=store, select=failed_selection) == 1
    assert capsys.readouterr() == ("", "limitaris: policy operation_failed\n")
    assert not store.directory.exists()


def test_cli_text_decode_rejects_oversized_input() -> None:
    with pytest.raises(InvalidRequestError):
        decode_cli("a" * 100_000)
