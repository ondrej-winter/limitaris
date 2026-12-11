from pathlib import Path

from limitaris.adapters.policy_file import FilePolicyStore
from limitaris.core.access import Grant, Operation, Source, SourceKind
from limitaris.interfaces.cli import run_cli

INVALID_EXIT = 2
EXACT = Source(SourceKind.MAIL, "account-a.inbox")
REPLACEMENT = Source(SourceKind.MAIL, "account-b.inbox")


def test_operator_can_grant_and_revoke_the_exact_selected_source(tmp_path: Path, capsys) -> None:
    store = FilePolicyStore(tmp_path / "policy")
    args = ["policy", "grant", "mail_read", EXACT.key]
    assert run_cli(args, store=store, select=lambda _: REPLACEMENT) == 1
    assert EXACT.key not in capsys.readouterr().err
    assert run_cli(args, store=store, select=lambda selected: selected) == 0
    with store.serve() as policy:
        assert policy.grants == {Grant(Operation.MAIL_READ, EXACT)}
    # Revocation must work even when native identity resolution is unavailable.
    assert run_cli(["policy", "revoke", "mail_read", EXACT.key], store=store) == 0
    with store.serve() as policy:
        assert not policy.grants


def test_operator_errors_are_safe_and_change_nothing(tmp_path: Path, capsys) -> None:
    store = FilePolicyStore(tmp_path / "policy")
    assert run_cli(["policy", "grant", "secret-operation", EXACT.key], store=store) == INVALID_EXIT
    assert "secret-operation" not in capsys.readouterr().err
    assert run_cli(["policy", "grant", "mail_read", EXACT.key], store=store) == 1
    with store.serve():
        assert run_cli(["policy", "revoke", "mail_read", EXACT.key], store=store) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "policy busy" in output.err
    assert EXACT.key not in output.err
    with store.serve() as policy:
        assert not policy.grants


def test_operator_receives_safe_error_when_policy_cannot_be_read(tmp_path: Path, capsys) -> None:
    root = tmp_path / EXACT.key
    root.touch()
    store = FilePolicyStore(root)
    assert run_cli(["policy", "revoke", "mail_read", EXACT.key], store=store) == 1
    assert capsys.readouterr().err == "limitaris: error: policy unavailable\n"
