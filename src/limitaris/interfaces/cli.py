"""Limitaris operator command entry point."""

from __future__ import annotations

import argparse
from importlib.metadata import version


def main() -> int:
    """Parse operator arguments and report the installed version on request."""
    parser = argparse.ArgumentParser(prog="limitaris", allow_abbrev=False)
    parser.add_argument("--version", action="version", version=f"limitaris {version('limitaris')}")
    parser.parse_args()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
