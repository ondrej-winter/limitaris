"""Limitaris operator command entry point."""

from __future__ import annotations

import argparse
import sys
from importlib.metadata import version
from typing import TYPE_CHECKING, Never, override

from limitaris.adapters.policy_file import FilePolicyStore
from limitaris.core.access import (
    Grant,
    InvalidRequestError,
    Operation,
    PolicyBusyError,
    PolicyUnavailableError,
    Source,
    UnavailableError,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from limitaris.core.access import PolicyStore, SourceSelector


class _Parser(argparse.ArgumentParser):
    @override
    def error(self, message: str) -> Never:
        # argparse's default error can include the raw argument or identifier.
        raise InvalidRequestError


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="limitaris", allow_abbrev=False)
    parser.add_argument("--version", action="version", version=f"limitaris {version('limitaris')}")
    routes = parser.add_subparsers(dest="route")
    policy = routes.add_parser("policy", help="Manage local grants", allow_abbrev=False)
    actions = policy.add_subparsers(dest="action", required=True)
    for name in ("grant", "revoke"):
        action = actions.add_parser(name, allow_abbrev=False)
        action.add_argument("operation", help="A read-operation identifier")
        action.add_argument("source", help="An exact source identity")
    return parser


def _change(
    args: argparse.Namespace, store: PolicyStore | None, select: SourceSelector | None
) -> None:
    try:
        operation = Operation(args.operation)
    except ValueError:
        raise InvalidRequestError from None
    target = Source(operation.kind, args.source)
    enabled = args.action == "grant"
    if enabled and (select is None or select(target) != target):
        raise UnavailableError
    try:
        policy_store = FilePolicyStore.for_user() if store is None else store
    except KeyError:
        raise PolicyUnavailableError from None
    policy_store.change(Grant(operation, target), enabled=enabled)


def run_cli(
    argv: Sequence[str] | None = None,
    *,
    store: PolicyStore | None = None,
    select: SourceSelector | None = None,
) -> int:
    """Run the operator CLI with explicit, optional composition dependencies."""
    try:
        args = _parser().parse_args(argv)
        if args.route != "policy":
            return 0
        _change(args, store, select)
    except InvalidRequestError:
        sys.stderr.write("limitaris: error: invalid request" + "\n")
        return 2
    except UnavailableError:
        sys.stderr.write("limitaris: error: unavailable" + "\n")
        return 1
    except PolicyBusyError:
        sys.stderr.write("limitaris: error: policy busy" + "\n")
        return 1
    except PolicyUnavailableError:
        sys.stderr.write("limitaris: error: policy unavailable" + "\n")
        return 1
    sys.stdout.write("policy changed\n")
    return 0


def main() -> int:
    """Run the installed operator CLI."""
    return run_cli()


if __name__ == "__main__":
    raise SystemExit(main())
