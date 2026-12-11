"""A stand-alone process with deterministic ports for operation contract tests."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from limitaris.adapters.policy_file import FilePolicyStore
from limitaris.core.access import Reference, Resolved, ScopedRecord, Source, SourceKind
from limitaris.core.mail import MailBody, MailCandidate
from limitaris.core.scan import Batch, Limits
from limitaris.interfaces.cli import run_cli
from limitaris.interfaces.mail import read_endpoint, search_endpoint
from limitaris.interfaces.mcp_stdio import run_stdio

ALLOWED_MAIL = Source(SourceKind.MAIL, "fixture-alpha")
DENIED_MAIL = Source(SourceKind.MAIL, "fixture-beta")
MESSAGE = Reference(SourceKind.MAIL, "fixture-mail-1")
BODY = "body-only fixture marker"
READ_LIMIT = 12
EMPTY_MAIL = Reference(SourceKind.MAIL, "empty-message")
MISSING_BODY_MAIL = Reference(SourceKind.MAIL, "missing-body-message")
STAMP = datetime(2026, 12, 11, 12, tzinfo=UTC)


@dataclass(frozen=True)
class Mail:
    trace: Path

    async def scan(self, source: Source, budget: int, body: str | None) -> Batch[MailCandidate]:
        with self.trace.open("a", encoding="utf-8") as file:
            file.write(f"{source.key}\n")
        if source not in {ALLOWED_MAIL, DENIED_MAIL} or not budget:
            return Batch((), examined=0)
        ref = MESSAGE if source == ALLOWED_MAIL else Reference(SourceKind.MAIL, "denied-record")
        hit = None if body is None else body.casefold() in BODY.casefold()
        row = MailCandidate(Resolved(source, ref), "Fixture sender", "Fixture subject", STAMP, hit)
        return Batch((row,), examined=1)

    async def still_in_source(self, identity: Resolved) -> bool:
        return identity == Resolved(ALLOWED_MAIL, MESSAGE)

    def locate(self, scope: tuple[Source, ...], reference: Reference) -> Resolved | None:
        if ALLOWED_MAIL in scope and reference in {MESSAGE, EMPTY_MAIL, MISSING_BODY_MAIL}:
            return Resolved(ALLOWED_MAIL, reference)
        return None

    def read_scoped(self, identity: Resolved) -> ScopedRecord[MailBody] | None:
        if self.locate((identity.source,), identity.reference) != identity:
            return None
        return ScopedRecord(
            identity,
            MailBody({MESSAGE: BODY, EMPTY_MAIL: "", MISSING_BODY_MAIL: None}[identity.reference]),
        )


def main() -> int:
    """Compose the operation contracts with fixture-only ports."""
    root = Path(sys.argv[1])
    store = FilePolicyStore(root / "policy")
    mail = Mail(root / "scans")
    endpoints = (search_endpoint(mail, Limits()), read_endpoint(mail, READ_LIMIT))
    if sys.argv[2] == "cli":
        return run_cli(sys.argv[3:], store=store, endpoints=endpoints)
    return run_stdio(store, endpoints)


if __name__ == "__main__":
    raise SystemExit(main())
