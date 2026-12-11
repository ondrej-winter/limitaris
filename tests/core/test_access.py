from dataclasses import dataclass, field

import pytest

from limitaris.core.access import (
    Access,
    Grant,
    InvalidRequestError,
    Operation,
    Policy,
    Reference,
    Resolved,
    ScopedRecord,
    Source,
    SourceKind,
    UnavailableError,
)

MAIL_READ = Operation.MAIL_READ
MAIL_SEARCH = Operation.MAIL_SEARCH
ALLOWED = Source(SourceKind.MAIL, "account-a.inbox")
DENIED = Source(SourceKind.MAIL, "account-b.inbox")
CALENDAR = Source(SourceKind.CALENDAR, "calendar-a")
RECORD = Reference(SourceKind.MAIL, "fixture-message")
FOUND = Resolved(ALLOWED, RECORD)
PRIVATE = "synthetic-private-content"


@dataclass
class FixtureReader:
    current: Resolved | None = FOUND
    move_during_read: bool = False
    move_after_read: bool = False
    report_wrong_provenance: bool = False
    reads: list[Source] = field(default_factory=list)
    resolutions: list[tuple[Source, ...]] = field(default_factory=list)

    def locate(self, scope: tuple[Source, ...], reference: Reference) -> Resolved | None:
        self.resolutions.append(scope)
        return self.current if self.current and self.current.reference == reference else None

    def read_scoped(self, identity: Resolved) -> ScopedRecord[str] | None:
        if self.move_during_read:
            self.current = Resolved(DENIED, RECORD)
        if self.current != identity:
            return None
        self.reads.append(identity.source)
        if self.move_after_read:
            self.current = Resolved(DENIED, RECORD)
        provenance = Resolved(DENIED, RECORD) if self.report_wrong_provenance else identity
        return ScopedRecord(provenance, PRIVATE)


def test_one_exact_grant_and_omitted_scope() -> None:
    access = Access(Policy(frozenset({Grant(MAIL_READ, ALLOWED)})))
    assert access.scope(MAIL_READ, None) == (ALLOWED,)
    assert access.scope(MAIL_READ, (ALLOWED,)) == (ALLOWED,)
    with pytest.raises(UnavailableError):
        access.scope(MAIL_SEARCH, None)
    with pytest.raises(InvalidRequestError):
        access.scope(MAIL_READ, (CALENDAR,))


@pytest.mark.parametrize("scope", [(ALLOWED, DENIED), (DENIED,), ()])
def test_bad_explicit_scope_has_no_adapter_dispatch(scope: tuple[Source, ...]) -> None:
    reader = FixtureReader()
    access = Access(Policy(frozenset({Grant(MAIL_READ, ALLOWED)})))
    with pytest.raises((UnavailableError, InvalidRequestError)):
        access.read(MAIL_READ, RECORD, scope, reader)
    assert reader.resolutions == reader.reads == []


def test_reference_does_not_confer_read_authority() -> None:
    reader = FixtureReader()
    access = Access(Policy(frozenset({Grant(MAIL_SEARCH, ALLOWED)})))
    with pytest.raises(UnavailableError, match="unavailable"):
        access.read(MAIL_READ, RECORD, None, reader)
    assert reader.resolutions == reader.reads == []


@pytest.mark.parametrize("current", [None, Resolved(DENIED, RECORD)])
def test_missing_or_ungranted_dereference_is_identical(current: Resolved | None) -> None:
    reader = FixtureReader(current)
    access = Access(Policy(frozenset({Grant(MAIL_READ, ALLOWED)})))
    with pytest.raises(UnavailableError, match=r"^unavailable$"):
        access.read(MAIL_READ, RECORD, None, reader)
    assert reader.reads == []


def test_scope_is_verified_again_before_releasing_content() -> None:
    access = Access(Policy(frozenset({Grant(MAIL_READ, ALLOWED)})))
    reader = FixtureReader()
    assert access.read(MAIL_READ, RECORD, None, reader) == PRIVATE
    assert reader.resolutions == [(ALLOWED,), (ALLOWED,)]
    for reader in (
        FixtureReader(move_during_read=True),
        FixtureReader(move_after_read=True),
        FixtureReader(report_wrong_provenance=True),
    ):
        with pytest.raises(UnavailableError, match=r"^unavailable$"):
            access.read(MAIL_READ, RECORD, None, reader)
        assert DENIED not in reader.reads
        if reader.move_during_read:
            assert reader.reads == []


def test_wrong_reference_or_non_read_operation_never_dispatch() -> None:
    access = Access(Policy(frozenset({Grant(MAIL_READ, ALLOWED)})))
    reader = FixtureReader()
    with pytest.raises(InvalidRequestError):
        access.read(MAIL_SEARCH, RECORD, None, reader)
    with pytest.raises(InvalidRequestError):
        access.read(MAIL_READ, Reference(SourceKind.CALENDAR, "event"), None, reader)
    with pytest.raises(InvalidRequestError):
        access.read(MAIL_READ, RECORD, (ALLOWED, ALLOWED), reader)
    assert reader.resolutions == reader.reads == []


@pytest.mark.parametrize("key", ["", "display name", "bad\n", "a" * 257])
def test_identifiers_are_bounded_opaque_tokens(key: str) -> None:
    with pytest.raises(InvalidRequestError):
        Source(SourceKind.MAIL, key)
