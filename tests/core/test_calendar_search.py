from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from limitaris.core.access import (
    Access,
    Grant,
    InvalidRequestError,
    NativePermissionError,
    Operation,
    Policy,
    Reference,
    Resolved,
    Source,
    SourceKind,
    UnavailableError,
)
from limitaris.core.calendar import AllDay, CalendarWindow, Occurrence, Timed, search_events
from limitaris.core.scan import Batch, Limits

SOURCE = Source(SourceKind.CALENDAR, "first")
DENIED = Source(SourceKind.CALENDAR, "denied")
OTHER = Source(SourceKind.CALENDAR, "other")
DST = CalendarWindow(date(2026, 3, 29), date(2026, 3, 30), ZoneInfo("Europe/Prague"))
BEFORE = datetime(2026, 3, 28, 23, tzinfo=UTC)
AFTER = datetime(2026, 3, 29, 22, tzinfo=UTC)
MIDDLE = datetime(2026, 3, 29, 11, tzinfo=UTC)


def _row(key: str, timing: Timed | AllDay, source: Source = SOURCE) -> Occurrence:
    return Occurrence(Resolved(source, Reference(SourceKind.CALENDAR, key)), "Fixture", timing)


def _access(*src: Source) -> Access:
    return Access(Policy(frozenset(Grant(Operation.CALENDAR_SEARCH, s) for s in src)))


@dataclass
class FixtureEvents:
    replies: dict[Source, Batch[Occurrence] | Exception]
    moved: set[Resolved] = field(default_factory=set)
    contacts: list[tuple[Source, int, CalendarWindow]] = field(default_factory=list)

    async def events(
        self, source: Source, budget: int, window: CalendarWindow
    ) -> Batch[Occurrence]:
        self.contacts.append((source, budget, window))
        reply = self.replies[source]
        if isinstance(reply, Exception):
            raise reply
        return reply

    async def still_in_source(self, identity: Resolved) -> bool:
        return identity not in self.moved


def test_query_zone_dst_and_exact_overlap_boundaries() -> None:
    assert DST.bounds() == (BEFORE, AFTER)
    all_day = AllDay(date(2026, 3, 29), date(2026, 3, 30))
    rows = (
        _row("ends-at-start", Timed(BEFORE - timedelta(hours=1), BEFORE)),
        _row("starts-at-end", Timed(AFTER, AFTER + timedelta(hours=1))),
        _row("instant-at-start", Timed(BEFORE, BEFORE)),
        _row("instant-at-end", Timed(AFTER, AFTER)),
        _row("overlap", Timed(BEFORE - timedelta(hours=1), MIDDLE)),
        _row("later-detached", Timed(MIDDLE, AFTER)),
        _row("all-day", all_day),
        _row("tomorrow", AllDay(date(2026, 3, 30), date(2026, 3, 31))),
    )
    fake = FixtureEvents({SOURCE: Batch(rows, examined=len(rows))})
    result = asyncio.run(search_events(_access(SOURCE), None, DST, fake, Limits()))
    assert result.complete
    assert not result.omitted_matches
    assert [row.identity.reference.key for row in result.matches] == [
        "overlap",
        "all-day",
        "instant-at-start",
        "later-detached",
    ]
    assert result.matches[1].timing == all_day
    assert fake.contacts == [(SOURCE, Limits().candidates, DST)]


def test_source_and_omission_bounds_and_wrong_provenance() -> None:
    stale = _row("stale", Timed(BEFORE, BEFORE))
    fake = FixtureEvents(
        {
            SOURCE: Batch(
                (
                    _row("wrong", Timed(BEFORE, BEFORE), DENIED),
                    _row("z", Timed(MIDDLE, AFTER)),
                    _row("a", Timed(BEFORE, BEFORE)),
                    stale,
                ),
                examined=4,
                complete=False,
            ),
            OTHER: NativePermissionError(),
        },
        moved={stale.identity},
    )
    response = asyncio.run(
        search_events(_access(SOURCE, OTHER), None, DST, fake, Limits(results=1))
    )
    assert not response.complete
    assert response.omitted_matches
    assert [row.identity.reference.key for row in response.matches] == ["a"]
    fake.contacts.clear()
    with pytest.raises(UnavailableError):
        asyncio.run(search_events(_access(SOURCE), (SOURCE, DENIED), DST, fake, Limits()))
    assert fake.contacts == []


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (date(2026, 1, 1), date(2026, 2, 2)),
        (date(2026, 3, 30), date(2026, 3, 29)),
        (BEFORE.replace(tzinfo=None), AFTER),
    ],
)
def test_bad_windows_never_become_shortened_searches(start: date, end: date) -> None:
    with pytest.raises(InvalidRequestError):
        CalendarWindow(start, end)


def test_timed_order_uses_instants_even_across_a_repeated_hour() -> None:
    zone = ZoneInfo("Europe/Prague")
    first = datetime(2026, 10, 25, 2, 50, tzinfo=zone, fold=0)
    second = datetime(2026, 10, 25, 2, 10, tzinfo=zone, fold=1)
    timing = Timed(first, second, "Europe/Prague")
    assert timing.bounds(UTC)[1] > timing.bounds(UTC)[0]
    with pytest.raises(ValueError, match=r"^$"):
        Timed(second, first)


@pytest.mark.parametrize("complete", [False, True])
@pytest.mark.parametrize("cap", [1, 2])
def test_search_reports_coverage_and_caps_independently(*, complete: bool, cap: int) -> None:
    fake = FixtureEvents(
        {
            SOURCE: Batch(
                (
                    _row("tie-b", Timed(BEFORE, BEFORE)),
                    _row("tie-a", Timed(BEFORE, BEFORE)),
                ),
                examined=2,
                complete=complete,
            ),
        }
    )
    result = asyncio.run(search_events(_access(SOURCE), None, DST, fake, Limits(results=cap)))
    assert result.complete is complete
    assert result.omitted_matches is (cap == 1)
    assert result.matches[0].identity.reference.key == "tie-a"


def test_omitted_query_zone_uses_utc() -> None:
    window = CalendarWindow(date(2026, 3, 29), date(2026, 3, 30))
    start, end = window.bounds()
    assert start == datetime(2026, 3, 29, tzinfo=UTC)
    assert end - start == timedelta(days=1)


def test_all_day_bounds_are_exclusive_civil_dates() -> None:
    with pytest.raises(ValueError, match=r"^$"):
        AllDay(date(2026, 3, 29), date(2026, 3, 29))
