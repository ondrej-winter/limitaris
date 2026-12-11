"""Shared Calendar route factories, activated only by explicit composition."""

from __future__ import annotations

from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from limitaris.core.access import InvalidRequestError, Operation, Reference, SourceKind
from limitaris.core.calendar import AllDay, CalendarWindow, list_sources, read_event, search_events
from limitaris.interfaces.contract import Success, endpoint
from limitaris.interfaces.time_values import calendar_bound

if TYPE_CHECKING:
    from collections.abc import Mapping

    from limitaris.core.access import Access, ScopedReader, Source
    from limitaris.core.calendar import CalendarListing, CalendarSearch, EventDetail, Timing
    from limitaris.core.scan import Limits
    from limitaris.interfaces.contract import Endpoint, JsonObject, JsonValue


_MAX_ZONE_LABEL = 128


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


def _search_window(fields: Mapping[str, object]) -> CalendarWindow:
    zone_name = fields.get("time_zone", "UTC")
    if not isinstance(zone_name, str) or not 1 <= len(zone_name) <= _MAX_ZONE_LABEL:
        raise InvalidRequestError
    try:
        zone = ZoneInfo(zone_name)
    except (ZoneInfoNotFoundError, ValueError):
        raise InvalidRequestError from None
    return CalendarWindow(calendar_bound(fields["start"]), calendar_bound(fields["end"]), zone)


def _wire_timing(timing: Timing) -> JsonObject:
    if isinstance(timing, AllDay):
        return {
            "kind": "all_day",
            "start_date": timing.start.isoformat(),
            "end_date": timing.end.isoformat(),
        }
    output: JsonObject = {
        "kind": "timed",
        "start": timing.start.isoformat(),
        "end": timing.end.isoformat(),
    }
    if timing.time_zone is not None:
        output["time_zone"] = timing.time_zone
    return output


def search_endpoint(reader: CalendarSearch, limits: Limits) -> Endpoint:
    """Create the same effective occurrence search on both interfaces."""

    async def call(access: Access, sources: tuple[Source, ...], window: CalendarWindow) -> Success:
        result = await search_events(access, sources, window, reader, limits)
        events: list[JsonValue] = [
            {
                "summary": row.summary,
                "calendar_reference": row.identity.source.key,
                "reference": row.identity.reference.key,
                "timing": _wire_timing(row.timing),
            }
            for row in result.matches
        ]
        return Success({"events": events}, result.complete, result.omitted_matches)

    return endpoint(
        Operation.CALENDAR_SEARCH,
        "Search granted calendars for effective occurrences in a half-open window.",
        {
            "start": {"type": "string"},
            "end": {"type": "string"},
            "time_zone": {"type": "string", "default": "UTC", "maxLength": _MAX_ZONE_LABEL},
        },
        required=("start", "end"),
        decode=_search_window,
        handle=call,
    )


def _read_reference(fields: Mapping[str, object]) -> Reference:
    value = fields["reference"]
    if not isinstance(value, str):
        raise InvalidRequestError
    return Reference(SourceKind.CALENDAR, value)


def read_endpoint(reader: ScopedReader[EventDetail]) -> Endpoint:
    """Create the shared read route for an independently granted occurrence."""

    async def call(access: Access, sources: tuple[Source, ...], reference: Reference) -> Success:
        event = read_event(access, sources, reference, reader)
        return Success({"summary": event.summary, "timing": _wire_timing(event.timing)})

    return endpoint(
        Operation.CALENDAR_READ,
        "Read one exact occurrence from an independently granted calendar.",
        {"reference": {"type": "string", "maxLength": 256}},
        required=("reference",),
        decode=_read_reference,
        handle=call,
    )
