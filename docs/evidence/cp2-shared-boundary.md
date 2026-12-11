# CP2: Shared boundary checkpoint

**Passed on 2026-12-11**, reviewing `T05` and `T06` through commit
`5ab8a9a`. Environment: macOS 27.2.1 (26B131), Python 3.13.15, uv
0.13.14, MCP SDK 2.3.0. Fixture revision: the committed test endpoint and
in-memory reader; all stores were disposable.

A separate SDK stdio and CLI subprocess run produced the following redacted
transcript. Read counts come from a fixture-only dispatch trace, not from
the absence of data in a response.

| Request | Identical result | CLI exit | Content reads across both paths |
| --- | --- | --- | --- |
| Authorized reference | `data`, `coverage`, `omitted_matches` | 0 | 2 (one per path) |
| Mixed granted/ungranted scope | `unavailable` | 1 | 0 |
| Attempted policy override | `invalid_request` | 2 | 0 |

The fixture tool list contained only its injected read operation. Production
listed no data or management tools. The redacted diagnostics reported stdio
start/stop and `mail_read` decisions `allowed`, `unavailable`, and
`invalid_request`, without request values.

The focused review command passed **19 tests**:

```sh
uv run --locked --extra mcp pytest -q \
  tests/transport/test_stop_apply_restart.py \
  tests/transport/test_stdio_boundary.py \
  tests/core/test_access.py tests/core/test_policy_process.py
```

The paused CLI and MCP tests exercised busy refusal, process stop without
a paused payload, successful revocation, and denial of a retained reference
after restart. Source movement and unexpected provenance were covered in the
fake-reader tests. The full gate and independent core install are recorded
in [T06 evidence](t06-interfaces.md).

This closes the shared fixture gate only. No native features are registered.
The [disposable T02](t02-launch.md) launches in the installed Codex CLI and VS
Code extension remain the first prerequisite for native work.
