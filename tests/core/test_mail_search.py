from __future__ import annotations

import asyncio
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime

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
from limitaris.core.mail import MailCandidate, MailQuery, search
from limitaris.core.scan import Batch, Limits

ALLOWED = Source(SourceKind.MAIL, "alpha")
OTHER = Source(SourceKind.MAIL, "beta")
DENIED = Source(SourceKind.MAIL, "denied")
STAMP = datetime(2026, 12, 11, tzinfo=UTC)
LIMITS = Limits(candidates=4, results=2, seconds=0.1)


def candidate(
    key: str, *, source: Source = ALLOWED, body_match: bool | None = True
) -> MailCandidate:
    return MailCandidate(
        Resolved(source, Reference(SourceKind.MAIL, key)),
        sender="Synthetic Sender",
        subject="Fixture subject",
        received=STAMP,
        body_match=body_match,
    )


@dataclass
class Fake:
    batches: dict[Source, Batch[MailCandidate] | Exception]
    moved: set[Resolved] = field(default_factory=set)
    calls: list[tuple[Source, int, str | None]] = field(default_factory=list)

    async def scan(self, source: Source, budget: int, body: str | None) -> Batch[MailCandidate]:
        self.calls.append((source, budget, body))
        reply = self.batches[source]
        if isinstance(reply, Exception):
            raise reply
        return reply

    async def still_in_source(self, identity: Resolved) -> bool:
        return identity not in self.moved


def permission(*sources: Source) -> Access:
    return Access(Policy(frozenset(Grant(Operation.MAIL_SEARCH, source) for source in sources)))


def test_mail_search_uses_only_search_grants_and_returns_newest_ties() -> None:
    fake = Fake(
        {
            ALLOWED: Batch((candidate("c"), candidate("a"), candidate("b")), examined=3),
            DENIED: Batch((candidate("private", source=DENIED),), examined=1),
        }
    )
    result = asyncio.run(
        search(permission(ALLOWED), None, MailQuery(body="body-only"), fake, LIMITS)
    )
    assert [row.reference.key for row in result.matches] == ["a", "b"]
    assert fake.calls == [(ALLOWED, 4, "body-only")]
    assert result.complete
    assert result.omitted_matches


def test_mail_search_rejects_mixed_scope_before_dispatch() -> None:
    fake = Fake({})
    with pytest.raises(UnavailableError):
        asyncio.run(search(permission(ALLOWED), (ALLOWED, DENIED), MailQuery(), fake, LIMITS))
    assert fake.calls == []


def test_unavailable_body_and_movement_are_incomplete_without_disclosure() -> None:
    moved = candidate("moved")
    fake = Fake(
        {
            ALLOWED: Batch(
                (candidate("unknown", body_match=None), moved, candidate("foreign", source=DENIED)),
                examined=3,
            )
        },
        moved={moved.identity},
    )
    response = asyncio.run(
        search(permission(ALLOWED), None, MailQuery(body="body-only"), fake, LIMITS)
    )
    assert response.matches == ()
    assert not response.complete
    assert not response.omitted_matches


def test_bounds_and_partial_permission_do_not_imply_complete_zero() -> None:
    fake = Fake({ALLOWED: NativePermissionError(), OTHER: Batch((), examined=0)})
    outcome = asyncio.run(search(permission(ALLOWED, OTHER), None, MailQuery(), fake, LIMITS))
    assert outcome.matches == ()
    assert not outcome.complete
    with pytest.raises(NativePermissionError):
        asyncio.run(search(permission(ALLOWED), None, MailQuery(), fake, LIMITS))
    fake.batches[ALLOWED] = Batch((), examined=LIMITS.candidates)
    fake.calls.clear()
    outcome = asyncio.run(search(permission(ALLOWED, OTHER), None, MailQuery(), fake, LIMITS))
    assert not outcome.complete
    assert [source for source, _, _ in fake.calls] == [ALLOWED]


def test_metadata_filter_is_local_and_half_open() -> None:
    correct = candidate("matches")
    wrong = (
        replace(candidate("sender"), sender="Other"),
        replace(candidate("subject"), subject="Other"),
        replace(candidate("cutoff"), received=STAMP.replace(hour=1)),
    )
    fake = Fake({ALLOWED: Batch((*wrong, correct), examined=4)})
    query = MailQuery(sender="synthetic", subject="subject", start=STAMP, end=STAMP.replace(hour=1))
    outcome = asyncio.run(search(permission(ALLOWED), None, query, fake, LIMITS))
    assert [row.reference.key for row in outcome.matches] == ["matches"]
    assert outcome.complete
    assert not outcome.omitted_matches


@pytest.mark.parametrize(
    "options", [{"subject": " "}, {"body": "x" * 257}, {"start": STAMP, "end": STAMP}]
)
def test_bad_mail_query(options) -> None:
    with pytest.raises(InvalidRequestError):
        MailQuery(**options)


def test_malformed_adapter_budget_fails_explicitly() -> None:
    fake = Fake({ALLOWED: Batch((candidate("item"),), examined=0)})
    with pytest.raises(ValueError, match=r"^$"):
        asyncio.run(search(permission(ALLOWED), None, MailQuery(), fake, LIMITS))


def test_unavailable_source_can_leave_partial_observed_results() -> None:
    fake = Fake({ALLOWED: OSError(), OTHER: Batch((candidate("item", source=OTHER),), examined=1)})
    outcome = asyncio.run(search(permission(ALLOWED, OTHER), None, MailQuery(), fake, LIMITS))
    assert [row.reference.key for row in outcome.matches] == ["item"]
    assert not outcome.complete
    with pytest.raises(UnavailableError):
        asyncio.run(search(permission(ALLOWED), None, MailQuery(), fake, LIMITS))


def test_validates_limits_and_timezone_awareness() -> None:
    with pytest.raises(ValueError, match=r"^$"):
        Limits(seconds=float("inf"))
    with pytest.raises(InvalidRequestError):
        MailQuery(start=STAMP.replace(tzinfo=None))


def test_duplicate_candidates_and_naive_dates_are_not_disclosed() -> None:
    fake = Fake(
        {
            ALLOWED: Batch(
                (
                    candidate("duplicated"),
                    candidate("duplicated"),
                    replace(candidate("naive"), received=STAMP.replace(tzinfo=None)),
                    replace(candidate("oversize"), subject="x" * 4097),
                ),
                examined=4,
            )
        }
    )
    outcome = asyncio.run(search(permission(ALLOWED), None, MailQuery(), fake, LIMITS))
    assert outcome.matches == ()
    assert not outcome.complete


def test_stalled_adapter_cannot_finish_after_deadline() -> None:
    class Stalled:
        async def scan(self, _source, _budget, _body) -> Batch[MailCandidate]:
            await asyncio.Event().wait()
            pytest.fail("stalled call completed")

        async def still_in_source(self, _identity: Resolved) -> bool:
            pytest.fail("no identity may be checked after a timeout")

    with pytest.raises(TimeoutError):
        asyncio.run(search(permission(ALLOWED), None, MailQuery(), Stalled(), LIMITS))
