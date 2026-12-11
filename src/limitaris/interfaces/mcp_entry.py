"""Entrypoint that loads the optional SDK only when serving stdio."""

from __future__ import annotations

import sys

from limitaris.adapters.policy_file import FilePolicyStore
from limitaris.interfaces.contract import Category, diagnostic
from limitaris.interfaces.registration import PRODUCTION_ENDPOINTS


def main() -> int:
    """Run the production stdio server with no remote or policy override options."""
    if sys.argv[1:]:
        diagnostic("stdio", Category.INVALID)
        return 2
    try:
        from limitaris.interfaces.mcp_stdio import run_stdio  # noqa: PLC0415
    except ImportError:
        diagnostic("stdio", Category.UNAVAILABLE)
        return 1
    try:
        store = FilePolicyStore.for_user()
    except KeyError:
        diagnostic("stdio", Category.POLICY_UNAVAILABLE)
        return 1
    return run_stdio(store, PRODUCTION_ENDPOINTS)


if __name__ == "__main__":
    raise SystemExit(main())
