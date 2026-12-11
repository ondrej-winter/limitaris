"""Explicit production registration shared by the shell and stdio process."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from limitaris.interfaces.contract import Endpoint

# Product operations are registered only after the relevant verified native slices.
PRODUCTION_ENDPOINTS: tuple[Endpoint, ...] = ()
