# Limitaris v1: read-only Mail and Calendar

## Status

- **Spec ID:** `LIM-001`
- **Revision:** 1
- **State:** Accepted
- **Acceptance basis:** On 2026-12-11, the project owner confirmed the v1
  interview restatement: search and read Mail (including body-only matches),
  read Calendar, enforce explicit grants, and verify the native path before
  release without a fallback in v1.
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
  access. MCP callers cannot change grants. Document how to apply a policy
  change, including a restart if needed, and when revocation takes effect.
- **R2 — Shared authorization.** MCP and CLI data calls use the same policy.
  Reject invalid inputs and deny operations or explicitly requested scopes
  that are not granted, before dispatching a content read. A search or list
  without an explicit source covers only the sources granted for that action.
  Do not scan ungranted content and filter it out afterward.
- **R3 — Resource identity.** Before returning data, recheck both the effective
  grant and the record's actual source. A reference does not carry authority:
  if a record moved out of scope, a grant was revoked, or a source or record
  cannot be resolved unambiguously, do not disclose the record. A grant must
  not migrate to a different source with the same display name after restart
  or sync. Denied lookups must not confirm whether an out-of-scope record exists.
- **R4 — Native permission.** A Limitaris grant does not replace macOS
  permission. If the required native permission is missing, denied, or revoked,
  return a safe unavailable or permission error for that source, not a successful
  empty result. Never use broader access or another adapter as a fallback.
- **R5 — Read-only operation.** Neither interface exposes Mail or Calendar
  mutations, and read operations do not change source data or read/unread
  status. Limitaris returns message text as data, without opening links,
  rendering active content, fetching remote message resources, or retrieving
  attachments.
- **R6 — Safe diagnostics.** Record the operation and decision or failure
  category without storing raw queries, credentials, source or record names,
  sender addresses, subjects, bodies, or event details. Errors returned to
  callers likewise exclude sensitive native error text and ungranted data.

### Mail

- **R7 — Search.** Search authorized mailboxes by sender, subject, received date
  range, and message body text. An in-scope, searchable message can match a
  phrase that appears only in its body. Return minimal metadata, such as sender,
  subject and received time, plus a reference usable for a separately
  authorized read. Search results do not return message bodies.
- **R8 — Read.** Given a reference returned by search, return bounded plain text
  for that message only when a read grant covers its current mailbox. Signal
  when the returned text is truncated or the body is unavailable; do not
  represent an unavailable body as empty.

### Calendar

- **R9 — List.** List only the calendars granted for listing. Provide display
  names and references that distinguish permitted calendars with the same name.
- **R10 — Find events.** List events that overlap a bounded requested time
  interval in calendars granted for event search. Return the summary, calendar
  and event references, and the timing needed to distinguish individual
  occurrences. A recurring series is represented by its effective occurrences
  in the window, not by an undated series record.
- **R11 — Read an event.** Given an event reference from a search, return the
  summary and timing for that occurrence only when the current source permits
  event reads. Timed events preserve their actual instants and enough time-zone
  information to interpret them. All-day events preserve their calendar dates
  rather than being shifted by a time-zone conversion.

### Limits and local operation

- **R12 — Bounded work and disclosure.** Document and enforce finite query,
  work/time, result and returned-text limits. A caller cannot raise a limit
  beyond what the operator permits. A search that cannot examine its whole
  requested, authorized window because of a limit, unavailable content, or an
  adapter failure must say that it is incomplete or fail explicitly. In
  particular, an incomplete zero-match search is not proof of no matches.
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
| AC1 | R1, R2 | With empty, missing and malformed policies, invoke reads; there is no content read. Grant one operation on one source and remove it through the documented procedure. The allowed call succeeds while granted; other operations, other sources and retained references after effective revocation fail. MCP cannot change grants. | Policy and interface contract tests |
| AC2 | R2, R3 | Run equivalent MCP and CLI calls with the same policy. Compare allowed and denied outcomes and inspect adapter calls. Ungranted partitions are never searched; ambiguous or moved records and a fixture injected from a denied source are not returned. A denied reference does not reveal whether the record exists. | Fake-adapter tests with dispatch and output assertions |
| AC3 | R3 | Grant one of two same-named sources in each integration. Restart and exercise a supported sync or resource replacement. The grant still selects the same source if its identity is verifiable; otherwise it is denied, never reassigned by name. | Native source-identity check |
| AC4 | R4, R12 | In the target launch context, exercise native permission grant, denial and revocation for Mail and Calendar. The permitted source reads succeed; an unavailable source produces a safe error, or explicitly incomplete results if another permitted source is still available. No permission failure is reported as a complete no-match result. | macOS integration check |
| AC5 | R5 | Compare seeded unread/read and flag state and calendar fixtures before and after searches, reads, and attempted writes. Nothing changes, including unread state before and after both Mail operations. Inspect the tool and CLI surfaces for mutations and verify that synthetic attachment and remote URL controls are neither fetched nor returned as attachments. | Native state comparison and interface checks |
| AC6 | R6 | Send successful, denied and failing requests with distinct markers in query text, content, identifiers and adapter errors. The diagnostics show operation and outcome, but no raw markers or raw adapter errors appear in logs or exposed error details. | Captured log and response assertions |
| AC7 | R7 | Seed authorized messages matching each metadata filter and a message with a phrase absent from its subject and sender. Seed an identical phrase in an ungranted mailbox. Metadata searches match the intended messages; body search finds the authorized message, returns only metadata and a reference, and neither searches the ungranted mailbox nor returns its message. | Fake-adapter dispatch checks and native search fixture |
| AC8 | R8 | Read an authorized reference for a long synthetic message; the tool returns the expected plain text up to the declared limit and signals truncation. Repeat without a read grant and with a body unavailable; the former discloses nothing and the latter is distinct from an empty body. | Interface and native message-read checks |
| AC9 | R9 | With two permitted same-named calendars and an ungranted calendar, list calendars. The permitted calendars are distinguishable; neither the denied calendar nor its name appears. | Interface and native listing checks |
| AC10 | R10, R11 | Query a window with overlapping and nonoverlapping events, a recurring event with an exception, and a matching event in a denied calendar. Read the returned occurrence references. Only the expected permitted occurrences are returned; each read retrieves the same occurrence. Compare timed instants around a time-zone transition and all-day dates against fixture expectations. | Native EventKit fixture and contract tests |
| AC11 | R12 | Exceed declared bounds and simulate a timeout, missing body and backend failure during search. Work and output stay bounded; a complete zero-match search is distinguishable from partial or failed work. An excessive caller limit does not increase server limits. | Boundary and failure-injection tests |
| AC12 | R2–R13 | Launch the configured local server from a real Codex session. Find a body-only Mail match and read it, list a calendar and find and read an event, then attempt denied scopes and stale references after revocation. Check actual tool responses, source state and redacted diagnostics; repeat representative allowed and denied data calls through the CLI. Inspect local launch for stdio without an HTTP listener or provider credentials. | Recorded synthetic walkthrough on the supported Mac |
| AC13 | R14 | Run core authorization and operation tests with typed fakes and without Apple or MCP integrations available; core imports and tests succeed without those integrations. Verify the declared Python version and test tooling. | Dependency check and pytest run |

## Native release gate

Validate both adapters under the actual Codex-launched identity before a v1
release. Standalone adapter success is useful evidence but does not satisfy
`LIM-001 AC12`.

- **Mail:** The installed Mail scripting dictionary on macOS 27.2.1
  (build 26B131) declares message `content` readable. The open-source
  [email-cli implementation][mail-example] demonstrates a native approach:
  fetch candidate bodies via AppleScript and match in Python. This supports
  feasibility, not Limitaris coverage, performance, or lack of side effects.
  With the intended authorization and no private database or Full Disk Access,
  verify a body-only match, excluded control mailbox, bounded read, and
  preserved unread state. Record examined and unavailable candidate counts,
  match coverage and elapsed time for representative cold and warm searches.
- **Calendar:** Use EventKit. [Apple documents that reading events needs full
  EventKit access][eventkit-access]; this is an OS permission, not a Limitaris
  write grant. Verify permission changes, stable or safely unresolved source
  selection, and event/date correctness on disposable calendars.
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
`LIM-001` revision 1. No adapter execution, access to real Mail or Calendar data,
changes to platform permissions, or release work was part of this spec task.

[mail-example]: https://github.com/joshuaswanson/email-cli#how-it-works
[eventkit-access]: https://developer.apple.com/documentation/eventkit/accessing-the-event-store
[codex-stdio]: https://learn.chatgpt.com/docs/extend/mcp?surface=cli#stdio-servers
