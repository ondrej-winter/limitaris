"""Explicit production registration shared by the shell and stdio process."""

from __future__ import annotations

from typing import TYPE_CHECKING

from limitaris.adapters.eventkit import EventKitCalendar
from limitaris.core.scan import Limits
from limitaris.interfaces.calendar import list_endpoint

if TYPE_CHECKING:
    from limitaris.interfaces.contract import Endpoint

CALENDAR = EventKitCalendar()
PRODUCTION_ENDPOINTS: tuple[Endpoint, ...] = (
    list_endpoint(CALENDAR, Limits(candidates=32, results=32, seconds=12)),
)
