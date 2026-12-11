"""Exact grants, typed source identity, and scoped disclosure."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from contextlib import AbstractContextManager

_KEY = re.compile(r"[A-Za-z0-9._~:-]{1,256}", re.ASCII)


class InvalidRequestError(ValueError):
    """Reject an invalid request without echoing any part of it."""

    def __init__(self) -> None:
        super().__init__("invalid request")


class UnavailableError(Exception):
    """Do not distinguish missing, stale, and ungranted records to callers."""

    def __init__(self) -> None:
        super().__init__("unavailable")


class NativePermissionError(Exception):
    """The adapter established that no requested authorized source is readable."""

    def __init__(self) -> None:
        super().__init__("permission unavailable")


class PolicyUnavailableError(Exception):
    """The local policy could not be safely accessed or changed."""

    def __init__(self) -> None:
        super().__init__("policy unavailable")


class PolicyBusyError(Exception):
    """A competing process still holds a policy lease."""

    def __init__(self) -> None:
        super().__init__("policy busy")


class SourceKind(StrEnum):
    """Native system that owns the source."""

    MAIL = "mail"
    CALENDAR = "calendar"


class Operation(StrEnum):
    """The closed set of separately grantable v1 operations."""

    MAIL_SEARCH = "mail_search"
    MAIL_READ = "mail_read"
    CALENDAR_LIST = "calendar_list"
    CALENDAR_SEARCH = "calendar_search"
    CALENDAR_READ = "calendar_read"

    @property
    def kind(self) -> SourceKind:
        """Return the only kind this operation can touch."""
        if self in (self.MAIL_SEARCH, self.MAIL_READ):
            return SourceKind.MAIL
        return SourceKind.CALENDAR


@dataclass(frozen=True, slots=True, order=True)
class Source:
    """An opaque, exact source identity, never a display name."""

    kind: SourceKind
    key: str

    def __post_init__(self) -> None:
        _validate_identity(self.kind, self.key)


@dataclass(frozen=True, slots=True)
class Reference:
    """An opaque record identity with no authority."""

    kind: SourceKind
    key: str

    def __post_init__(self) -> None:
        _validate_identity(self.kind, self.key)


def _validate_identity(kind: SourceKind, key: str) -> None:
    if not isinstance(kind, SourceKind) or not isinstance(key, str) or not _KEY.fullmatch(key):
        raise InvalidRequestError


@dataclass(frozen=True, slots=True)
class Grant:
    """One operation on one exact source."""

    operation: Operation
    source: Source

    def __post_init__(self) -> None:
        if not isinstance(self.operation, Operation) or self.operation.kind != self.source.kind:
            raise InvalidRequestError


@dataclass(frozen=True, slots=True)
class Policy:
    """Immutable grants for the duration of a serving process."""

    grants: frozenset[Grant] = frozenset()


class PolicyStore(Protocol):
    """Hold a policy stable through disclosure, or change it exclusively."""

    def serve(self) -> AbstractContextManager[Policy]:
        """Lease a snapshot; don't exit until the process cannot emit more responses."""
        ...

    def change(self, grant: Grant, *, enabled: bool) -> None:
        """Set a grant atomically, or refuse while a reader can still disclose."""
        ...


class SourceSelector(Protocol):
    """Operator-only identity selection; content and display names confer no authority."""

    def __call__(self, selection: Source, /) -> Source | None:
        """Verify and return this exact source, never a same-name substitute."""
        ...


@dataclass(frozen=True, slots=True)
class Resolved:
    """An exact source/reference binding reported by metadata-only resolution."""

    source: Source
    reference: Reference


@dataclass(frozen=True, slots=True)
class ScopedRecord[T]:
    """The adapter's content and the binding actually used to read it."""

    identity: Resolved
    content: T


class ScopedReader[T](Protocol):
    """A reader that must enforce a native source predicate, not filter after reading."""

    def locate(self, scope: tuple[Source, ...], reference: Reference) -> Resolved | None:
        """Resolve uniquely within scope without reading protected content."""
        ...

    def read_scoped(self, identity: Resolved) -> ScopedRecord[T] | None:
        """Read only if the exact binding still holds at the content read itself."""
        ...


@dataclass(frozen=True, slots=True)
class Access:
    """The shared deny-before-read and verify-before-disclosure boundary."""

    policy: Policy

    def scope(
        self, operation: Operation, requested: tuple[Source, ...] | None
    ) -> tuple[Source, ...]:
        """Resolve omitted scope to grants; reject an invalid or partially denied scope."""
        if requested is not None and (
            not requested
            or any(source.kind != operation.kind for source in requested)
            or len(set(requested)) != len(requested)
        ):
            raise InvalidRequestError
        allowed = {grant.source for grant in self.policy.grants if grant.operation == operation}
        if not allowed or (requested is not None and not allowed.issuperset(requested)):
            raise UnavailableError
        return tuple(sorted(allowed)) if requested is None else requested

    def read[T](
        self,
        operation: Operation,
        reference: Reference,
        requested: tuple[Source, ...] | None,
        reader: ScopedReader[T],
    ) -> T:
        """Read an exactly resolved record, rechecking provenance and grant before disclosure."""
        if operation not in (Operation.MAIL_READ, Operation.CALENDAR_READ):
            raise InvalidRequestError
        if reference.kind != operation.kind:
            raise InvalidRequestError
        allowed = self.scope(operation, requested)
        identity = reader.locate(allowed, reference)
        if identity is None or identity.source not in allowed or identity.reference != reference:
            raise UnavailableError
        record = reader.read_scoped(identity)
        if (
            record is None
            or record.identity != identity
            or reader.locate(allowed, reference) != identity
        ):
            raise UnavailableError
        # The lease prevents this immutable policy from being replaced while output is possible.
        if Grant(operation, identity.source) not in self.policy.grants:
            raise UnavailableError
        return record.content
