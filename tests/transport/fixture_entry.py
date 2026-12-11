"""Compose only the test store and the synthetic test endpoint."""

from __future__ import annotations

import asyncio
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from limitaris.adapters.policy_file import FilePolicyStore
from limitaris.core.access import (
    InvalidRequestError,
    NativePermissionError,
    Operation,
    Reference,
    Resolved,
    ScopedRecord,
    Source,
    SourceKind,
)
from limitaris.interfaces.cli import run_cli
from limitaris.interfaces.contract import Success, endpoint
from limitaris.interfaces.mcp_stdio import run_stdio
from limitaris.interfaces.registration import PRODUCTION_ENDPOINTS

if TYPE_CHECKING:
    from collections.abc import Mapping

    from limitaris.core.access import Access
    from limitaris.interfaces.contract import Endpoint

SOURCE = Source(SourceKind.MAIL, "source-marker")
OTHER = Source(SourceKind.MAIL, "other-source-marker")
REF = Reference(SourceKind.MAIL, "reference-marker")
OTHER_REF = Reference(SourceKind.MAIL, "other-reference-marker")
CONTENT = "content-sensitive-marker"
QUERY = "query-unlogged-marker"
NATIVE_ERROR = "native-failure-marker"
NATIVE_STDERR = "native-stderr-marker"
OPERATION = Operation.MAIL_READ
MAX_QUERY = 80


@dataclass(frozen=True)
class Request:
    reference: Reference
    query: str


@dataclass(frozen=True)
class Reader:
    trace: Path

    def locate(self, scope: tuple[Source, ...], reference: Reference) -> Resolved | None:
        source = {REF: SOURCE, OTHER_REF: OTHER}.get(reference)
        return Resolved(source, reference) if source is not None and source in scope else None

    def read_scoped(self, identity: Resolved) -> ScopedRecord[str] | None:
        if self.locate((identity.source,), identity.reference) != identity:
            return None
        with self.trace.open("a", encoding="utf-8") as file:
            file.write("read\n")
        return ScopedRecord(identity, CONTENT)


def _decode(fields: Mapping[str, object]) -> Request:
    query = fields.get("query", "")
    reference = fields["reference"]
    if not isinstance(query, str) or len(query) > MAX_QUERY or not isinstance(reference, str):
        raise InvalidRequestError
    return Request(Reference(SourceKind.MAIL, reference), query)


async def _failed_helper() -> None:
    script = f"import sys; sys.stdout.write({NATIVE_ERROR!r}); sys.stderr.write({NATIVE_STDERR!r})"
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-I",
        "-c",
        script,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    out, err = await process.communicate()
    # Deliberately pass captured markers in an exception to verify safe mapping.
    message = f"{out.decode()} {err.decode()}"
    raise RuntimeError(message)


def _entry(root: Path) -> Endpoint:
    async def handle(access: Access, scope: tuple[Source, ...], request: Request) -> Success:
        if request.query == "fail":
            await _failed_helper()
        if request.query == "permission":
            raise NativePermissionError
        text = access.read(OPERATION, request.reference, scope, Reader(root / "dispatch"))
        if request.query == "pause":
            sys.stderr.write("fixture-before-output\n")
            sys.stderr.flush()
            await asyncio.Event().wait()
        return Success(
            {"text": text},
            complete=request.query not in ("incomplete", "both"),
            omitted_matches=request.query in ("omitted", "both"),
        )

    return endpoint(
        OPERATION,
        "Read one synthetic fixture only.",
        {
            "reference": {"type": "string", "maxLength": 256},
            "query": {"type": "string", "maxLength": MAX_QUERY},
        },
        required=("reference",),
        decode=_decode,
        handle=handle,
    )


def main() -> int:
    """Run the injected transport in a test child process."""
    directory = Path(sys.argv[1])
    store = FilePolicyStore(directory / "policy")
    if sys.argv[2] == "empty":
        return run_stdio(store, PRODUCTION_ENDPOINTS)
    endpoints = (_entry(directory),)
    if sys.argv[2] == "cli":
        return run_cli(sys.argv[3:], store=store, endpoints=endpoints)
    return run_stdio(store, endpoints)


if __name__ == "__main__":
    raise SystemExit(main())
