from __future__ import annotations

from dataclasses import dataclass

import pytest

from limitaris.core.access import (
    Access,
    Grant,
    Operation,
    Policy,
    Reference,
    Resolved,
    ScopedRecord,
    Source,
    SourceKind,
    UnavailableError,
)
from limitaris.core.mail import MailBody, read

SOURCE = Source(SourceKind.MAIL, "source")
OUTSIDE = Source(SourceKind.MAIL, "outside")
REF = Reference(SourceKind.MAIL, "stable-reference")
GRANTED = Access(Policy(frozenset({Grant(Operation.MAIL_READ, SOURCE)})))


@dataclass
class MailReader:
    body: MailBody
    source: Source = SOURCE
    move_on_read: bool = False
    reads: int = 0

    def locate(self, scope: tuple[Source, ...], reference: Reference) -> Resolved | None:
        return Resolved(self.source, REF) if self.source in scope and reference == REF else None

    def read_scoped(self, identity: Resolved) -> ScopedRecord[MailBody] | None:
        if self.move_on_read:
            self.source = OUTSIDE
        if self.locate((identity.source,), identity.reference) != identity:
            return None
        self.reads += 1
        return ScopedRecord(identity, self.body)


@pytest.mark.parametrize(
    ("adapter_body", "result"),
    [
        (MailBody("Åβ🙂abcdefgh"), MailBody("Åβ🙂ab", truncated=True)),
        (MailBody("short", truncated=True), MailBody("short", truncated=True)),
        (MailBody(""), MailBody("")),
        (MailBody(None), MailBody(None)),
    ],
)
def test_mail_read_distinguishes_truncated_empty_and_unavailable(
    adapter_body: MailBody,
    result: MailBody,
) -> None:
    fake = MailReader(adapter_body)
    assert read(GRANTED, None, REF, fake, 5) == result
    assert fake.reads == 1


def test_search_grant_and_move_between_lookup_and_read_do_not_authorize_output() -> None:
    search_only = Access(Policy(frozenset({Grant(Operation.MAIL_SEARCH, SOURCE)})))
    fake = MailReader(MailBody("marker"), move_on_read=True)
    for access, reference in (
        (search_only, REF),
        (GRANTED, REF),
        (GRANTED, Reference(SourceKind.MAIL, "missing")),
    ):
        with pytest.raises(UnavailableError, match=r"^unavailable$"):
            read(access, None, reference, fake, 5)
    assert fake.reads == 0
