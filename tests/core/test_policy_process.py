from __future__ import annotations

import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from selectors import EVENT_READ, DefaultSelector
from typing import TYPE_CHECKING

import pytest

from limitaris.adapters.policy_file import FilePolicyStore
from limitaris.core.access import Grant, PolicyBusyError
from tests.core.test_access import ALLOWED, DENIED, MAIL_READ, MAIL_SEARCH, PRIVATE

if TYPE_CHECKING:
    from collections.abc import Generator

ROOT = Path(__file__).resolve().parents[2]


@contextmanager
def worker(directory: Path, action: str) -> Generator[subprocess.Popen[bytes]]:
    with subprocess.Popen(  # noqa: S603
        [sys.executable, "-m", "tests.core.policy_worker", str(directory), action],
        cwd=ROOT,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as process:
        try:
            yield process
        finally:
            if process.poll() is None:
                process.kill()
            process.wait(timeout=10)


def line(process: subprocess.Popen[bytes]) -> bytes:
    assert process.stdout is not None
    with DefaultSelector() as selector:
        selector.register(process.stdout, EVENT_READ)
        assert selector.select(10), "fixture barrier timed out"
        return process.stdout.readline()


def test_pause_refuse_stop_apply_restart(tmp_path: Path) -> None:
    directory = tmp_path / "policy"
    store = FilePolicyStore(directory)
    grant = Grant(MAIL_READ, ALLOWED)
    store.change(grant, enabled=True)
    store.change(Grant(MAIL_READ, DENIED), enabled=True)
    store.change(Grant(MAIL_SEARCH, ALLOWED), enabled=True)
    before = (directory / "policy.json").read_bytes()
    with worker(directory, "pause") as first, worker(directory, "pause") as second:
        assert line(first) == line(second) == b"before-output\n"
        with pytest.raises(PolicyBusyError):
            store.change(grant, enabled=False)
        assert (directory / "policy.json").read_bytes() == before
        first.terminate()
        assert first.communicate(timeout=10) == (b"", b"")
        with pytest.raises(PolicyBusyError):
            store.change(grant, enabled=False)
        second.terminate()
        assert second.communicate(timeout=10) == (b"", b"")
    store.change(grant, enabled=False)
    with worker(directory, "snapshot") as restarted:
        out, err = restarted.communicate(timeout=10)
        assert restarted.returncode == 0
        assert err == b""
        assert out == f"unavailable\n{PRIVATE}\nsearch\n".encode()


def test_startup_cannot_load_a_policy_during_publish(tmp_path: Path) -> None:
    directory = tmp_path / "policy"
    store = FilePolicyStore(directory)
    store.change(Grant(MAIL_READ, ALLOWED), enabled=True)
    path = directory / "policy.json"
    previous = path.read_bytes()
    with worker(directory, "publish") as publisher:
        assert line(publisher) == b"before-replace\n"
        with worker(directory, "snapshot") as reader:
            assert reader.communicate(timeout=10) == (b"busy\n", b"")
        assert path.read_bytes() == previous
        assert publisher.communicate(b"!", timeout=10) == (b"committed\n", b"")
    assert path.read_bytes() != previous
    with store.serve() as policy:
        assert not policy.grants
