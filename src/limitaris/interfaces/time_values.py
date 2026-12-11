"""Shared ISO date/time wire parsing, with explicit offsets for instants."""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import overload

from limitaris.core.access import InvalidRequestError

_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_TIMESTAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


@overload
def instant(value: str) -> datetime: ...


@overload
def instant(value: None) -> None: ...


def instant(value: str | None) -> datetime | None:
    """Parse an optional instant with an explicit UTC offset."""
    if value is None:
        return None
    if not _TIMESTAMP.fullmatch(value):
        raise InvalidRequestError
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        raise InvalidRequestError from None


def calendar_bound(value: object) -> date | datetime:
    """Accept an exact ISO civil date or an offset-bearing instant."""
    if not isinstance(value, str):
        raise InvalidRequestError
    if _DATE.fullmatch(value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            raise InvalidRequestError from None
    return instant(value)
