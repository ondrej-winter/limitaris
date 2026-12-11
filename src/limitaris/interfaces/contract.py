"""Shared request validation, typed endpoint registration, and wire results."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from limitaris.core.access import (
    InvalidRequestError,
    NativePermissionError,
    Source,
    UnavailableError,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping
    from typing import Literal

    from limitaris.core.access import Access, Operation

type JsonValue = str | int | float | bool | list[JsonValue] | dict[str, JsonValue] | None
type JsonObject = dict[str, JsonValue]
type Entry = Callable[[Access, object], Awaitable[Success]]
type DiagnosticOperation = Operation | Literal["cli", "policy", "stdio", "protocol"]

MAX_SCOPE = 64
MAX_REQUEST_BYTES = 64 * 1024


class Category(StrEnum):
    """Fixed diagnostic and error labels; never derived from raw input."""

    ALLOWED = "allowed"
    INVALID = "invalid_request"
    UNAVAILABLE = "unavailable"
    PERMISSION = "permission_unavailable"
    FAILED = "operation_failed"
    POLICY_BUSY = "policy_busy"
    POLICY_UNAVAILABLE = "policy_unavailable"
    STARTED = "started"
    STOPPED = "stopped"


@dataclass(frozen=True, slots=True)
class Success:
    """A payload with coverage and result omissions tracked independently."""

    data: JsonObject
    complete: bool = True
    omitted_matches: bool = False

    def wire(self) -> JsonObject:
        """Serialize only the public response fields."""
        return {
            "data": self.data,
            "coverage": "complete" if self.complete else "incomplete",
            "omitted_matches": self.omitted_matches,
        }


@dataclass(frozen=True, slots=True)
class Failure:
    """A redacted, comparable failure on either data interface."""

    category: Category

    def wire(self) -> JsonObject:
        """Serialize the category without raw exception or input details."""
        return {"error": self.category.value}


@dataclass(frozen=True, slots=True)
class Endpoint:
    """One explicitly wired, typed v1 operation at both interfaces."""

    operation: Operation
    description: str
    input_schema: JsonObject
    invoke: Entry


def endpoint[RequestT](  # noqa: PLR0913 - explicit tool registration
    operation: Operation,
    description: str,
    properties: JsonObject,
    *,
    required: tuple[str, ...],
    decode: Callable[[Mapping[str, object]], RequestT],
    handle: Callable[[Access, tuple[Source, ...], RequestT], Awaitable[Success]],
) -> Endpoint:
    """Bind an operation's decoder and handler through a shared authorization step."""
    if "sources" in properties or not set(required) <= properties.keys():
        raise ValueError  # An invalid registration is a programming error.
    input_schema: JsonObject = {
        "type": "object",
        "properties": {
            **properties,
            "sources": {
                "type": "array",
                "items": {"type": "string", "pattern": r"^[A-Za-z0-9._~:-]{1,256}$"},
                "minItems": 1,
                "maxItems": MAX_SCOPE,
                "uniqueItems": True,
            },
        },
        "required": list(required),
        "additionalProperties": False,
    }
    accepted = properties.keys() | {"sources"}

    async def invoke(access: Access, arguments: object) -> Success:
        if (
            not isinstance(arguments, dict)
            or not arguments.keys() <= accepted
            or not set(required) <= arguments.keys()
        ):
            raise InvalidRequestError
        requested = _decode_sources(operation, arguments)
        request = decode({key: value for key, value in arguments.items() if key != "sources"})
        return await handle(access, access.scope(operation, requested), request)

    return Endpoint(operation, description, input_schema, invoke)


def _decode_sources(
    operation: Operation, arguments: Mapping[str, object]
) -> tuple[Source, ...] | None:
    if "sources" not in arguments:
        return None
    raw = arguments["sources"]
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_SCOPE:
        raise InvalidRequestError
    return tuple(Source(operation.kind, key) for key in raw)


async def dispatch(entry: Endpoint, access: Access, arguments: object) -> Success | Failure:
    """Execute shared validation and disclosure, and disclose static failures only."""
    try:
        result = await entry.invoke(access, arguments)
        # Reject malformed adapter output before either transport sends it.
        encode(result.wire())
    except InvalidRequestError:
        result = Failure(Category.INVALID)
    except UnavailableError:
        result = Failure(Category.UNAVAILABLE)
    except NativePermissionError:
        result = Failure(Category.PERMISSION)
    except Exception:  # noqa: BLE001 - never emit internal or adapter error details.
        result = Failure(Category.FAILED)
    diagnostic(
        entry.operation, result.category if isinstance(result, Failure) else Category.ALLOWED
    )
    return result


def diagnostic(operation: DiagnosticOperation, category: Category) -> None:
    """Write a category only; do not emit tracebacks or untrusted strings."""
    sys.stderr.write(f"limitaris: {operation} {category}\n")
    sys.stderr.flush()


def encode(result: JsonObject) -> str:
    """Produce strict JSON for the CLI and the MCP text compatibility field."""
    return json.dumps(result, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def decode_cli(raw: str) -> object:
    """Reject malformed or oversized command arguments without echoing them."""
    if len(raw.encode("utf-8", "surrogatepass")) > MAX_REQUEST_BYTES:
        raise InvalidRequestError
    try:
        return json.loads(raw, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        raise InvalidRequestError from None


def _unique(items: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(items)
    if len(result) != len(items):
        raise InvalidRequestError
    return result
