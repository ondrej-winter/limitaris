"""Calendar operations using only exact, independently granted sources."""

from __future__ import annotations

import asyncio
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from typing import TYPE_CHECKING, Protocol

from limitaris.core.access import InvalidRequestError, Operation, SourceKind, UnavailableError
from limitaris.core.scan import Batch, Matches, collect

if TYPE_CHECKING:
    from datetime import date, tzinfo

    from limitaris.core.access import Access, Reference, Resolved, ScopedReader, Source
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


_MAX_WINDOW = timedelta(days=31)
_MAX_SUMMARY = 4096
_MAX_ZONE_LABEL = 128


def _utc(value: date | datetime, zone: tzinfo) -> datetime:
    if isinstance(value, datetime):
        if value.utcoffset() is None:
            raise ValueError
        return value.astimezone(UTC)
    return datetime.combine(value, time.min, tzinfo=zone).astimezone(UTC)


@dataclass(frozen=True, slots=True)
class CalendarWindow:
    """An accepted half-open window; civil dates use midnight in the query zone."""

    start: date | datetime
    end: date | datetime
    zone: tzinfo = UTC

    def __post_init__(self) -> None:
        try:
            start, end = self.bounds()
        except (ValueError, OverflowError):
            raise InvalidRequestError from None
        if end <= start or end - start > _MAX_WINDOW:
            raise InvalidRequestError

    def bounds(self) -> tuple[datetime, datetime]:
        """Get comparable UTC instants without erasing the query zone."""
        return _utc(self.start, self.zone), _utc(self.end, self.zone)


@dataclass(frozen=True, slots=True)
class Timed:
    """Preserve native offsets and optionally the native zone label."""

    start: datetime
    end: datetime
    time_zone: str | None = None

    def __post_init__(self) -> None:
        start, end = self.bounds(UTC)
        if end < start or (self.time_zone is not None and len(self.time_zone) > _MAX_ZONE_LABEL):
            raise ValueError

    def bounds(self, _zone: tzinfo) -> tuple[datetime, datetime]:
        """Return timed instants independently of the query zone."""
        return _utc(self.start, UTC), _utc(self.end, UTC)


@dataclass(frozen=True, slots=True)
class AllDay:
    """All-day dates remain civil dates, with an exclusive ending date."""

    start: date
    end: date

    def __post_init__(self) -> None:
        if (
            isinstance(self.start, datetime)
            or isinstance(self.end, datetime)
            or self.end <= self.start
        ):
            raise ValueError

    def bounds(self, zone: tzinfo) -> tuple[datetime, datetime]:
        """Interpret civil midnights in the query zone for overlap only."""
        return _utc(self.start, zone), _utc(self.end, zone)


type Timing = Timed | AllDay


@dataclass(frozen=True, slots=True)
class Occurrence:
    """One effective occurrence and the source that actually provided it."""

    identity: Resolved
    summary: str
    timing: Timing


class CalendarSearch(Protocol):
    """Fetch effective occurrences within one exact source, never series masters."""

    async def events(
        self, source: Source, budget: int, window: CalendarWindow, /
    ) -> Batch[Occurrence]:
        """Return bounded observations and report any native narrowing or failure."""
        ...

    async def still_in_source(self, identity: Resolved, /) -> bool:
        """Check exact occurrence provenance without reading other calendars."""
        ...


def _overlaps(lower: datetime, upper: datetime, start: datetime, end: datetime) -> bool:
    if start == end:
        return lower <= start < upper
    return start < upper and end > lower


async def search_events(
    access: Access,
    requested: tuple[Source, ...] | None,
    window: CalendarWindow,
    adapter: CalendarSearch,
    limits: Limits,
) -> Matches[Occurrence]:
    """Apply the exact overlap and ordering rules without changing civil dates."""
    sources = access.scope(Operation.CALENDAR_SEARCH, requested)
    lower, upper = window.bounds()

    async def scan(source: Source, budget: int) -> Batch[Occurrence]:
        return await adapter.events(source, budget, window)

    async with asyncio.timeout(limits.seconds):
        rows, complete = await collect(sources, limits.candidates, scan)
        refs = Counter(row.identity.reference for _, row in rows)
        matches: list[tuple[datetime, Occurrence]] = []
        for source, row in rows:
            identity = row.identity
            if (
                identity.source != source
                or identity.reference.kind is not SourceKind.CALENDAR
                or refs[identity.reference] != 1
                or len(row.summary) > _MAX_SUMMARY
            ):
                complete = False
                continue
            start, end = row.timing.bounds(window.zone)
            if not _overlaps(lower, upper, start, end):
                continue
            if not await adapter.still_in_source(identity):
                complete = False
                continue
            matches.append((start, row))
    matches.sort(key=lambda hit: (hit[0], hit[1].identity.reference.key))
    return Matches(
        tuple(row for _, row in matches[: limits.results]),
        complete,
        len(matches) > limits.results,
    )


@dataclass(frozen=True, slots=True)
class EventDetail:
    """The two values an event-read grant can disclose."""

    summary: str
    timing: Timing


def read_event(
    access: Access,
    requested: tuple[Source, ...] | None,
    reference: Reference,
    adapter: ScopedReader[EventDetail],
) -> EventDetail:
    """Dereference an exact current occurrence, never an arbitrary series member."""
    event = access.read(Operation.CALENDAR_READ, reference, requested, adapter)
    if len(event.summary) > _MAX_SUMMARY:
        raise UnavailableError
    return event
