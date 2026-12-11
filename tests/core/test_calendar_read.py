from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

import pytest

from limitaris.core.access import (
    Access,
    Grant,
    Operation,
    Policy,
    Reference,
    Resolved,
    ScopedRecord,
    Source,
    SourceKind,
    UnavailableError,
)
from limitaris.core.calendar import AllDay, EventDetail, Timed, read_event

CALENDAR = Source(SourceKind.CALENDAR, "calendar")
OUTSIDE = Source(SourceKind.CALENDAR, "outside")
FIRST = Reference(SourceKind.CALENDAR, "series-first")
LATER = Reference(SourceKind.CALENDAR, "series-later")
ALL_DAY = Reference(SourceKind.CALENDAR, "all-day")
NOW = datetime(2026, 12, 11, 12, tzinfo=UTC)
LATER_EVENT = EventDetail("recurring", Timed(NOW + timedelta(days=7), NOW + timedelta(days=7)))
ALL_DAY_EVENT = EventDetail("all day", AllDay(date(2026, 12, 11), date(2026, 12, 12)))
FIXTURES = {
    FIRST: EventDetail("recurring", Timed(NOW, NOW)),
    LATER: LATER_EVENT,
    ALL_DAY: ALL_DAY_EVENT,
}
ALLOWED = Access(Policy(frozenset({Grant(Operation.CALENDAR_READ, CALENDAR)})))


@dataclass
class Fake:
    source: Source = CALENDAR
    move_before_read: bool = False
    reads: int = 0

    def locate(self, scope: tuple[Source, ...], reference: Reference) -> Resolved | None:
        if self.source in scope and reference in FIXTURES:
            return Resolved(self.source, reference)
        return None

    def read_scoped(self, identity: Resolved) -> ScopedRecord[EventDetail] | None:
        if self.move_before_read:
            self.source = OUTSIDE
        if identity != self.locate((identity.source,), identity.reference):
            return None
        self.reads += 1
        return ScopedRecord(identity, FIXTURES[identity.reference])


def test_later_occurrence_never_resolves_to_series_first() -> None:
    fake = Fake()
    assert read_event(ALLOWED, None, LATER, fake) == LATER_EVENT
    assert read_event(ALLOWED, None, ALL_DAY, fake) == ALL_DAY_EVENT
    assert FIXTURES[FIRST] != LATER_EVENT


def test_denied_stale_and_missing_occurrences_are_indistinguishable() -> None:
    search_only = Access(Policy(frozenset({Grant(Operation.CALENDAR_SEARCH, CALENDAR)})))
    fake = Fake(move_before_read=True)
    for access, reference in (
        (search_only, LATER),
        (ALLOWED, LATER),
        (ALLOWED, Reference(SourceKind.CALENDAR, "unknown")),
    ):
        with pytest.raises(UnavailableError, match=r"^unavailable$"):
            read_event(access, None, reference, fake)
    assert fake.reads == 0
