# T02: Disposable Codex stdio launch

**Status:** Probe prepared; actual Codex CLI and VS Code extension launches
are unverified. Do not start the native probes on a live account.

## Inventory and evidence

| Check | Observation on 2026-12-11 |
| --- | --- |
| macOS | `sw_vers`: 27.2.1 (26B131) |
| Codex CLI | `codex --version`: 0.177.1; the older version in the plan is historical |
| VS Code extension | Extension 26.1209.21055 present on disk (also 26.1204.51411); the active instance/version has not been observed |
| SDK | Official MCP Python SDK 2.3.0, installed via the locked `mcp` extra |
| SDK subprocess | `uv run --locked --extra mcp pytest tests/transport/test_launch_probe.py`; a real SDK client listed one tool and received the constant response over stdio with empty server stderr. This is not Codex evidence. |
| Disposable context | Current workspace is under the operator's regular account. No operator-provided disposable, signed-in Codex context with synthetic-only fixtures was identified. Normal client config, native stores and permissions were not changed or opened. |
| Codex CLI / extension | Actual tool calls, process ancestry, and listening-socket checks pending separately in both clients. |

## Run in a disposable context

1. Use an operator-controlled disposable macOS login or VM with no production
   mailboxes, calendars, or cloud sync. Prepare both real Codex clients in that
   context. For this probe, do not grant any Mail or Calendar permissions and
   do not seed any user data; the tool returns a constant. Later native
   probes need their own synthetic fixtures and permission checks.
2. In a checkout inside that context, run
   `uv sync --locked --no-default-groups --extra mcp`. Resolve the full paths
   to the checkout's `.venv/bin/python` and `scripts/stdio_probe.py`. Add only
   the following server entry to the disposable context's Codex configuration.
   OpenAI documents [local stdio options](https://learn.chatgpt.com/docs/extend/mcp?surface=cli#stdio-servers)
   and the [shared Codex configuration](https://developers.openai.com/resources/docs-mcp)
   for the CLI and IDE extension. Do not use the normal profile.

   ```toml
   [mcp_servers.limitaris_launch_probe]
   command = "/absolute/path/to/limitaris/.venv/bin/python"
   args = ["/absolute/path/to/limitaris/scripts/stdio_probe.py"]
   ```

3. Start a fresh session in each client, confirming the actual version in
   each. Ask it to call only the Limitaris launch probe, not a shell command
   and not Mail or Calendar. Confirm that the tool call (not a model's prose)
   returns `{"probe":"limitaris-stdio-ok"}`.
4. While each session is open, identify the probe's PID from the exact
   script path, then walk its parent PIDs with `ps -p PID -o pid=,ppid=,comm=`.
   Record only executable identities and redact account-specific paths; a
   manually launched probe is not a proxy for the extension's child process.
   Run `lsof -nP -a -p PID -i` and confirm no listening socket; verify that
   no diagnostic line is present on the protocol stream.
5. For `T03` and `T04`, use the observed launch chains to correlate a
   permission prompt and macOS Privacy & Security entry with the actual
   request. If attribution is unclear, record that and stop rather than
   granting broader access. `T02` itself makes no TCC request.
6. Close both sessions, remove just the disposable probe entry, and verify
   the probe processes have exited. Do not remove unrelated configuration.

## Evidence to fill during execution

For each client record the confirmed version, redacted launch command and
process chain, tool result, socket observation, stdout/stderr disposition,
and cleanup result. Mark each unobserved field as pending.
