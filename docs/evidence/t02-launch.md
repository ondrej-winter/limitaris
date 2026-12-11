# T02: Disposable Codex stdio launch

**Status:** Both real Codex clients returned the expected probe result in the
VM. Extension stdio observations require reconciliation and session cleanup
is pending, so T02 remains open. Do not start the native probes on a live
account.

## Development Mac inventory and evidence

| Check | Observation on 2026-12-11 |
| --- | --- |
| macOS | `sw_vers`: 27.2.1 (26B131) |
| Codex CLI | `codex --version`: 0.177.1; the older version in the plan is historical |
| VS Code extension | Extension 26.1209.21055 present on disk (also 26.1204.51411); the active instance/version has not been observed |
| SDK | Official MCP Python SDK 2.3.0, installed via the locked `mcp` extra |
| SDK subprocess | `uv run --locked --extra mcp pytest tests/transport/test_launch_probe.py`; a real SDK client listed one tool and received the constant response over stdio with empty server stderr. This is not Codex evidence. |
| Disposable context | Current workspace is under the operator's regular account. No operator-provided disposable, signed-in Codex context with synthetic-only fixtures was identified. Normal client config, native stores and permissions were not changed or opened. |
| Codex CLI / extension | Actual tool calls, process ancestry, and listening-socket checks pending separately in both clients. |

## VM evidence (2026-12-11)

The VM checkout at `7d9bdc4` ran macOS 27.2.1 (26B131), Python 3.13.18,
uv 0.13.14, and MCP SDK 2.3.0. `make quality` passed (109 tests, 97.66%
coverage, 81 isolated core tests, and an installed-wheel smoke check).
Both native helpers built but were not executed. No native store or
permission was accessed. The only test fixture was the constant-output
script at that revision.

| Observation | Codex CLI 0.177.1 | VS Code Codex extension |
| --- | --- | --- |
| Context | Separate signed-in Codex home in the VM; real `codex exec --ephemeral` session | Isolated VS Code profile; active bundled `codex` executable was under extension directory `openai.chatgpt-26.1209.21055-darwin-arm64`. |
| Launch | `<checkout>/.venv/bin/python <checkout>/scripts/stdio_probe.py`; probe's direct parent was the `codex` client, launched by a shell under the operator's Codex CLI | `<checkout>/.venv/bin/python <checkout>/scripts/stdio_probe.py`; observed chain `python` → `codex` → `Code Helper (Plugin)` → `Code`. |
| Actual tool result | The completed `launch_probe` tool event contained `{"probe":"limitaris-stdio-ok"}` as structured data; no shell tool was called in the session | Real extension MCP tool returned structured `{"probe":"limitaris-stdio-ok"}` with no tool error. |
| Sockets and stdio | `lsof -nP -a -p PID -i` listed no Internet socket while the probe was alive. The protocol result decoded successfully; no probe or protocol diagnostics appeared on captured CLI stderr. | Prepared observer listed no Internet socket, emitted no lsof error, and confirmed the probe PID remained alive. Structured response decoded. Separate live descriptor check unexpectedly showed stdin on `/dev/null` and stdout/stderr on the same pipe; clean, separate protocol/diagnostic streams are not established by this observation. |
| Cleanup | The CLI exited and no process matched the probe command. Keep the temporary MCP entry only until the extension check finishes. | Pending: active session must close before removing the temporary probe entry and checking for process exit. |

The extension observer initially failed because sandboxed `ps` was denied; the
read-only escalated observer succeeded. A separate escalated `ps` and `lsof`
check confirmed the active extension executable and the descriptor observation
above. No Mail or Calendar data or permissions were accessed.

The first CLI attempt started the probe but could not display the tool
approval prompt in noninteractive mode; it was not a successful call.
The retry used a CLI-only, per-tool approval override for the
constant-output probe. See the [Codex MCP configuration reference](https://learn.chatgpt.com/docs/extend/mcp?surface=cli).
The override did not change the IDE or authorize any native access.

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
