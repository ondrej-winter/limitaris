# Limitaris v1: read-only Mail and Calendar

## Status

- **Spec ID:** `LIM-001`
- **Revision:** 2
- **State:** Accepted
- **Acceptance basis:** On 2026-12-11, the project owner confirmed the v1
  interview restatement: search and read Mail (including body-only matches),
  read Calendar, enforce explicit grants, and verify the native path before
  release without a fallback in v1.
- **Revision 2:** The requested audit follow-up clarifies authorization,
  search responses, and Calendar boundaries and strengthens acceptance checks.
  It does not expand the accepted v1 scope.
- **Source:** [Limitaris idea](../ideas/limitaris.md). This spec governs v1;
  the idea's Calendar write tiers are not part of this release.
- **Implementation evidence:** None yet. Requirements acceptance is not
  evidence that the adapters work under Codex.

## Objective and scope

A Mac user can ask Codex to find and read email and look up calendar events
without relying on prompts to enforce what Codex may access. The operator
selects the allowed sources and operations; a broad macOS permission does not
give the agent broad access through Limitaris.

V1 comprises a local MCP server launched by Codex over stdio, a small local
operator CLI, and native macOS Mail and Calendar adapters. Calendar creation,
editing, deletion, invitations and responses are excluded, as are all Mail
mutations, attachments, automatic fetching of links or remote message content,
persistent content indexes, private app databases, Full Disk Access, direct
provider integrations and remote serving. Limitaris governs calls through its
own interfaces. It does not sandbox Codex or control what Codex does with data
after a permitted response.

## Requirements

### Authorization and interface boundary

- **R1 — Operator grants.** An operator can grant and revoke individual read
  operations for explicitly selected Mail account/mailbox pairs and calendars.
  An empty or missing policy grants nothing; an invalid policy cannot grant
  access. MCP tools neither expose grant administration nor accept a policy
  override. Document how to apply a policy change, including a restart if
  needed, and when it takes effect. Once a revocation takes effect, a call
  already in progress cannot disclose data under the revoked grant.
- **R2 — Shared authorization.** MCP and CLI data calls use the same policy.
  Reject invalid inputs and deny the request if its operation or any explicitly
  requested source is not granted, before dispatching a content read. A search
  or list without explicit sources covers only the sources granted for that
  operation. Do not scan ungranted content and filter it out afterward.
- **R3 — Resource identity.** A reference does not carry authority. Resolve it
  within sources granted for the requested operation or verify the record's
  current source without reading protected content. Constrain the content read
  itself to verified, granted sources. Before returning data, recheck the
  record's source and the effective grant. If the record moved out of scope,
  the grant was revoked, or identity is ambiguous, do not disclose the record.
  A grant must not move to a different source with the same display name after
  restart or sync. Denied lookups must not confirm whether an out-of-scope
  record exists.
- **R4 — Native permission.** A Limitaris grant does not replace macOS
  permission. If required native read permission is missing, denied, or
  revoked, return a safe permission or unavailable error when no requested
  source can be read. For a multi-source search or list that successfully
  reads other authorized sources, return only their data and explicitly mark
  the response incomplete. EventKit write-only access is not read permission.
  Never report a native permission failure as a complete empty result or use
  broader access or another adapter as a fallback.
- **R5 — Read-only operation.** Neither interface exposes Mail or Calendar
  mutations, and read operations do not change source data or read/unread
  status. Mail search and read do not open links, render active content,
  trigger fetches of remote message resources, or retrieve attachments.
  A message read returns plain text, not attachment data or active content.
- **R6 — Safe diagnostics.** Record the operation and decision or failure
  category without storing raw queries, credentials, source or record names,
  sender addresses, subjects, bodies, or event details. Errors returned to
  callers likewise exclude sensitive native error text and ungranted data.

### Mail

- **R7 — Search.** Search authorized mailboxes by sender, subject, a range of
  received timestamps, and body text. A search grant permits reporting a match
  for a phrase that appears only in the body, even without a read grant. Each
  match contains only the sender, subject, received timestamp, and a reference
  usable for a separately authorized read. Do not return body text or excerpts.
- **R8 — Read.** Given a reference returned by search, return bounded plain text
  for that message only when a read grant covers its current mailbox. Signal
  when the returned text is truncated or the body is unavailable; do not
  represent an unavailable body as empty.

### Calendar

- **R9 — List.** List only the calendars granted for listing. Provide display
  names and references that distinguish permitted calendars with the same name.
- **R10 — Find events.** Search calendars granted for event search within a
  bounded time window with an inclusive start and an exclusive end. An event
  with duration matches if it starts before the window ends and ends after the
  window starts. A zero-duration event matches if its start is in the window.
  Interpret date-only query bounds and all-day event date boundaries at local
  midnight in the query time zone. Document how callers specify that zone and
  which zone applies when omitted. Return the event summary, a calendar
  reference, an occurrence reference, and timing as defined in R11. Return
  effective occurrences, including detached instances at their actual times,
  not undated series records.
- **R11 — Read an event.** Given an occurrence reference from a search, return
  its summary and timing only when the current source permits event reads.
  Timed events preserve their actual instants and enough time-zone information
  to interpret them. All-day events preserve their calendar dates rather than
  being shifted by a time-zone conversion.

### Limits and local operation

- **R12 — Bounded work and disclosure.** Document and enforce finite query,
  work, time, result, and returned-text limits. A caller cannot raise a limit
  beyond what the operator permits. A search that cannot examine its full
  authorized window because of a limit, unavailable content, or an adapter
  failure must report incomplete coverage or fail explicitly, subject to R4
  for native permission failures. Independently indicate whether the result
  limit omitted any matches found. When capped, keep the newest received
  messages or the earliest effective event starts among matches found, with
  a documented stable rule for ties. An empty response with incomplete
  coverage does not establish that there were no matches.
- **R13 — Local interfaces.** Document how to start Limitaris in a local
  Codex session over stdio and how to exercise the same data operations with the
  operator CLI. Do not start a network listener or require separate provider
  credentials.
- **R14 — Core independence.** Use Python 3.13, uv and pytest for the Python
  project. Keep the core, interfaces and explicitly registered typed adapters
  separate within one package. The core policy and operations can run against
  fake adapters without importing Apple or MCP integrations.

## Acceptance checks

Use synthetic accounts, mailboxes, messages, calendars and events for these
checks. A fake adapter can establish a policy invariant, not a native behavior.

| ID | Requirements | Exercise and pass condition | Evidence |
| --- | --- | --- | --- |
| AC1 | R1, R2 | With empty, missing, and malformed policies, invoke reads and verify that no content is read. Grant one operation on one source. Only that operation and source succeed. Pause an allowed call before response and apply revocation using the documented procedure. Once revocation takes effect, the paused call cannot disclose the data and any retained reference is denied. Verify that MCP exposes no grant administration or policy override. | Policy and interface contract tests |
| AC2 | R2, R3 | Run equivalent MCP and CLI calls with the same policy. A query without explicit sources searches only granted sources. Invalid requests and requests naming both a granted and an ungranted source dispatch no content read. Move a referenced record to an ungranted source, including between source resolution and content read; dereferencing it performs no out-of-scope content read. Deny ambiguous references and do not disclose unexpected out-of-scope adapter results. Denied lookups reveal no difference between a missing and an out-of-scope record. | Fake-adapter tests with dispatch and output assertions |
| AC3 | R3 | Grant one of two same-named sources in each integration. Restart and exercise a supported sync or resource replacement. The grant still selects the same source if its identity is verifiable; otherwise it is denied, never reassigned by name. | Native source-identity check |
| AC4 | R4, R12 | In the target launch context, exercise native permission grant, denial, and revocation for Mail and Calendar, plus EventKit write-only access for Calendar listing, search, and read. Authorized reads succeed with native read permission. When no source can be read, the call returns a safe error. Inject permission loss for one source in an authorized multi-source query: only results from available sources are returned and coverage is marked incomplete, even with zero matches. Verify that neither case invokes a fallback. | macOS integration and failure-injection checks |
| AC5 | R5 | Compare seeded message read/unread and flag state and Calendar fixtures before and after searches, reads, and attempted mutations. State is unchanged and neither interface exposes mutation commands or tools. For both Mail operations, verify that no attachment is retrieved or returned and no embedded remote-resource URL or link is fetched. Use a controlled endpoint, record Mail's privacy settings, and distinguish call-triggered requests from baseline Mail traffic. | Native state and resource-access checks; interface inspection |
| AC6 | R6 | Send successful, denied and failing requests with distinct markers in query text, content, identifiers and adapter errors. The diagnostics show operation and outcome, but no raw markers or raw adapter errors appear in logs or exposed error details. | Captured log and response assertions |
| AC7 | R7, R8 | Seed messages for each metadata filter and two with the same body-only phrase: one in a mailbox granted for search but not read, the other in an ungranted mailbox. Metadata filters match the intended messages. Body search examines only search-granted mailboxes, returns the allowed match with exactly the R7 fields, and omits body text and excerpts. Reading the returned reference is denied. | Fake-adapter dispatch checks and native search fixture |
| AC8 | R8 | Read an authorized reference for a long synthetic message; the tool returns the expected plain text up to the declared limit and signals truncation. Repeat without a read grant and with a body unavailable; the former discloses nothing and the latter is distinct from an empty body. | Interface and native message-read checks |
| AC9 | R9 | With two permitted same-named calendars and an ungranted calendar, list calendars. The permitted calendars are distinguishable; neither the denied calendar nor its name appears. | Interface and native listing checks |
| AC10 | R10, R11 | Query fixtures with overlapping and nonoverlapping events, events ending at the window start or starting at its end, zero-duration events at both endpoints, and a matching event in a denied calendar. Verify exact membership. Query both the original and new windows of a detached occurrence; it appears only at its effective time. Read references for later occurrences and verify each retrieves the same occurrence, not the series' first event. A search-only grant cannot read a returned occurrence. Check timed instants across a time-zone transition and all-day date overlap and output in a query zone different from the host zone. | Native EventKit fixtures and contract tests |
| AC11 | R12 | Exceed declared bounds and simulate a timeout, unavailable searchable body, and adapter failure. Work and output stay bounded and a complete zero-match search differs from incomplete coverage or failure. With more matches than the result limit, verify which matches are kept, including ties. Distinguish complete coverage with omitted matches from incomplete coverage, including when both limits are hit. An excessive caller limit cannot increase server limits. | Boundary and failure-injection tests |
| AC12 | R2–R13 | Launch the configured local server from a real Codex session. Find a body-only Mail match and read it, list a calendar and find and read an event, then attempt denied scopes and stale references after revocation. Check actual tool responses, source state and redacted diagnostics; repeat representative allowed and denied data calls through the CLI. Inspect local launch for stdio without an HTTP listener or provider credentials. | Recorded synthetic walkthrough on the supported Mac |
| AC13 | R14 | With typed fakes and no Apple or MCP integrations installed, verify that the core imports and authorization and operation tests pass. Verify that core, interfaces, and adapters are separate within one package and that the composition entry points explicitly register typed adapters. Verify the declared Python version and test tooling. | Package and registration checks; pytest run |

## Native release gate

Validate both adapters under the actual Codex-launched identity before a v1
release. Standalone adapter success is useful evidence but does not satisfy
`LIM-001 AC12`.

- **Mail:** The installed Mail scripting dictionary on macOS 27.2.1
  (build 26B131) declares message `content` readable. The
  [email-cli README][mail-example] describes fetching candidate bodies via
  AppleScript and matching them in Python. This supports
  feasibility, not Limitaris coverage, performance, or lack of side effects.
  With the intended authorization and no private database or Full Disk Access,
  verify a body-only match, excluded control mailbox, bounded read, and
  preserved read/unread state. Run the AC5 resource-access check and account
  for [Mail's background remote-content downloads][mail-privacy]. Record
  examined and unavailable candidate counts, match coverage, and elapsed time
  for representative cold and warm searches.
- **Calendar:** Use EventKit. [Apple documents that reading events needs full
  EventKit access][eventkit-access]; this is an OS permission, not a Limitaris
  write grant. Verify permission changes, stable or safely unresolved source
  selection, and occurrence/date correctness on disposable calendars.
  [An identifier-only lookup can return the first occurrence][eventkit-lookup],
  and [the date predicate shortens windows over four years][eventkit-window].
  Verify that the adapter preserves occurrence identity and does not report a
  shortened search as complete.
- **Codex:** Use [Codex's local stdio server configuration][codex-stdio].
  Record the macOS and Codex versions, launch command or installed identity,
  grants used, synthetic corpus and results. Do not record real content.

### Unresolved verification and planning dependencies

| Item | Impact and what it blocks | Evidence needed / when |
| --- | --- | --- |
| Actual native launch and read behavior | Blocks release verification of both adapters, not acceptance of these requirements. | Pass the native checks above under the supported launch configuration before release. If a native path fails, do not silently reduce coverage, claim conformance or add a fallback; revisit the affected requirement explicitly. |
| Supported search envelope and exact limits | Blocks final sizing and release verification for R7, R8, R10 and R12. No unmeasured latency target or corpus size is assumed. | Use measured cold/warm duration and coverage to document a supported workload and concrete scan, time, result and text limits. The operator must confirm the demonstrated workload is usable before release. |
| Native reference representation and setup details | Blocks final adapter/setup design, not the authorization contract. | Verify resource identity and permission behavior on the intended Mac before selecting native identifier and launch details. Preserve the fail-closed behavior if identity cannot be verified. |

## Handoff

This specification is the requested deliverable. A later plan can derive the
native feasibility checks, interface contracts and implementation from
`LIM-001` revision 2. No adapter execution, access to real Mail or Calendar data,
changes to platform permissions, or release work was part of this spec task.

[mail-example]: https://github.com/joshuaswanson/email-cli#how-it-works
[mail-privacy]: https://support.apple.com/en-mide/guide/mail/mlhlp1205/mac
[eventkit-access]: https://developer.apple.com/documentation/eventkit/accessing-the-event-store
[eventkit-lookup]: https://developer.apple.com/documentation/eventkit/retrieving-events-and-reminders
[eventkit-window]: https://developer.apple.com/documentation/eventkit/ekeventstore/predicateforevents%28withstart%3Aend%3Acalendars%3A%29
[codex-stdio]: https://learn.chatgpt.com/docs/extend/mcp?surface=cli#stdio-servers
