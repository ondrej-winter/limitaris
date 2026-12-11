# Limitaris

Limitaris is being built as a local, read-only Mail and Calendar MCP server for
Codex with an operator CLI. The shared policy, transport, and five operation
contracts pass fixture tests. No Mail or Calendar tools are registered in
production until their native paths are verified.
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
locked `mcp` extra installed, `limitaris-mcp` runs the stdio entry point. It
currently advertises no data tools.

## Disposable VM verification

For transferring the checkout and resuming in UTM, give Codex the
[VM handoff](docs/handoffs/limitaris-utm.md).

Start with the [no-data Codex launch probe](docs/evidence/t02-launch.md) in
both supported clients. The [VM replay checklist](docs/evidence/t12-vm-replay.md)
links to the Mail and EventKit probes and their synthetic import files. Do
not use these probes on a login with production Mail or Calendar accounts.
