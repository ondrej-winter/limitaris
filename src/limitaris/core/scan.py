"""Shared bounded scan accounting, independent of adapters and interfaces."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

from limitaris.core.access import NativePermissionError, UnavailableError

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from limitaris.core.access import Source


@dataclass(frozen=True, slots=True)
class Limits:
    """Operator-owned scan bounds; callers cannot override these."""

    candidates: int = 128
    results: int = 32
    seconds: float = 2.0

    def __post_init__(self) -> None:
        if min(self.candidates, self.results, self.seconds) <= 0 or not math.isfinite(self.seconds):
            raise ValueError


@dataclass(frozen=True, slots=True)
class Batch[T]:
    """What one source examined and returned within its allocated work."""

    records: tuple[T, ...]
    examined: int
    complete: bool = True


@dataclass(frozen=True, slots=True)
class Matches[T]:
    """Reported results and the two independent completeness flags."""

    matches: tuple[T, ...]
    complete: bool
    omitted_matches: bool


async def collect[T](
    sources: tuple[Source, ...],
    budget: int,
    read: Callable[[Source, int], Awaitable[Batch[T]]],
) -> tuple[list[tuple[Source, T]], bool]:
    """Scan only the authorized sources and preserve partial coverage."""
    output: list[tuple[Source, T]] = []
    readable = False
    permission_missing = False
    complete = True
    for source in sources:
        if budget == 0:
            complete = False
            break
        try:
            batch = await read(source, budget)
        except NativePermissionError:
            permission_missing = True
            complete = False
            continue
        except (UnavailableError, OSError):
            complete = False
            continue
        if not len(batch.records) <= batch.examined <= budget:
            raise ValueError  # An adapter violation is an explicit failure, not complete coverage.
        readable = True
        budget -= batch.examined
        complete = complete and batch.complete
        output.extend((source, row) for row in batch.records)
    if not readable:
        if permission_missing:
            raise NativePermissionError
        raise UnavailableError
    return output, complete
