"""Mail search policy and projection without any native identity assumptions."""

from __future__ import annotations

import asyncio
from collections import Counter
from dataclasses import dataclass
from datetime import UTC
from typing import TYPE_CHECKING, Protocol

from limitaris.core.access import InvalidRequestError, Operation, SourceKind
from limitaris.core.scan import Matches, collect

if TYPE_CHECKING:
    from datetime import datetime

    from limitaris.core.access import Access, Reference, Resolved, ScopedReader, Source
    from limitaris.core.scan import Batch, Limits

MAX_MAIL_FILTER = 256
_MAX_METADATA_LENGTH = 4096


@dataclass(frozen=True, slots=True)
class MailQuery:
    """Bounded literal filters and a half-open range of received instants."""

    sender: str | None = None
    subject: str | None = None
    body: str | None = None
    start: datetime | None = None
    end: datetime | None = None

    def __post_init__(self) -> None:
        for text in (self.sender, self.subject, self.body):
            if text is not None and (not text.strip() or len(text) > MAX_MAIL_FILTER):
                raise InvalidRequestError
        for stamp in (self.start, self.end):
            if stamp is not None and stamp.utcoffset() is None:
                raise InvalidRequestError
        if (
            self.start is not None
            and self.end is not None
            and self.start.astimezone(UTC) >= self.end.astimezone(UTC)
        ):
            raise InvalidRequestError


@dataclass(frozen=True, slots=True)
class MailCandidate:
    """Scoped metadata and an optional body-match outcome, never body text."""

    identity: Resolved
    sender: str
    subject: str
    received: datetime
    body_match: bool | None


@dataclass(frozen=True, slots=True)
class MailMatch:
    """Exactly the four fields a search grant can disclose."""

    sender: str
    subject: str
    received: datetime
    reference: Reference


class MailSearch(Protocol):
    """Adapter must enforce source, work and cancellation before returning candidates."""

    async def scan(self, source: Source, budget: int, body: str | None, /) -> Batch[MailCandidate]:
        """Scan one exact source, consulting bodies only for a body query."""
        ...

    async def still_in_source(self, identity: Resolved, /) -> bool:
        """Confirm exact current provenance, without reading message content."""
        ...


def _metadata_matches(query: MailQuery, row: MailCandidate) -> bool:
    received = row.received.astimezone(UTC)
    return (
        (query.sender is None or query.sender.casefold() in row.sender.casefold())
        and (query.subject is None or query.subject.casefold() in row.subject.casefold())
        and (query.start is None or query.start.astimezone(UTC) <= received)
        and (query.end is None or received < query.end.astimezone(UTC))
    )


async def search(
    access: Access,
    requested: tuple[Source, ...] | None,
    query: MailQuery,
    adapter: MailSearch,
    limits: Limits,
) -> Matches[MailMatch]:
    """Find newest verified matches, keeping observed omissions separate from gaps."""
    sources = access.scope(Operation.MAIL_SEARCH, requested)

    async def scan(source: Source, budget: int) -> Batch[MailCandidate]:
        return await adapter.scan(source, budget, query.body)

    async with asyncio.timeout(limits.seconds):
        rows, complete = await collect(sources, limits.candidates, scan)
        refs = Counter(row.identity.reference for _, row in rows)
        matches: list[MailMatch] = []
        for source, row in rows:
            identity = row.identity
            if (
                identity.source != source
                or identity.reference.kind is not SourceKind.MAIL
                or refs[identity.reference] != 1
                or row.received.utcoffset() is None
                or max(len(row.sender), len(row.subject)) > _MAX_METADATA_LENGTH
            ):
                complete = False
                continue
            if not _metadata_matches(query, row):
                continue
            if query.body is not None:
                if row.body_match is None:
                    complete = False
                if row.body_match is not True:
                    continue
            if not await adapter.still_in_source(identity):
                complete = False
                continue
            matches.append(MailMatch(row.sender, row.subject, row.received, identity.reference))
    matches.sort(key=lambda row: row.reference.key)
    matches.sort(key=lambda row: row.received.astimezone(UTC), reverse=True)
    return Matches(tuple(matches[: limits.results]), complete, len(matches) > limits.results)


@dataclass(frozen=True, slots=True)
class MailBody:
    """Plain text from a scoped adapter; missing text differs from an empty body."""

    text: str | None
    truncated: bool = False


def read(
    access: Access,
    requested: tuple[Source, ...] | None,
    reference: Reference,
    adapter: ScopedReader[MailBody],
    max_chars: int,
) -> MailBody:
    """Verify the exact message and bound its plain-text disclosure."""
    if max_chars <= 0:
        raise ValueError
    body = access.read(Operation.MAIL_READ, reference, requested, adapter)
    if body.text is None:
        return MailBody(None)
    return MailBody(body.text[:max_chars], body.truncated or len(body.text) > max_chars)
