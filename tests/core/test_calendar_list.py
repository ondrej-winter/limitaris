import asyncio
from dataclasses import dataclass, field

import pytest

from limitaris.core.access import (
    Access,
    Grant,
    NativePermissionError,
    Operation,
    Policy,
    Source,
    SourceKind,
    UnavailableError,
)
from limitaris.core.calendar import CalendarSource, list_sources
from limitaris.core.scan import Limits

FIRST = Source(SourceKind.CALENDAR, "first")
SECOND = Source(SourceKind.CALENDAR, "second")
DENIED = Source(SourceKind.CALENDAR, "denied")
SAME_NAME = "Same name"


@dataclass
class Calendars:
    records: dict[Source, CalendarSource | Exception | None]
    calls: list[Source] = field(default_factory=list)

    async def calendar(self, source: Source) -> CalendarSource | None:
        self.calls.append(source)
        record = self.records[source]
        if isinstance(record, Exception):
            raise record
        return record


def _access(*src: Source) -> Access:
    return Access(Policy(frozenset(Grant(Operation.CALENDAR_LIST, s) for s in src)))


def test_same_names_keep_exact_distinct_sources() -> None:
    fake = Calendars(
        {
            FIRST: CalendarSource(FIRST, SAME_NAME),
            SECOND: CalendarSource(SECOND, SAME_NAME),
            DENIED: CalendarSource(DENIED, "private"),
        }
    )
    result = asyncio.run(list_sources(_access(FIRST, SECOND), None, fake, Limits()))
    assert result.matches == (CalendarSource(FIRST, SAME_NAME), CalendarSource(SECOND, SAME_NAME))
    assert fake.calls == [FIRST, SECOND]
    assert result.complete
    assert not result.omitted_matches


def test_partial_and_all_unavailable_calendars() -> None:
    fake = Calendars({FIRST: NativePermissionError(), SECOND: CalendarSource(SECOND, SAME_NAME)})
    result = asyncio.run(list_sources(_access(FIRST, SECOND), None, fake, Limits()))
    assert result.matches == (CalendarSource(SECOND, SAME_NAME),)
    assert not result.complete
    with pytest.raises(NativePermissionError):
        asyncio.run(list_sources(_access(FIRST), None, fake, Limits()))
    fake.records[FIRST] = CalendarSource(DENIED, "unexpected")
    fake.records[SECOND] = None
    with pytest.raises(UnavailableError):
        asyncio.run(list_sources(_access(FIRST, SECOND), None, fake, Limits()))


def test_listing_bounds_work_separately_from_observed_omissions() -> None:
    fake = Calendars({FIRST: CalendarSource(FIRST, "a"), SECOND: CalendarSource(SECOND, "b")})
    bounded = asyncio.run(list_sources(_access(FIRST, SECOND), None, fake, Limits(candidates=1)))
    assert not bounded.complete
    assert not bounded.omitted_matches
    assert fake.calls == [FIRST]
    capped = asyncio.run(list_sources(_access(FIRST, SECOND), None, fake, Limits(results=1)))
    assert capped.complete
    assert capped.omitted_matches
