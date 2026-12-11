# Limitaris

Limitaris is being built as a local, read-only Mail and Calendar MCP server for
Codex with an operator CLI. Calendar listing uses the signed macOS EventKit
helper. The shared policy, transport, and the other operation contracts also
have fixture coverage.
See the [accepted specification](docs/specs/limitaris-v1-spec.md) and
[implementation plan](docs/plans/limitaris-v1-plan.md).

## Development checks

Use Python 3.13 and uv 0.13.14. Run these commands from the repository root:

| Purpose | Command |
| --- | --- |
| Focused core checks | `uv run --locked --no-default-groups --group core-test pytest tests/core` (add a file or `-k` to narrow) |
| Isolated core-only suite | `make core-test` |
| Focused SDK interface checks | `uv run --locked --extra mcp pytest tests/transport` |
| Full automated gate | `make quality` |
| Optional local hook | `uv run --locked pre-commit install` |

A passing command exits 0. The isolated suite creates a fresh environment,
prints the versions of uv, Python and pytest, installs the locked `core-test`
group and the package, and checks that neither the MCP SDK nor Apple bindings
are installed. The `mcp` extra is locked but not part of the core environment.

The full gate checks formatting without edits, lint, typing, import boundaries,
pytest with branch coverage, the isolated core suite, and an installation of
the built wheel in a separate environment outside the checkout. CI runs the
same gate; it does not publish. None of these checks substitute for native
verification in the intended Mac and Codex launch contexts.

`src/limitaris/core` owns the policy and port contracts, `adapters` implements
outbound ports, and `interfaces` hosts the CLI and stdio transport. The base
distribution needs neither Apple bindings nor an MCP dependency. With the
locked `mcp` extra installed, `limitaris-mcp` runs the stdio entry point.

## Calendar listing on macOS

Build and authorize the helper using the macOS Swift toolchain:

```sh
mkdir -p "$HOME/Applications"
sh scripts/native/build_calendar_helper.sh "$HOME/Applications"
app="$HOME/Applications/Limitaris Calendar.app"
open -n -W -a "$app" --args authorize
```

In the macOS prompt, grant **Limitaris Calendar** full Calendar access, the
EventKit permission required for reads. The helper uses this permission for
metadata lookups. The app-install location is shared by the CLI and MCP
server for the current macOS user.

To select a source, run the helper locally with the exact calendar name.
Use the account and color metadata to distinguish matching entries and
select the exact ID:

```sh
"$app/Contents/MacOS/LimitarisCalendar" discover "Calendar name"
```

Stop both clients' Limitaris servers before changing policy. Copy the
selected ID into the operator command, then restart the servers:

```sh
limitaris policy grant calendar_list CALENDAR_ID
limitaris calendar_list
```

The `calendar_list` MCP tool and CLI accept an optional `sources` array of
exact IDs. With omitted scope they list only sources granted for listing.
The current implementation examines up to 32 sources, returns up to 32
rows, and allows 12 seconds per listing. Each calendar title is limited
to 4,096 UTF-8 bytes. A stale ID is unavailable and requires selection
and a fresh grant if the calendar's ID changes.
Grant administration and source discovery run at the operator's terminal.

## Disposable VM verification

For transferring the checkout and resuming in UTM, give Codex the
[VM handoff](docs/handoffs/limitaris-utm.md).

Start with the [no-data Codex launch probe](docs/evidence/t02-launch.md) in
both supported clients. The [VM replay checklist](docs/evidence/t12-vm-replay.md)
links to the Mail and EventKit probes and their synthetic import files. Do
not use these probes on a login with production Mail or Calendar accounts.
