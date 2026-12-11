# T09: Native Calendar listing

The CLI and MCP server share the production `calendar_list` endpoint. The
core applies operation-specific grants before invoking the adapter. The
signed helper looks up each authorized ID directly in EventKit and returns
the current title and the ID it used. It checks read permission before
opening the store and again before responding. The Python adapter rejects
a mismatched response and reports only the established error categories.

The checked-in helper build creates an ad hoc signed macOS app with a
Calendar-specific bundle identity. A LaunchServices worker receives one
exact lookup through a private pipe after its launcher obtains and
verifies an application handle. The launcher stops the worker on expiry
or caller shutdown. The operator can inspect calendar metadata locally for
grant selection. Listing itself reads no events and uses only exact IDs.

## Synthetic guest replay (2026-12-11)

The source build and signed helper ran on macOS 27.2.1 (26B131), with
Python 3.13.18, uv 0.13.14, and Codex CLI 0.177.1. The same two local
`Limitaris-Probe` calendars from T04 were granted for listing. A separate
disposable fixture app added a third calendar, `Limitaris-Listing-Control`,
which received no grant. No content was added to the control calendar.
The installed helper used its own full Calendar access. Terminal's
separate Calendar permission was left in its existing denied state.

| Path | Observed |
| --- | --- |
| Signed helper metadata lookup | The operator's metadata discovery returned both expected IDs. Exact lookups matched each fixture. |
| Operator CLI | Omitted scope returned two identical names and distinct exact references, complete coverage, and no omissions in 249 ms. The control was absent. An explicit mixed scope returned `unavailable`. Attempting to grant the stale T04 replacement ID was refused. |
| Production stdio entry through the MCP SDK | Registered only `calendar_list`. Matched the CLI listing and explicit mixed-scope refusal. |
| Real Codex CLI | A fresh MCP session returned the same complete listing. The structured response contained only the two granted calendars. |
| VS Code extension | Production stdio configuration is staged in the disposable workspace. The actual extension call remains to be verified. |

In additional live checks, an isolated policy containing a current source
and the stale T04 ID returned only the current source with incomplete
coverage. A fresh signed copy with no Calendar permission returned
`permission_unavailable` without prompting or returning metadata. The
fixture setup app's grant was then cleared. The test calendars and
production helper's grant remain available for the extension replay.

`make quality` passed with 118 tests, 96.74% coverage, 88 isolated core
tests, and the installed-wheel smoke check. The signed helper also built
and verified separately.
