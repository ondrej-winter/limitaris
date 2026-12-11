"""Child process for the locking tests; never installed."""

import os
import sys
from pathlib import Path
from unittest.mock import patch

from limitaris.adapters.policy_file import FilePolicyStore
from limitaris.core.access import (
    Access,
    Grant,
    Operation,
    PolicyBusyError,
    Reference,
    Source,
    UnavailableError,
)
from tests.core.test_access import ALLOWED, DENIED, MAIL_READ, RECORD, FixtureReader, Resolved


def _emit(message: str) -> None:
    os.write(sys.stdout.fileno(), f"{message}\n".encode())


def _pause_before_replace(source: str, target: str, **kwargs: int) -> None:
    _emit("before-replace")
    sys.stdin.buffer.read(1)
    _replace(source, target, **kwargs)


def _read(access: Access, source: Source, reference: Reference) -> str:
    try:
        return access.read(MAIL_READ, reference, None, FixtureReader(Resolved(source, reference)))
    except UnavailableError:
        return "unavailable"


_replace = os.replace


def main() -> None:
    """Pause at a deterministic barrier, or report a lock-protected result."""
    store = FilePolicyStore(Path(sys.argv[1]))
    action = sys.argv[2]
    try:
        if action == "publish":
            with patch("limitaris.adapters.policy_file.os.replace", _pause_before_replace):
                store.change(Grant(MAIL_READ, ALLOWED), enabled=False)
            _emit("committed")
            return
        with store.serve() as policy:
            access = Access(policy)
            result = _read(access, ALLOWED, RECORD)
            if action == "pause":
                _emit("before-output")
                sys.stdin.buffer.read(1)
            _emit(result)
            if action == "snapshot":
                _emit(_read(access, DENIED, Reference(DENIED.kind, "other-fixture")))
                search_granted = any(g.operation == Operation.MAIL_SEARCH for g in policy.grants)
                _emit("search" if search_granted else "none")
    except PolicyBusyError:
        _emit("busy")


if __name__ == "__main__":
    main()
