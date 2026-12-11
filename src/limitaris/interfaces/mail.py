"""Typed interface registrations for Mail, composed only with an injected port."""

from __future__ import annotations

import re
from datetime import datetime
from typing import TYPE_CHECKING

from limitaris.core.access import InvalidRequestError, Operation, Reference, SourceKind
from limitaris.core.mail import MAX_MAIL_FILTER, MailQuery, read, search
from limitaris.interfaces.contract import Success, endpoint

if TYPE_CHECKING:
    from collections.abc import Mapping

    from limitaris.core.access import Access, ScopedReader, Source
    from limitaris.core.mail import MailBody, MailSearch
    from limitaris.core.scan import Limits
    from limitaris.interfaces.contract import Endpoint, JsonObject, JsonValue

_TIMESTAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})"
)


def _text(request: Mapping[str, object], key: str) -> str | None:
    if key not in request:
        return None
    value = request[key]
    if not isinstance(value, str):
        raise InvalidRequestError
    return value


def _instant(value: str | None) -> datetime | None:
    if value is None:
        return None
    if not _TIMESTAMP.fullmatch(value):
        raise InvalidRequestError
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        raise InvalidRequestError from None


def _decode(request: Mapping[str, object]) -> MailQuery:
    return MailQuery(
        sender=_text(request, "sender"),
        subject=_text(request, "subject"),
        body=_text(request, "body"),
        start=_instant(_text(request, "received_from")),
        end=_instant(_text(request, "received_before")),
    )


def search_endpoint(reader: MailSearch, limits: Limits) -> Endpoint:
    """Create the same Mail search route for CLI and MCP without activating it."""

    async def call(access: Access, sources: tuple[Source, ...], query: MailQuery) -> Success:
        result = await search(access, sources, query, reader, limits)
        matches: list[JsonValue] = [
            {
                "sender": row.sender,
                "subject": row.subject,
                "received": row.received.isoformat(),
                "reference": row.reference.key,
            }
            for row in result.matches
        ]
        return Success({"matches": matches}, result.complete, result.omitted_matches)

    fields: JsonObject = {
        name: {"type": "string", "maxLength": MAX_MAIL_FILTER}
        for name in ("sender", "subject", "body")
    }
    return endpoint(
        Operation.MAIL_SEARCH,
        "Search granted mailboxes without returning body text.",
        {
            **fields,
            "received_from": {"type": "string", "format": "date-time"},
            "received_before": {"type": "string", "format": "date-time"},
        },
        required=(),
        decode=_decode,
        handle=call,
    )


def _read_reference(fields: Mapping[str, object]) -> Reference:
    value = _text(fields, "reference")
    if value is None:
        raise InvalidRequestError
    return Reference(SourceKind.MAIL, value)


def read_endpoint(reader: ScopedReader[MailBody], max_chars: int) -> Endpoint:
    """Create the shared Mail read route; the limit is not a request option."""

    async def call(access: Access, sources: tuple[Source, ...], reference: Reference) -> Success:
        body = read(access, sources, reference, reader, max_chars)
        return Success(
            {
                "text": body.text,
                "truncated": body.truncated,
                "body_available": body.text is not None,
            }
        )

    return endpoint(
        Operation.MAIL_READ,
        "Read bounded plain text from one independently granted message.",
        {"reference": {"type": "string", "maxLength": 256}},
        required=("reference",),
        decode=_read_reference,
        handle=call,
    )
