"""Shared Calendar route factories, activated only by explicit composition."""

from __future__ import annotations

from typing import TYPE_CHECKING

from limitaris.core.access import Operation
from limitaris.core.calendar import list_sources
from limitaris.interfaces.contract import Success, endpoint

if TYPE_CHECKING:
    from collections.abc import Mapping

    from limitaris.core.access import Access, Source
    from limitaris.core.calendar import CalendarListing
    from limitaris.core.scan import Limits
    from limitaris.interfaces.contract import Endpoint, JsonValue


def _list_request(_fields: Mapping[str, object]) -> None:
    return


def list_endpoint(adapter: CalendarListing, limits: Limits) -> Endpoint:
    """Build the same granted Calendar listing on both data interfaces."""

    async def call(access: Access, sources: tuple[Source, ...], _request: None) -> Success:
        result = await list_sources(access, sources, adapter, limits)
        calendars: list[JsonValue] = [
            {"name": row.name, "reference": row.source.key} for row in result.matches
        ]
        return Success({"calendars": calendars}, result.complete, result.omitted_matches)

    return endpoint(
        Operation.CALENDAR_LIST,
        "List exact calendars granted for listing.",
        {},
        required=(),
        decode=_list_request,
        handle=call,
    )
