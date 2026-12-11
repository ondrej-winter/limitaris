# Implementation plan: Limitaris v1

## Outcome and basis

Deliver a local, read-only Mail and Calendar MCP server for Codex and an operator
CLI that enforces the same source- and operation-specific grants. The
[accepted v1 specification](../specs/limitaris-v1-spec.md) (`LIM-001`, revision 2,
last changed in `72c1d4d`) governs behavior and release acceptance. References to
`R1`–`R14` and `AC1`–`AC13` below belong to that spec. Plan checkboxes have
their own IDs. The package and verification harness are in place. Native
feasibility and release acceptance remain open.

**Status: T02 and T04 passed in the UTM guest.** The shared
foundation and fixture-only operation checks (`T07-V1`–`T11-V1`) also passed.
The guest Codex CLI reached the Mail account lookup and verified Calendar's
scoped recurrence and zone-boundary replays from Terminal. The actual
VS Code extension read the expected detached occurrence through the
signed helper. macOS withheld the permission prompt for a direct child
of VS Code. Both native integrations remain unregistered.

**Next implementation action:** Complete the
[T09 native listing replay](../evidence/t09-calendar-list.md) in the VS Code
extension. The signed helper, operator CLI, and real Codex CLI have already
verified the expected same-name listing and ungranted control.
[T03](../evidence/t03-mail.md) can proceed independently in the same guest.

## Scope and implementation decisions

- Use Python 3.13, uv, and pytest. Keep typed core ports and policy separate from
  adapters, CLI, and MCP in one Python package. Compose integrations explicitly;
  the fake-backed core suite must run without Apple or MCP dependencies.
- Use the official MCP Python SDK directly over stdio. The operator CLI calls
  the same use cases in-process. No FastAPI, ASGI host or HTTP transport in v1.
  Select and lock the SDK version during bootstrap rather than assuming
  compatibility with the installed clients.
- Deliver each data operation through the shared core, both interfaces, and the
  native adapter before completing its slice. Run native probes and checks in
  a disposable test context with synthetic sources and no real accounts. Do
  not grant a tool access to administer or override the policy.
- Keep the spec's non-goals: no writes, attachments, active Mail content or
  link/resource fetches, content index, private databases, Full Disk Access,
  provider credentials, network listener, or alternate adapter. Limitaris
  cannot regulate Codex's other tools or data already disclosed.
- Calendar writes are a possible future extension, not v1 work. The
  capability set stays Mail search/read and Calendar list/search/read, with
  no dedicated audit or cleanup workflow.
- Target the operator's installed Codex CLI and VS Code Codex extension; test
  actual stdio launch and native permissions separately in each. Initial
  inventory: macOS 27.2.1 (26B131), Codex CLI 0.172.0, VS Code extension
  `openai.chatgpt` 26.1209.21055. These are observed versions, not minimum
  versions or proof of support. No standalone Codex app is a v1 target.
- Apply policy changes through the operator CLI using stop–apply–restart,
  not live reload. Stop both clients' Limitaris servers and all active
  Limitaris CLI data invocations before applying a change. Refuse the change
  if a process under the old policy can still serve requests. A successful
  update takes effect at policy commit; restarted processes use that policy.
- Proposed package layout is `src/limitaris/{core,adapters,interfaces}/` with
  `tests/`; all implementation paths below are proposed unless identified as
  existing. Probe a fixed AppleScript invoked via `osascript` for Mail and a
  small Swift EventKit helper with private subprocess pipes for Calendar.
  These are candidate native mechanisms; identity, packaging and behavior
  must be proven on the target Mac before adoption.

## Decisions and evidence needed

| ID | Decision or open question | Required evidence and blocking point |
| --- | --- | --- |
| Q1 | **Launch verified in the UTM guest.** Both clients passed the stdio check. Calendar reads succeeded under Terminal and from the actual extension through the signed helper. macOS attributed the latter read to the helper's bundle. | `T03` establishes native Mail caller behavior. `T04` verified the Calendar permission states and a bounded launch strategy. Fixture-backed `T06` is complete. |
| Q2 | Can native Mail identify the correct mailbox and constrain both metadata and body reads to it, including moves or replacement, without provoking forbidden side effects? | `T03` documents the scoped-read mechanism, known failure modes and evidence; blocks native `T07`–`T08`. If proof fails, leave the affected behavior blocked and revisit the spec explicitly; no fallback. |
| Q3 | Can the EventKit path safely identify calendars and individual effective occurrences, and preserve date/zone semantics? | `T04` records the source/occurrence strategy and supported permission setup; blocks native `T09`–`T11`. Unverifiable identities fail closed; an identifier lookup returning the first occurrence is not an acceptable substitute. |
| Q4 | **Procedure confirmed:** Stop–apply–restart; no live reload. An update is refused while an old-policy process can still serve requests. | `T05` builds and tests the cross-process update guard and effective-time contract; `T06` tests actual output across shutdown and restart. `CP2` gates feature exposure. |
| Q5 | **Measurement approach confirmed:** Use synthetic cases from the spec, not a bespoke daily workflow or assumed latency target. Exact release limits remain open. | Use conservative finite fixture caps during slicing only. `T13` measures cold/warm searches and selects and verifies release bounds; the operator confirms the demonstrated workload is usable. Blocks release defaults/docs and handoff, not fixture-backed work. |

## Requirements and acceptance coverage

| Spec requirement | Implementation and focused evidence | Spec acceptance and release evidence |
| --- | --- | --- |
| R1 | `T05-AC1`, `T05-AC2`, `T05-V1`, `T06-V1`; operator instructions in `T14` | AC1; `CP-FINAL-2` |
| R2 | `T05-AC1`, `T05-V1`, `T06-V1` | AC1, AC2; `CP-FINAL-2` |
| R3 | `T05-AC3`, `T05-V1`, scoped operations in `T07`–`T11`, `T12-V1` | AC2, AC3; `CP-FINAL-2` |
| R4 | `T06-AC2`, `T06-V1`, `T12-AC2`, `T12-V2` | AC4; `CP-FINAL-2` |
| R5 | `T06-AC1`, `T12-AC3`, `T12-V3` | AC5; `CP-FINAL-2` |
| R6 | `T06-AC2`, `T06-V1`, `T12-V3` | AC6; `CP-FINAL-2` |
| R7 | `T07-AC1`, `T07-AC2`, `T07-V1`, `T07-V2` | AC7; `CP-FINAL-2` |
| R8 | `T07-AC1`, `T08-AC1`, `T08-V1`, `T08-V2` | AC7, AC8; `CP-FINAL-2` |
| R9 | `T09-AC1`, `T09-V1`, `T09-V2` | AC9; `CP-FINAL-2` |
| R10 | `T10-AC1`, `T10-AC2`, `T10-V1`, `T10-V2` | AC10; `CP-FINAL-2` |
| R11 | `T11-AC1`, `T11-V1`, `T11-V2` | AC10; `CP-FINAL-2` |
| R12 | `T07-AC2`, `T08-AC1`, `T10-AC2`, `T12-V2`, `T13-AC1`, `T13-V1`, `T13-V2` | AC4, AC11; `CP-FINAL-2` |
| R13 | `T02-V1`, `T06-AC1`, `T14-V1` | AC12; `CP-FINAL-2` |
| R14 | `T01-AC1`, `T01-V1`, `T06-V2` | AC13; `CP-FINAL-1` |

## Execution summary

- `T01` → `T02`, then `T03` and `T04` → `CP1`.
- `T01` → `T05` → `T06` → `CP2`. This branch uses real stdio with
  synthetic adapters, not either installed Codex client.
- From `CP2`, join the Mail finding from `T03` at `T07` → `T08`; join the
  Calendar finding from `T04` at `T09` → `T10` → `T11`.
- Join both completed operation paths at `T12`; then `T13` → `T14` → final
  handoff. `CP1` is a dual-path review, not a prerequisite for the other,
  viable adapter's slices if one probe remains blocked.
- Default to sequential execution. The dependency branches allow independent
  work without assuming parallel staffing. Serialize changes to the synthetic
  Mac's permissions, fixture source state, and launch configuration.

## Verification convention

The [development checks](../../README.md#development-checks) are run from
the repository root and must exit 0.

- **Focused pytest:** `uv run --locked --no-default-groups --group core-test
  pytest tests/core` (add a file or `-k` for narrower checks); transport uses
  `uv run --locked --extra mcp pytest tests/transport`.
  **Isolated core-only suite:** `make core-test`. **Automated gate:**
  `make quality` (check-only formatting, lint, type, imports, tests with
  coverage, isolated core-only tests, and installed-wheel smoke).
- **Installed Codex stdio launch and native checks:** Unknown — discover in
  `T02` before `T03-V1` or `T04-V1`; document launch/configuration and test
  context for both clients. Use a demonstrated client for focused native
  slice checks; record which client supplied the evidence. Both clients must
  run the permission checks and installed release walkthrough. Never count
  a fake adapter, a probe outside Codex, or mocked transport as native
  release evidence for either client.
- Record every check's environment, fixture revision, pass/fail and redacted
  evidence in its canonical section or a linked evidence record. Pending,
  unavailable, or inconclusive checks stay unchecked.

## Task details

### T01: Establish the Python package and test harness

- [x] `T01` — Establish the project and reproducible verification entry points.

**Basis:** R14 and prerequisite for product code and tests. **Entry:** None.
**Targets:** Proposed `pyproject.toml`, uv lockfile, package/test skeleton and
test instructions in the existing `README.md`. **Size:** S.

- [x] `T01-AC1` — Python 3.13, uv, and pytest are declared and reproducible; separate
  native/transport dependencies so a clean core test install needs neither.
  Declare and lock the SDK separately from the core test environment. Define
  focused, core-only and final automated checks, including packaging, typing
  and import boundaries.
- [x] `T01-V1` — Use the documented commands from the repo root in a clean
  core-only environment; check interpreter and tool versions, package import,
  dependency absence, and passing smoke suite. Confirm the final gate invokes
  the declared checks without silently fixing files.

### T02: Establish the supported launch context

- [x] `T02` — Prove a minimal synthetic stdio launch from each installed Codex client.

**Basis:** R4, R13, AC12; separate probe avoids mistaking future standalone
native success for Codex launch success. **Entry:** `T01` harness, intended Mac,
the Codex CLI and VS Code extension, operator-controlled disposable fixtures,
and ability to observe permission attribution without granting production
access. **Targets:** Proposed local probe and redacted launch runbook. **Size:** M.

- [x] `T02-AC1` — Record the macOS and client versions, installed launch
  command and process chain, stdio configuration, permission attribution
  method, and synthetic-only setup/reset procedure for both clients. Use the
  SDK selected in `T01`; the probe does not depend on product handlers or
  prove a native helper's identity. No HTTP listener or provider credentials.
- [x] `T02-V1` — In a real session in each client, invoke a no-data probe and
  observe its response, process/launch identity, and lack of a Limitaris
  network listener; keep diagnostic output off the protocol stream.

[Probe procedure and evidence](../evidence/t02-launch.md).

**Discovery limit:** Probe the installed clients, not alternate deployments.
If either target cannot launch the server or its identity cannot be verified,
record the failure and block acceptance for that target, not independent work.

### T03: Test native Mail feasibility

- [ ] `T03` — Determine whether the scoped native Mail path is viable.

**Basis:** R3–R5, R7–R8, R12; spec native gate. **Entry:** `T02` launch evidence
for the client being probed and synthetic Mail accounts/mailboxes, including
same-name and denied controls.
**Targets:** Proposed disposable Mail probe and redacted feasibility record.
**Size:** M; identity, remote side effects, and body coverage must be tested
together against the intended access mechanism.

- [ ] `T03-AC1` — Record a source identifier or a fail-closed rejection rule
  across restart and supported sync/replacement, and a way for the operator
  to select that exact mailbox without reading its content. Show how the read
  itself can be source-constrained if a record moves after resolution; a global
  read plus filtering is not a candidate.
- [ ] `T03-AC2` — Demonstrate body-only search and bounded plain-text read in an
  allowed mailbox; capture cold/warm candidate counts, unavailable bodies,
  coverage and elapsed time. Identify where native enumeration, body transfer
  and elapsed work can be bounded, including what happens if a call stalls.
  Determine how to observe read/flag state, attachment retrieval and remote
  fetches with a controlled URL and measured baseline.
- [ ] `T03-V1` — Run bounded seeded probes under `T02` for allowed and control
  mailboxes, movement/replacement, and missing permission. Identify which
  launch or helper identity macOS grants access to, which source is touched,
  the result, side effects and any limits of observation. Proceed with native
  slices only if scoped, bounded, read-only access has affirmative evidence.
  Full shipped-path checks are in `T12`.

[Prepared Mail probe and VM procedure](../evidence/t03-mail.md).

**Discovery limit:** Use the native Mail scripting path and a finite synthetic
corpus; no private data, elevated data access, or substitute adapter. A failed
probe is a finding, not conformance.

### T04: Test native Calendar feasibility

- [x] `T04` — Determine whether the EventKit read and identity path is viable.

**Basis:** R3–R5, R9–R12; spec native gate. **Entry:** `T02` launch evidence for
the client being probed and disposable calendars/events with controllable
native permissions. **Targets:** Proposed Swift/EventKit probe, fixture setup
and redacted feasibility record. **Size:** M; calendar identity, permission
and recurrence semantics share this setup.

- [x] `T04-AC1` — Record the read-capable setup and safe handling of denial,
  revocation and write-only permission. Demonstrate scoped native reads and how
  calendar identity survives restart/sync or fails closed on replacement.
  Record how the operator selects the exact calendar without reading events.
- [x] `T04-AC2` — Identify an occurrence representation that can retrieve a
  later or detached occurrence without substituting the first series event.
  Establish a strategy for all-day dates in another query zone and for detecting
  or preventing native window shortening and bounding native enumeration/time.
- [x] `T04-V1` — Exercise the above under `T02` with same-named calendars,
  absent/denied/write-only/read-capable permissions, timed and all-day events,
  and a moved occurrence. Record source and occurrence assertions, read scope,
  the helper's permission attribution and packaging/setup constraints.
  Proceed only with a demonstrated scoped strategy.

[Prepared EventKit probe and VM procedure](../evidence/t04-calendar.md).

**Discovery limit:** Use EventKit and synthetic fixtures only. If native evidence
is inconclusive, leave the affected design blocked rather than choosing an
identifier or relaxing an accepted boundary.

### CP1: Native feasibility disposition

**Prerequisites:** `T03` and `T04` evidence.

- [ ] `CP1` — Review both findings against the spec: scoped content access,
  identity, permission and side-effect risks have supported strategies and
  replayable fixtures; unresolved findings block the affected native design and
  release. Probe success is not release acceptance.

### T05: Establish the shared policy and disclosure boundary

- [x] `T05` — Build local grant administration and the typed, fake-backed authorization path.

**Basis:** R1–R3, R6, R14. A shared policy and output boundary are prerequisites
for all operations. **Entry:** `T01` core-only harness. **Targets:** Proposed
core policy, source/reference and adapter contracts, CLI policy commands,
filesystem policy adapter and fake contract tests. **Size:** M; keep one
atomic boundary for grant changes and disclosure.

- [x] `T05-AC1` — The local operator can grant/revoke one operation on one
  exact source. Exercise the source-selection contract with typed synthetic
  identities; native source discovery is verified in `T03` and `T04`.
  Missing, empty or invalid policy grants nothing. Invalid or mixed
  allowed/denied explicitly scoped requests perform no content read; omitted
  scope is resolved only to operation-granted sources.
- [x] `T05-AC2` — Serve one validated policy per process until stopped. Use a
  CLI-managed `policy.json` in a private local directory. All entry points
  use the same policy store and a dedicated, stable lock file: shared
  `flock` for serving, nonblocking exclusive `flock` for updates. Never
  unlink or replace the lock file during an update. Take the shared lock
  before loading policy; keep it until no response can still be emitted.
  Cancel pending responses on stop instead of flushing them during shutdown.
  If busy, refuse without changing policy; otherwise replace the policy
  atomically from a temp file in the same directory. Fail closed if a data
  process cannot establish the guard. Direct edits while serving are not a
  supported update path.
- [x] `T05-AC3` — References carry no authority. Resolve without out-of-scope
  reads, make native content reads source-constrained, and recheck provenance
  and effective grants before disclosure. Ambiguity, movement outside the
  grant or unexpected adapter data is not disclosed; missing and out-of-scope
  dereferences are indistinguishable to callers.
- [x] `T05-V1` — Run the focused fake/dispatch and cross-process policy
  tests for AC1–AC2. Use barriers, not sleeps: pause an allowed call before
  output, verify revocation is refused and policy unchanged, stop the old
  process without flushing the paused response, then apply and restart.
  Assert no paused payload is emitted, a retained reference is denied, and
  an unaffected grant still works. Exercise a concurrent startup and multiple
  readers: none can bypass the guard or load a partially published policy.
  Separately simulate a move between resolution and content read; assert zero
  unauthorized reads and no prohibited response bytes.

### T06: Wire both local interfaces to the shared core

- [x] `T06` — Deliver shared interface contracts and explicit composition.

**Basis:** R1–R6, R12–R14. **Entry:** `T05` shared policy and disclosure
contract plus the SDK locked in `T01`. No native adapter or Codex launch
dependency. **Targets:** Proposed CLI/MCP entry points, typed registration,
error/response mapping and shared transport tests. **Size:** M.

- [x] `T06-AC1` — Both data interfaces invoke the same validation, policy and
  operation path. Expose data operations only as their slices land; keep grant
  administration local to the operator CLI. No mutation, policy override,
  remote listener, or provider credential path. Keep registration explicit and
  typed; core imports do not reach MCP or native integrations. Keep fixtures
  and their registration out of production entry points.
- [x] `T06-AC2` — Establish a shared response contract for denied/unavailable
  reads, safe permission errors, incomplete coverage and independently omitted
  matches. Diagnostics from startup through shutdown report operation and
  decision/failure category only, without raw request or native error details.
  Sanitize CLI and MCP validation failures that occur before the shared core,
  and capture native subprocess output rather than inheriting protocol stdout.
- [x] `T06-V1` — Exercise an injected fixture operation through an SDK client
  over subprocess stdio and through a CLI subprocess. Compare allow, deny and
  invalid dispatch; inspect help/tool schemas. Pause CLI and MCP calls before
  output and apply the documented stop–apply–restart procedure. Verify updates
  are refused while either path can still serve, shutdown does not flush
  either paused response, and the restarted paths deny retained references.
  Inject distinct query, identifier, content and native-error markers into
  success, denial and failure cases, including malformed inputs rejected by
  the CLI parser or SDK. Verify errors and logs exclude the markers.
- [x] `T06-V2` — Run the core-only suite and inspect registration/import
  boundaries for AC13; no native or MCP dependencies are needed for core tests.

### CP2: Shared boundary before exposing feature operations

**Prerequisites:** `T05` and `T06`.

- [x] `CP2` — Review actual transport transcripts and fake adapter dispatch
  from AC1, AC2, AC6, AC13: before any product operation is registered, both
  interfaces meet the same deny-before-read and stop–apply–restart revocation
  contract and expose no management or mutation via MCP.

[Redacted transcript and focused checks](../evidence/cp2-shared-boundary.md).

### T07: Search Mail from both interfaces

- [ ] `T07` — Return scoped Mail matches, including body-only matches.

**Basis:** R2–R7, R12. **Entry:** `CP2` shared boundary and `T03` demonstrated
scoped Mail read. **Targets:** Proposed Mail search use case, native Mail
adapter, data command/tool and tests. **Size:** M.

- [ ] `T07-AC1` — Support sender, subject, received range and body filters.
  Search-only access yields the allowed body-only match with exactly sender,
  subject, received timestamp and reference; no text or excerpts. The reference
  conveys no read authority.
- [ ] `T07-AC2` — Apply finite query/work/time and result caps to scoped reads
  and matching. Report incomplete coverage for unavailable searchable bodies,
  timeout or failure as applicable; distinguish omission of observed matches
  due to a result cap. Keep newest observed matches with a deterministic tie rule.
- [x] `T07-V1` — Run focused pytest with spy fixtures for each filter, a
  body-only phrase present in both allowed and denied mailboxes, invalid and
  mixed scopes, before-output movement, and work/result boundaries. Verify
  exact fields, allowed dispatch and response indicators, including zero matches. See
  [fixture evidence](../evidence/offline-operations.md#t07-mail-search).
- [ ] `T07-V2` — Run the same synthetic filter cases through CLI and
  Codex-launched MCP using the native Mail adapter; the control mailbox is not
  read and no message state or remote-resource access changes are attributable
  to the operation. Use the procedure written in `T12-V3` for the relevant
  comparison here; do not wait for the later cross-operation run.

### T08: Read an authorized Mail message

- [ ] `T08` — Dereference a Mail search match to bounded plain text.

**Basis:** R2–R6, R8, R12. **Entry:** `T07` reference and `T03` scope and
identity findings. **Targets:** Proposed Mail read use case and adapter method,
command/tool and tests. **Size:** M.

- [ ] `T08-AC1` — Read exactly the current verified message in a read-granted
  mailbox. Bound returned plain text, indicate truncation, distinguish unavailable
  from empty, and disclose nothing on absent read grant, moved or ambiguous
  identity. No attachment retrieval, active content or remote fetch.
- [x] `T08-V1` — Run focused pytest through both interfaces for AC2, AC7 and
  AC8: verify zero out-of-scope reads on movement (including during resolution),
  indistinguishable denied/missing output and exact truncation/empty/unavailable
  representations with fixture limits. Use separate CLI invocations for an
  allowed search-to-read round trip; a process-local reference cache is not
  sufficient. See [fixture evidence](../evidence/offline-operations.md#t08-mail-read).
- [ ] `T08-V2` — Read long, empty and unavailable synthetic messages via the
  native path, and replay a search-only and moved/stale reference. Verify
  bounded plain text and scope checks; compare before/after flags and resource
  observations as in `T12-V3`.

### T09: List authorized calendars

- [ ] `T09` — List only Calendar sources granted for listing.

**Basis:** R2–R6, R9, R12. **Entry:** `CP2` shared boundary and `T04` verified
native calendar identity. **Targets:** Proposed Calendar list use case, EventKit
adapter, command/tool and fixture tests. **Size:** S.

- [x] `T09-AC1` — Return distinguishable display name/reference pairs for
  granted calendars, even if names match. Omit ungranted calendars; bound the
  response and use the shared permission/incomplete contract on partial access.
- [x] `T09-V1` — Run focused pytest across both interfaces for two allowed
  same-name calendars and a denied control; assert exact identities and no
  denied source name, and verify partial and all-unavailable cases. See
  [fixture evidence](../evidence/offline-operations.md#t09-calendar-listing).
- [ ] `T09-V2` — Repeat the same-name/control case natively with synthetic
  calendars under the selected launch configuration (AC9). See the
  [native replay results](../evidence/t09-calendar-list.md).

### T10: Find effective Calendar occurrences

- [ ] `T10` — Search time windows against authorized calendars.

**Basis:** R2–R6, R10, R11 timing, R12. **Entry:** `T09` source representation
and `T04` occurrence/window findings. **Targets:** Proposed event search use
case, EventKit occurrence mapping, command/tool and tests. **Size:** M.

- [ ] `T10-AC1` — Return the effective occurrences and R10 fields with exact
  inclusive-start/exclusive-end semantics, including zero duration, overlap
  and detached instances. Specify accepted query zones and the omission default;
  preserve timed instants and interpret date-only bounds and all-day boundaries
  at local midnight in the query zone, preserving all-day dates in responses.
- [ ] `T10-AC2` — Bound the query and native work without silent window
  shortening. Keep earliest effective starts among observed matches with a
  deterministic tie rule. Report incomplete coverage independently of matches
  omitted by the result cap.
- [x] `T10-V1` — Run the AC10 boundary matrix in focused pytest, including
  denied calendars, exact endpoints, zero-duration events, effective starts,
  DST and all-day overlap in a non-host query zone. Test coverage/cap
  combinations and a window beyond the accepted limit; no silently shortened
  result may be marked complete. See
  [fixture evidence](../evidence/offline-operations.md#t10-calendar-occurrence-search).
- [ ] `T10-V2` — Repeat the relevant AC10 fixtures under the native launch;
  query both original and new windows of a detached instance and confirm only
  the actual effective occurrence is returned. Verify the supported native
  window handling and chosen query-zone default.

### T11: Read exactly the referenced Calendar occurrence

- [ ] `T11` — Read an event occurrence by its separately authorized reference.

**Basis:** R2–R6, R11. **Entry:** `T10` occurrence contract and `T04` verified
scoped dereference mechanism. **Targets:** Proposed Calendar read use case,
EventKit adapter method, command/tool and tests. **Size:** S.

- [ ] `T11-AC1` — Return only summary and timing for the verified occurrence
  in an event-read-granted calendar; search-only, moved-out-of-scope, stale or
  ambiguous occurrences disclose nothing. Preserve the timed instant/zone
  information and all-day calendar dates.
- [x] `T11-V1` — Run focused pytest with dispatch-sensitive AC2 and AC10
  fixtures. Deny missing/denied identically and confirm the search reference
  retrieves the later occurrence, never the first instance, including through
  a separate CLI invocation. See
  [fixture evidence](../evidence/offline-operations.md#t11-calendar-occurrence-read).
- [ ] `T11-V2` — In the native path round-trip later and detached references,
  timed events across a zone transition, and an all-day event from a non-host
  query zone. Compare the search and read semantics; deny a search-only grant.

### T12: Prove cross-cutting guarantees on shipped native paths

- [ ] `T12` — Exercise identity, permissions, side effects and redaction.

**Basis:** R1–R6, R12, AC3–AC6. **Entry:** `T08` and `T11` complete; synthetic
native fixtures and controlled endpoint available. **Targets:** Proposed
macOS integration fixtures, permission/failure tests, and redacted evidence.
**Size:** M; separate scenarios share the same disposable runtime setup.

- [ ] `T12-AC1` — A grant never follows a same-name replacement in either
  integration; scope changes and unexpected identity are fail-closed. Actual
  output honors the effective policy after revocation.
- [ ] `T12-AC2` — If missing, denied or revoked native permission leaves none
  of the requested authorized sources readable, return a safe error. EventKit
  write-only counts as no read permission. If some authorized sources can
  still be read, search/list returns only their results with explicitly
  incomplete coverage, even when there are no matches. Never fall back.
- [ ] `T12-AC3` — Neither interface exposes mutations. Operations and mutation
  attempts leave Calendar and Mail flags/read state intact, Mail retrieves no
  attachments or active content and triggers no remote loads, and logs/errors
  exclude sensitive markers and raw native exceptions.
- [ ] `T12-V1` — Run AC3 for both native integrations: grant one of two
  same-name sources, restart and perform supported sync or resource replacement.
  Check underlying identities and prove stable selection or denial. Check stale
  references and verify native read scope when an identity moves between
  resolution and read, using controlled fixtures for both adapters.
  Repeat the stop–apply–restart test with a paused native request: no old
  response is emitted and the retained reference is denied after relaunch.
- [ ] `T12-V2` — Run AC4 under each recorded Codex launch identity for both
  integrations: exercise successful reads with native access, then denial
  and revocation. Cover EventKit write-only for list, search and read.
  Separately inject a permission failure at the adapter boundary for one
  authorized source in a multi-source search/list, with and without surviving
  matches. Verify the partial response and absence of fallback dispatch.
  Restore the synthetic setup after the permission scenarios.
- [ ] `T12-V3` — Run AC5 and AC6: inspect both public schemas, compare fixture
  state before/after attempts and all operations, and assess both Mail operations
  for attachment retrieval and link/resource loads. Use a controlled endpoint
  with synthetic marker URLs, record Mail privacy settings and idle baseline,
  separate time-correlated background traffic from call-triggered traffic, and
  use an observation method that could detect retrieval, not merely an empty
  response attachment field. Assert sanitized errors/logs for success, denial
  and failure. Inconclusive observation is not a pass.

### T13: Measure and set the supported workload and limits

- [ ] `T13` — Set finite release limits from measured native capability.

**Basis:** R7, R8, R10, R12 and the spec's supported-envelope gate.
**Entry:** `T12` checked native paths, synthetic workload and an operator able
to confirm usability. **Targets:** Proposed limit configuration/validation,
instrumentation tests and redacted workload report. **Size:** M.

- [ ] `T13-AC1` — Publish finite query/work/time/result/text defaults and
  operator ceilings; callers cannot raise them. Explain which bounds limit
  adapter work versus response size, how timeouts stop or contain native work,
  and how each search indicates incomplete coverage and independently omitted
  observed matches. Specify stable tie rules for Mail and Calendar.
- [ ] `T13-AC2` — Record supported fixture workload, elapsed time, examined
  and unavailable candidate counts, and coverage from representative cold/warm
  runs. Use the spec's synthetic search cases, including a Mail body-only
  match and a bounded Calendar occurrence search; size the corpus to exercise
  the measured bounds. The operator confirms the demonstrated workload is
  usable. No daily workflow, assumed production corpus size or latency promise.
- [ ] `T13-V1` — Run AC11 with final caps: excessive requests, deadlines,
  adapter failure, unavailable searchable text, stable ties, and all four
  coverage/result-omission combinations. Verify newest Mail and earliest
  Calendar ordering and distinguish complete zero matches from incomplete
  zero matches or error. Assert a timed-out native operation cannot continue
  unbounded work or emit a late payload; do not infer native work bounds
  only from a capped response.
- [ ] `T13-V2` — Repeat representative cold/warm measurements under the
  supported Codex configurations and final defaults; record redacted results,
  checking effective coverage along with elapsed time. Obtain the operator's
  workload confirmation before closing the task.

### T14: Document and rehearse local operation

- [ ] `T14` — Make installation, policy application and verification reproducible.

**Basis:** R1, R4, R10, R12–R14; supports AC12. **Entry:** `T13` final limits and
`T02`/`T06` verified launch/entry points. **Targets:** Existing `README.md`,
proposed operator runbook, sanitized config example and evidence template.
**Size:** S.

- [ ] `T14-AC1` — Document install/stdio launch for both Codex clients and CLI
  equivalents for every data operation. Explain how to select exact sources,
  stop both servers (including any automatic restart) and direct CLI
  invocations, apply the policy, handle a busy refusal, and relaunch.
  Document native permission setup/errors and recovery, Calendar zone/date
  semantics, workload, ceilings, tie rules, incomplete/capped semantics, and
  safe diagnostics. Include how to remove the synthetic config or revoke
  native access if setup fails.
- [ ] `T14-V1` — Install from the documented artifacts into a clean synthetic
  setup, then launch from each client outside the source checkout. Confirm
  the installed app can locate its native artifacts and verify the installed
  native caller's identity and permissions. Verify examples,
  help/tool schemas, shutdown and policy-effect timing agree; no undocumented
  credential, access escalation or network listener is needed.

## Final handoff

**Prerequisites:** `T01`–`T14`, `CP1` and `CP2`. Run the following in order.
Native or workload gates cannot be waived by passing automated tests.

- [ ] `CP-FINAL-1` — Run the documented `T01` automated gate and isolated
  core-only suite (AC13). Audit the coverage table against the spec and attach
  evidence for completed tasks and the two prerequisite checkpoints. Those
  checks have no required failures, unverified items or unknown commands.
- [ ] `CP-FINAL-2` — Run the spec's AC12 synthetic walkthrough in real
  sessions in both the Codex CLI and VS Code extension with shipped adapters
  and final limits: Mail body-only find/read, Calendar list/find/read, denied
  scopes, retained references denied after stop–apply–restart, redacted
  diagnostics/errors, source-state comparison and representative operator
  CLI parity. Observe stdio with no HTTP listener or provider credentials.
  Record the Mac and client versions, launch commands or installed identities,
  grants, fixture revision, results and supporting native AC3–AC5, AC7–AC10
  and AC11 evidence. Rerun affected native permission, identity, side-effect
  or bounds checks if the final packaging, launch identity or limits invalidate
  earlier evidence. Do not retain real content. A passing result in one Codex
  client does not substitute for the other.
- [ ] `CP-FINAL-3` — Verify the operator confirmed the measured supported
  workload and summarize any known native limitations without representing
  them as conformance. If an accepted requirement cannot be met, stop release
  and revisit that requirement explicitly; do not ship a silent scope cut or
  fallback. This checkpoint is a readiness assessment, not authorization to
  publish.

## Progress notes

- 2026-12-11: The operator confirmed the installed target clients (`Q1`),
  restart-based revocation (`Q4`), and the synthetic workload approach (`Q5`).
  Calendar writes stay out of v1. The accepted spec is unchanged. Updated
  verification for `T02`, `T05`–`T06`, `T12`–`T14`, and `CP-FINAL-2`.
  The local inventory is not native launch evidence; no implementation or
  product checks have run.
- 2026-12-11: Plan review recorded the direct SDK stdio design and candidate
  native adapters, decoupled fixture-backed interface work from the installed
  client probes, and tightened checks for revocation, redaction, partial
  permissions and the installed release path. Task/check IDs and the accepted
  spec are unchanged.

- 2026-12-11 (`T01`): macOS 27.2.1 (26B131), CPython 3.13.15, uv
  0.13.14, pytest 9.2.0; package bootstrap smoke suite, no data fixtures.
  `make quality` passed (6 tests, 100% branch-enabled coverage, two import
  contracts, isolated core install with 6 passing tests and no MCP/Apple
  bindings, and offline installation of the wheel outside the checkout).
  The official MCP SDK is locked at 2.3.0 in the optional `mcp` extra; installed
  client compatibility is still a `T02` check.

- 2026-12-11 (`T02`, prepared, not complete): the standalone SDK stdio smoke
  passed with synthetic constant output and empty server stderr. No
  operator-controlled disposable Mac context for both installed clients was
  available; `T02-AC1` and `T02-V1` remain unchecked, and `T03`–`T04`
  have no launch evidence. Continue the independent fixture-backed branch.

- 2026-12-11 (`T05`): [policy and disclosure evidence](../evidence/t05-policy.md).
  The isolated core suite and full local gate passed, including pipe-barrier
  subprocess verification. Native identity selection is not registered.

- 2026-12-11 (`T06`): [interface and redaction evidence](../evidence/t06-interfaces.md).
  The fixture-backed CLI and SDK stdio round trips, paused-process revocation,
  and core-only gate passed. No native features are registered.

- 2026-12-11 (`CP2`): [fixture boundary checkpoint](../evidence/cp2-shared-boundary.md)
  passed. `T02` still needs the operator-controlled disposable context and
  real CLI/extension calls. Native feasibility, operation slices, workload
  sizing, and release remain open; the automated gate is not native evidence.

- 2026-12-11 (`T03` preparation): the operator deferred live launch/native
  verification until a UTM VM is ready. Compiled the disposable Mail probe,
  verified safe report parsing, and recorded that the installed Mail
  dictionary exposes no mailbox ID. No live Mail or scope result is claimed.

- 2026-12-11 (`T04` preparation): added a disposable EventKit count probe,
  an explicit write-only/full-access comparison path, and a VM procedure.
  Permission attribution, source identity and occurrence/date mapping
  remain unverified.

- 2026-12-11 (`T07-V1`): Mail search core and both interface factories
  passed dispatch-sensitive fixture tests. No native Mail adapter is
  registered; `T07-AC1`, `T07-AC2`, and `T07-V2` remain open.

- 2026-12-11 (`T08-V1`): bounded plain-text read and distinct empty,
  unavailable, and truncated fixture results passed. The native Mail read
  and `T08-AC1` / `T08-V2` are still open.

- 2026-12-11 (`T09-V1`): same-name Calendar listing and partial
  permission fixture behavior passed across CLI and MCP. Native exact
  calendar identity and `T09-AC1` / `T09-V2` remain open.

- 2026-12-11 (`T10-V1`): Calendar occurrence fixture search passed the
  half-open boundary, non-host time zone, effective-time and work/cap
  matrix. EventKit identity, mapping, and `T10-V2` remain unverified.

- 2026-12-11 (`T11-V1`): exact later-occurrence dereference, search-only
  denial and timing-only disclosure passed with fixture adapters across
  both transports. No native EventKit operation is registered.

- 2026-12-11 (`T12` preparation): added importable synthetic mbox and
  Calendar fixtures, two loopback resource markers, and a VM replay
  checklist. Validated fixture structure and the probe's continued
  attestation over SDK stdio using a stub helper. No T12 native acceptance
  checks are closed.

- 2026-12-11 (`T02`): reconciled the live VS Code descriptor view with
  SDK 2.3.0 behavior and verified separate launch pipes with a no-data marker.
  Both real-client results, socket checks and isolated probe cleanup are
  recorded. No native data or permissions were exercised.

- 2026-12-11 (`T04`, in progress): recovered the
  [guest evidence](../evidence/t04-calendar.md#utm-continuation-evidence-2026-12-11)
  from commits `f9f2dc3` and `9f7599b`. The real CLI returned
  `not-determined` for both status and scan; the IDE evidence is launch-only.
  The probe was removed without requesting permissions or reading events.

- 2026-12-11 (`T03` and `T04`, in progress): The real CLI from Terminal
  returned `scope-unavailable` for a Mail placeholder account and matched
  the expected four Calendar scans. The Calendar diagnostic confirmed a
  scoped reread of the detached occurrence in a fresh store, checked
  date projection into UTC, and refused the stale ID of a same-named
  replacement. A 33-event fixture hit the 32-event scan cap. When the CLI
  ran from VS Code, TCC traced
  both unsuccessful Calendar permission requests to a missing Calendar
  entitlement on Code.

- 2026-12-11 (`T04`, in progress): The saved packaged-helper request
  returned `full-access`. In the sandbox, the new `scan-window` replay
  helper linked and passed synthetic date checks. The SDK stdio call
  returned `not-determined` before reaching EventKit enumeration. The
  native replay and extension permission checks remain open.

- 2026-12-11 (`T04`, in progress): Both
  [zone-boundary windows](../evidence/t04-calendar.md#cli-zone-boundary-replay-and-packaged-scan-2026-12-11)
  matched through the real CLI from Terminal. The signed probe app also
  scanned the detached occurrence under its own existing Calendar grant.
  An exact-window replay reported a cap even with zero matches, and two
  fresh app identities refused the scan before any permission request.
  The repeated local quality gate passed with 111 tests and 81 isolated
  core tests. Extension attribution, permission refusals, and native
  daemon work and cancellation remain open.

- 2026-12-11 (`T02` refresh and `T04`, in progress): The updated VS Code
  extension returned the constant stdio result and `not-determined` from
  `request-read` in 111 ms. TCC identified VS Code as the responsible
  process and withheld the prompt over the missing Calendar entitlement.
  The signed-helper path still needs verification from the extension.

- 2026-12-11 (`T04`, in progress): The extension's MCP call launched the
  signed helper through LaunchServices and read the expected detached
  occurrence in 137 ms. TCC identified the signed bundle as the accessing
  identity. A guest replay transferred discovery metadata and scan counts
  over a private pipe. The standalone helper and real CLI both refused
  the scan under write-only access. The second app acquired full access
  and verified its scan. After staging a copy under the guest's
  `~/Applications`, an app-only Calendar reset succeeded. The standalone
  scan and real CLI then refused the same read. Operator denial remains
  open.

- 2026-12-11 (`T04`, in progress): A no-data lifecycle check stopped
  either of two isolated helper instances by its own application handle.
  The launch deadline before a handle is available and EventKit daemon
  cancellation remain unverified.

- 2026-12-11 (`T04`, in progress): The real VS Code extension also refused
  the two packaged scans under write-only access and after the app-only
  reset. Both results contained only the authorization state and elapsed
  time. Explicit denial remains open.

- 2026-12-11 (`T04-AC1`): With Calendar access turned off in System
  Settings, the staged signed app returned `denied` before scanning the
  fixture. The real CLI repeated the refusal. Source selection from
  metadata, same-name replacement, and the fresh-process exact lookup
  are documented. The extension's explicit denial replay remains open.

- 2026-12-11 (`T04-V1`): The real VS Code extension returned
  `denied` in 366 ms with no scan counters. Both clients have scoped
  Calendar read and permission-refusal evidence. Native enumeration
  deadlines and cancellation remain under `T04-AC2`.

- 2026-12-11 (`T04-AC2` and `T04` passed): The signed EventKit probe
  reproduced the expected detached occurrence and refused to start work
  after a forced launch delay. Stopping a stalled instance by its handle
  produced no scan response. This supports a bounded launcher alongside
  the measured callback cap and expanded predicate. EventKit daemon
  cancellation remains unmeasured. `T09` can proceed independently of
  the Mail feasibility work.

Record later evidence and blockers with the canonical checkbox they affect;
preserve IDs and reopen affected checks when behavior or the environment changes.
