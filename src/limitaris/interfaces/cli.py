"""Limitaris operator command entry point."""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from importlib.metadata import version
from typing import TYPE_CHECKING, Never, override

from limitaris.adapters.policy_file import FilePolicyStore
from limitaris.core.access import (
    Access,
    Grant,
    InvalidRequestError,
    Operation,
    PolicyBusyError,
    PolicyUnavailableError,
    Source,
    UnavailableError,
)
from limitaris.interfaces.contract import (
    Category,
    Failure,
    decode_cli,
    diagnostic,
    dispatch,
    encode,
)
from limitaris.interfaces.registration import CALENDAR, PRODUCTION_ENDPOINTS

if TYPE_CHECKING:
    from collections.abc import Sequence

    from limitaris.core.access import PolicyStore, SourceSelector
    from limitaris.interfaces.contract import Endpoint


class _Parser(argparse.ArgumentParser):
    @override
    def error(self, message: str) -> Never:
        # argparse's default error can include the raw argument or identifier.
        raise InvalidRequestError


def _parser(endpoints: tuple[Endpoint, ...]) -> argparse.ArgumentParser:
    parser = _Parser(prog="limitaris", allow_abbrev=False)
    parser.add_argument("--version", action="version", version=f"limitaris {version('limitaris')}")
    routes = parser.add_subparsers(dest="route")
    policy = routes.add_parser("policy", help="Manage local grants", allow_abbrev=False)
    actions = policy.add_subparsers(dest="action", required=True)
    for name in ("grant", "revoke"):
        action = actions.add_parser(name, allow_abbrev=False)
        action.add_argument("operation", help="A read-operation identifier")
        action.add_argument("source", help="An exact source identity")
    for entry in endpoints:
        command = routes.add_parser(
            entry.operation.value, help=entry.description, allow_abbrev=False
        )
        command.set_defaults(endpoint=entry)
        command.add_argument("request", nargs="?", default="{}", help="JSON request object")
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
    _store(store).change(Grant(operation, target), enabled=enabled)


def _store(store: PolicyStore | None) -> PolicyStore:
    try:
        return FilePolicyStore.for_user() if store is None else store
    except KeyError:
        raise PolicyUnavailableError from None


def _write_response(message: str) -> None:
    # Do not let an interpreter buffer flush protected bytes after the lease ends.
    data = memoryview((message + "\n").encode())
    descriptor = sys.stdout.fileno()
    while data:
        data = data[os.write(descriptor, data) :]


def _data(args: argparse.Namespace, store: PolicyStore | None) -> int:
    entry: Endpoint = args.endpoint
    try:
        try:
            arguments = decode_cli(args.request)
        except InvalidRequestError:
            diagnostic(entry.operation, Category.INVALID)
            _write_response(encode(Failure(Category.INVALID).wire()))
            return 2
        with _store(store).serve() as policy:
            result = asyncio.run(dispatch(entry, Access(policy), arguments))
            _write_response(encode(result.wire()))
    except PolicyBusyError:
        diagnostic(entry.operation, Category.POLICY_BUSY)
        return 1
    except PolicyUnavailableError:
        diagnostic(entry.operation, Category.POLICY_UNAVAILABLE)
        return 1
    except OSError:
        diagnostic(entry.operation, Category.FAILED)
        return 1
    if isinstance(result, Failure):
        return 2 if result.category is Category.INVALID else 1
    return 0


def _operator(
    args: argparse.Namespace, store: PolicyStore | None, select: SourceSelector | None
) -> int:
    try:
        _change(args, store, select)
    except InvalidRequestError:
        sys.stderr.write("limitaris: error: invalid request\n")
        return 2
    except UnavailableError:
        sys.stderr.write("limitaris: error: unavailable\n")
        return 1
    except PolicyBusyError:
        sys.stderr.write("limitaris: error: policy busy\n")
        return 1
    except PolicyUnavailableError:
        sys.stderr.write("limitaris: error: policy unavailable\n")
        return 1
    except Exception:  # noqa: BLE001 - including errors from the source selector.
        diagnostic("policy", Category.FAILED)
        return 1
    sys.stdout.write("policy changed\n")
    return 0


def run_cli(
    argv: Sequence[str] | None = None,
    *,
    store: PolicyStore | None = None,
    select: SourceSelector | None = None,
    endpoints: tuple[Endpoint, ...] = PRODUCTION_ENDPOINTS,
) -> int:
    """Run the operator CLI with explicit composition dependencies."""
    try:
        args = _parser(endpoints).parse_args(argv)
    except InvalidRequestError:
        sys.stderr.write("limitaris: error: invalid request\n")
        return 2
    if args.route == "policy":
        return _operator(args, store, select)
    return 0 if args.route is None else _data(args, store)


def main() -> int:
    """Run the installed operator CLI."""
    return run_cli(select=CALENDAR.select)


if __name__ == "__main__":
    raise SystemExit(main())
