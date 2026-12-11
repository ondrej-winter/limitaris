import json
import os
from pathlib import Path

import pytest

from limitaris.adapters.policy_file import FilePolicyStore
from limitaris.core.access import (
    Grant,
    Operation,
    Policy,
    PolicyUnavailableError,
    Source,
    SourceKind,
)

FILE_MODE = 0o600
DIRECTORY_MODE = 0o700
GRANT = Grant(Operation.MAIL_READ, Source(SourceKind.MAIL, "account.inbox"))


def test_exact_grant_and_revoke_with_a_stable_lock(tmp_path: Path) -> None:
    directory = tmp_path / "policy"
    store = FilePolicyStore(directory)
    with store.serve() as policy:
        assert policy == Policy()
    lock = (directory / "policy.lock").stat()
    store.change(GRANT, enabled=True)
    with store.serve() as policy:
        assert policy.grants == {GRANT}
    store.change(GRANT, enabled=False)
    with store.serve() as policy:
        assert policy == Policy()
    assert (directory / "policy.lock").stat().st_ino == lock.st_ino
    assert (directory / "policy.json").stat().st_mode & 0o777 == FILE_MODE
    assert directory.stat().st_mode & 0o777 == DIRECTORY_MODE


@pytest.mark.parametrize(
    "raw",
    [
        b"{broken",
        b'{"version":1,"version":1,"grants":[]}',
        b'{"version":true,"grants":[]}',
        b'{"version":1,"grants":[{"operation":"mail_read","kind":"calendar","key":"a"}]}',
        b'{"version":1,"grants":[{"operation":"mail_read","kind":"mail","key":"a"},{}]}',
        b'{"version":1,"grants":[],"other":0}',
        b"[" * 1500,
        b" " * (128 * 1024 + 1),
    ],
)
def test_malformed_policy_grants_nothing_and_is_not_silently_overwritten(
    tmp_path: Path, raw: bytes
) -> None:
    directory = tmp_path / "policy"
    directory.mkdir(mode=0o700)
    path = directory / "policy.json"
    path.write_bytes(raw)
    path.chmod(0o600)
    store = FilePolicyStore(directory)
    with store.serve() as policy:
        assert policy == Policy()
    with pytest.raises(PolicyUnavailableError, match=r"^policy unavailable$"):
        store.change(GRANT, enabled=True)
    assert path.read_bytes() == raw


def test_policy_symlink_never_enters_the_grant_set(tmp_path: Path) -> None:
    path = tmp_path / "external"
    path.write_text(json.dumps({"version": 1, "grants": []}))
    directory = tmp_path / "policy"
    directory.mkdir(mode=0o700)
    (directory / "policy.json").symlink_to(path)
    with FilePolicyStore(directory).serve() as policy:
        assert policy == Policy()
    with pytest.raises(PolicyUnavailableError):
        FilePolicyStore(directory).change(GRANT, enabled=True)
    assert (directory / "policy.json").is_symlink()


@pytest.mark.parametrize("unsafe_lock", ["permissions", "hardlink", "fifo", "symlink"])
def test_invalid_lock_is_not_used(tmp_path: Path, unsafe_lock: str) -> None:
    directory = tmp_path / "policy"
    directory.mkdir(mode=0o700)
    lock = directory / "policy.lock"
    external = tmp_path / "external"
    external.touch(mode=0o600)
    if unsafe_lock == "permissions":
        lock.touch(mode=0o644)
    elif unsafe_lock == "hardlink":
        os.link(external, lock)
    elif unsafe_lock == "fifo":
        os.mkfifo(lock, mode=0o600)
    else:
        lock.symlink_to(external)
    with pytest.raises(PolicyUnavailableError), FilePolicyStore(directory).serve():
        pytest.fail("unvalidated lock")


@pytest.mark.parametrize("unsafe_directory", ["permissions", "symlink", "file"])
def test_store_requires_a_private_real_directory(tmp_path: Path, unsafe_directory: str) -> None:
    directory = tmp_path / "policy"
    if unsafe_directory == "permissions":
        directory.mkdir(mode=0o755)
    elif unsafe_directory == "symlink":
        real = tmp_path / "real"
        real.mkdir(mode=0o700)
        directory.symlink_to(real)
    else:
        directory.touch()
    with pytest.raises(PolicyUnavailableError), FilePolicyStore(directory).serve():
        pytest.fail("unvalidated directory")


def test_failed_atomic_publish_keeps_previous_policy_and_removes_temp(
    tmp_path: Path, monkeypatch
) -> None:
    directory = tmp_path / "policy"
    store = FilePolicyStore(directory)
    store.change(GRANT, enabled=True)
    before = (directory / "policy.json").read_bytes()

    def fail(*_args: object, **_kwargs: object) -> None:
        raise OSError

    monkeypatch.setattr(os, "replace", fail)
    with pytest.raises(PolicyUnavailableError):
        store.change(GRANT, enabled=False)
    assert (directory / "policy.json").read_bytes() == before
    assert {path.name for path in directory.iterdir()} == {"policy.json", "policy.lock"}
    with store.serve() as policy:
        assert policy.grants == {GRANT}


def test_empty_file_grants_nothing(tmp_path: Path) -> None:
    directory = tmp_path / "policy"
    directory.mkdir(mode=0o700)
    path = directory / "policy.json"
    path.touch(mode=0o600)
    with FilePolicyStore(directory).serve() as policy:
        assert policy == Policy()


def test_default_store_does_not_consult_home_environment(tmp_path: Path, monkeypatch) -> None:
    # Construct only; never open the current operator's store.
    original = FilePolicyStore.for_user().directory
    monkeypatch.setenv("HOME", str(tmp_path))
    assert FilePolicyStore.for_user().directory == original
