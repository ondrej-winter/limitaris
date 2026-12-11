import os
import subprocess
import sys
from importlib.metadata import version
from importlib.util import find_spec

import pytest

from limitaris.interfaces.cli import main


def test_core_package_imports_on_python_313() -> None:
    code = (
        "import sys; import limitaris.core; "
        "assert sys.version_info[:2] == (3, 13); "
        "assert 'mcp' not in sys.modules; "
        "assert 'limitaris.adapters' not in sys.modules"
    )
    subprocess.run([sys.executable, "-I", "-c", code], check=True)  # noqa: S603


def test_clean_core_environment() -> None:
    if os.environ.get("LIMITARIS_CHECK_CORE_ONLY") == "1":
        assert find_spec("mcp") is None
        assert find_spec("EventKit") is None
        assert find_spec("objc") is None


def test_cli_without_arguments(monkeypatch, capsys) -> None:
    monkeypatch.setattr(sys, "argv", ["limitaris"])
    assert main() == 0
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize(
    ("argument", "expected"),
    [
        ("--version", (0, f"limitaris {version('limitaris')}\n", "")),
        ("--help", (0, "usage: limitaris", "")),
        ("--unknown", (2, "", "error:")),
    ],
)
def test_cli_options(monkeypatch, capsys, argument: str, expected: tuple[int, str, str]) -> None:
    monkeypatch.setattr(sys, "argv", ["limitaris", argument])
    status, stdout, stderr = expected
    if status == 0:
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == 0
    else:
        assert main() == status
    result = capsys.readouterr()
    assert (stdout in result.out) if stdout else (result.out == "")
    assert (stderr in result.err) if stderr else (result.err == "")
