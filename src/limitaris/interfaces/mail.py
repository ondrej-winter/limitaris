"""Typed interface registrations for Mail, composed only with an injected port."""

from __future__ import annotations

import re
from datetime import datetime
from typing import TYPE_CHECKING

from limitaris.core.access import InvalidRequestError, Operation
from limitaris.core.mail import MAX_MAIL_FILTER, MailQuery, search
from limitaris.interfaces.contract import Success, endpoint

if TYPE_CHECKING:
    from collections.abc import Mapping

    from limitaris.core.access import Access, Source
    from limitaris.core.mail import MailSearch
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
