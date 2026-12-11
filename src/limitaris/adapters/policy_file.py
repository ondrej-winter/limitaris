"""A private POSIX policy directory and a stable cross-process flock."""

from __future__ import annotations

import json
import os
import pwd
import stat
from contextlib import contextmanager, suppress
from fcntl import LOCK_EX, LOCK_NB, LOCK_SH, flock
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

from limitaris.core.access import (
    Grant,
    InvalidRequestError,
    Operation,
    Policy,
    PolicyBusyError,
    PolicyUnavailableError,
    Source,
    SourceKind,
)

if TYPE_CHECKING:
    from collections.abc import Generator

LOCK = "policy.lock"
POLICY = "policy.json"
MAX_POLICY_BYTES = 128 * 1024
DIRECTORY_MODE = 0o700
FILE_MODE = 0o600
OPEN_SAFE = os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK


class FilePolicyStore:
    """Serve immutable snapshots and publish changes under an exclusive lease."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory

    @classmethod
    def for_user(cls) -> FilePolicyStore:
        """Resolve one per-UID store independently of client environment overrides."""
        return cls(Path(pwd.getpwuid(os.geteuid()).pw_dir) / ".limitaris")

    @contextmanager
    def serve(self) -> Generator[Policy]:
        """Keep the shared lock through request handling and output."""
        with self._locked(LOCK_SH) as directory:
            try:
                policy = _load(directory)
            except PolicyUnavailableError:
                policy = Policy()
            yield policy

    def change(self, grant: Grant, *, enabled: bool) -> None:
        """Set or clear one grant under a nonblocking exclusive lock."""
        with self._locked(LOCK_EX) as directory:
            grants = set(_load(directory).grants)
            if enabled:
                grants.add(grant)
            else:
                grants.discard(grant)
            _publish(directory, Policy(frozenset(grants)))

    @contextmanager
    def _locked(self, mode: int) -> Generator[int]:
        try:
            self.directory.mkdir(mode=DIRECTORY_MODE, exist_ok=True)
        except OSError:
            raise PolicyUnavailableError from None
        try:
            directory = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY | OPEN_SAFE)
        except OSError:
            raise PolicyUnavailableError from None
        try:
            info = os.fstat(directory)
            if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != DIRECTORY_MODE:
                raise PolicyUnavailableError
            try:
                lock = _open_private(directory, LOCK, os.O_RDWR | os.O_CREAT)
            except OSError:
                raise PolicyUnavailableError from None
            try:
                try:
                    flock(lock, mode | LOCK_NB)
                except BlockingIOError:
                    raise PolicyBusyError from None
                except OSError:
                    raise PolicyUnavailableError from None
                yield directory
            finally:
                os.close(lock)
        finally:
            os.close(directory)


def _open_private(directory: int, name: str, flags: int) -> int:
    fd = os.open(name, flags | OPEN_SAFE, mode=FILE_MODE, dir_fd=directory)
    try:
        info = os.fstat(fd)
    except OSError:
        os.close(fd)
        raise
    if not (
        stat.S_ISREG(info.st_mode)
        and info.st_uid == os.geteuid()
        and info.st_nlink == 1
        and stat.S_IMODE(info.st_mode) == FILE_MODE
    ):
        os.close(fd)
        raise PolicyUnavailableError
    return fd


def _load(directory: int) -> Policy:
    try:
        with os.fdopen(_open_private(directory, POLICY, os.O_RDONLY), "rb") as file:
            data = file.read(MAX_POLICY_BYTES + 1)
    except FileNotFoundError:
        return Policy()
    except OSError:
        raise PolicyUnavailableError from None
    if not data:
        return Policy()
    if len(data) > MAX_POLICY_BYTES:
        raise PolicyUnavailableError
    try:
        raw = json.loads(data, object_pairs_hook=_unique)
        if (
            not isinstance(raw, dict)
            or raw.keys() != {"version", "grants"}
            or type(raw["version"]) is not int
            or raw["version"] != 1
            or not isinstance(raw["grants"], list)
        ):
            raise PolicyUnavailableError
        grants = frozenset(_decode_grant(row) for row in raw["grants"])
        if len(grants) != len(raw["grants"]):
            raise PolicyUnavailableError
    except (ValueError, RecursionError):
        raise PolicyUnavailableError from None
    return Policy(grants)


def _unique(items: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(items)
    if len(result) != len(items):
        raise PolicyUnavailableError
    return result


def _decode_grant(raw: object) -> Grant:
    if not isinstance(raw, dict) or raw.keys() != {"operation", "kind", "key"}:
        raise PolicyUnavailableError
    try:
        return Grant(Operation(raw["operation"]), Source(SourceKind(raw["kind"]), raw["key"]))
    except (TypeError, InvalidRequestError):
        raise PolicyUnavailableError from None


def _publish(directory: int, policy: Policy) -> None:
    grants = sorted(policy.grants, key=lambda grant: (grant.operation, grant.source))
    rows = [{"operation": g.operation, "kind": g.source.kind, "key": g.source.key} for g in grants]
    data = json.dumps({"version": 1, "grants": rows}, separators=(",", ":")).encode() + b"\n"
    if len(data) > MAX_POLICY_BYTES:
        raise PolicyUnavailableError
    temp = f".policy-{uuid4().hex}.tmp"
    try:
        fd = os.open(
            temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | OPEN_SAFE, mode=FILE_MODE, dir_fd=directory
        )
        try:
            with os.fdopen(fd, "wb") as file:
                file.write(data)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temp, POLICY, src_dir_fd=directory, dst_dir_fd=directory)
        finally:
            with suppress(FileNotFoundError):
                os.unlink(temp, dir_fd=directory)
    except OSError:
        raise PolicyUnavailableError from None
