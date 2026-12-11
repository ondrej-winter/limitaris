# Limitaris

The [Limitaris v1 specification](../specs/limitaris-v1-spec.md) governs the
first release. The Calendar write tiers below belong to the original idea,
not the accepted read-only v1 scope.

## Problem Statement

How might we let a Mac user find emails and manage selected calendars in Codex without relying on prompts to enforce what the agent may read or change?

## Recommended Direction

Start with native macOS adapters and a [local MCP server over stdio](https://learn.chatgpt.com/docs/extend/mcp?surface=cli) that Codex launches. Test Mail’s scripting interface first and use EventKit for Calendar. Native access uses the data already available on the Mac; a curated export loses live search, and a provider adapter or remote bridge adds credentials or another trust boundary.

Keep the open-source Python core independent of Apple and MCP. MCP and a small operator CLI share one deny-by-default authorization path. macOS grants permissions to the native caller; Limitaris restricts individual operations and resources. For example, [EventKit requires full OS access to read existing events](https://developer.apple.com/documentation/technotes/tn3152-migrating-to-the-latest-calendar-access-levels?changes=l_8), even when Limitaris grants Codex read-only access to one calendar.

## Key Assumptions to Validate

- [ ] **Native Mail search is usable and read-only.** Test first from the actual Codex-launched process: find seeded messages in an allowed mailbox, exclude a control mailbox, measure coverage and latency, and verify that unread state does not change.
- [ ] **EventKit can address the right calendar reliably.** On disposable calendars, verify grant, denial, and revocation; check target identity across restart or sync and test all-day dates, time zones, and recurring occurrences.
- [ ] **One policy path enforces the same boundary in both interfaces.** Use fake adapters to test allowlists, denied dispatch, and log redaction; repeat representative allowed and denied calls in a real Codex session with synthetic data.

## MVP Scope

- **Mail:** Search explicitly allowed accounts and mailboxes with bounded queries; return minimal metadata and bounded message text when granted. Never change mailbox or message state.
- **Calendar:** List, search, and retrieve events in allowed calendars. Configure **read-only**, **read and create new**, or **full write** per calendar. Each tier maps to explicit operation grants; the spec defines the exact writes and side effects.
- **Core and interfaces:** Register typed adapters explicitly. Validate and authorize before dispatch, recheck scope before disclosure or mutation, and log decisions without recording sensitive content. Use Python 3.13, uv, and pytest; keep the core, adapters, and interfaces separate within one package.

## Not Doing and Why

- Mail mutations, attachments, and automatic link fetching — unnecessary for search and introduce side effects or disclosure risks.
- Private app databases, Full Disk Access, or a persistent index by default — increase privileges, fragility, or sensitive copies before the need is proven.
- Docker, VPS, and remote HTTP for the MVP — native access still needs a Mac; remote deployment adds another boundary to secure.
- Sandboxing Codex or preventing onward disclosure — Limitaris controls only requests that pass through it, not Codex’s other tools or data already returned.

## Open Questions

- Which Mail filters and body-search coverage are viable under the real launch identity? If native search falls short, is narrower search, a scoped index, or a provider adapter the right fallback?
- What exact operations, recurrence changes, and notification or invitation side effects belong to each Calendar tier? Resolve in the spec before enabling those writes.
