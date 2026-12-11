"""Calendar operations using only exact, independently granted sources."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from limitaris.core.access import Operation, UnavailableError
from limitaris.core.scan import Batch, Matches, collect

if TYPE_CHECKING:
    from limitaris.core.access import Access, Source
    from limitaris.core.scan import Limits

_MAX_CALENDAR_NAME = 4096


@dataclass(frozen=True, slots=True)
class CalendarSource:
    """A display name attached to an exact, opaque calendar identity."""

    source: Source
    name: str


class CalendarListing(Protocol):
    """Provide calendar metadata without reading events."""

    async def calendar(self, source: Source, /) -> CalendarSource | None:
        """Look up one exact calendar; never substitute a same-named source."""
        ...


async def list_sources(
    access: Access,
    requested: tuple[Source, ...] | None,
    adapter: CalendarListing,
    limits: Limits,
) -> Matches[CalendarSource]:
    """List only exact grants, preserving incomplete coverage."""
    sources = access.scope(Operation.CALENDAR_LIST, requested)
    bounded = sources[: limits.candidates]

    async def read(source: Source, _budget: int) -> Batch[CalendarSource]:
        row = await adapter.calendar(source)
        if row is None or row.source != source or len(row.name) > _MAX_CALENDAR_NAME:
            raise UnavailableError
        return Batch((row,), examined=1)

    async with asyncio.timeout(limits.seconds):
        rows, complete = await collect(bounded, limits.candidates, read)
    calendars = sorted(
        (row for _, row in rows), key=lambda row: (row.name.casefold(), row.source.key)
    )
    return Matches(
        tuple(calendars[: limits.results]),
        complete and len(sources) == len(bounded),
        len(calendars) > limits.results,
    )
