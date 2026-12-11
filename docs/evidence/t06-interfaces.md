# T06: Shared CLI and MCP boundary

**Checked on 2026-12-11:** macOS 27.2.1 (26B131), Python 3.13.15, uv
0.13.14, pytest 9.2.0, official MCP SDK 2.3.0. Fixture revision: the tests
and probe committed with this slice; only synthetic data and throwaway policy
directories.

| Check | Evidence |
| --- | --- |
| Interface parity and deny-before-read | `test_dispatch.py`: a real SDK client over a subprocess pipe and a CLI subprocess produced the same allow/deny/invalid responses. The separate fake read trace was empty for invalid, mixed, denied, and missing-record requests. |
| Safe responses and diagnostics | Both paths distinguish permission loss from unavailable reference and general failure. All four combinations of coverage and result omissions passed. Distinct content, query, source, reference, helper stdout, and helper stderr markers did not reach diagnostics or error responses. CLI parser and SDK-invalid parameters and unknown methods were also checked. |
| Stop–apply–restart | `test_stop_apply_restart.py`: both interface processes paused before output; the operator CLI refused to revoke while they held their policy leases. CLI termination and MCP stdin EOF emitted no paused result or content. The SDK can send a generic connection-closed frame. After both exited, the operator CLI applied the revocation and both restarted interfaces denied the retained reference; the separate grant still worked. |
| Exposed surface | `test_stdio_boundary.py`, `test_process_errors.py`: production CLI has policy administration but no data handlers; production MCP lists no tools and rejects unregistered calls and command-line overrides. The injected fixture's schema has read-only annotations and rejects extra input fields. Fixtures and probe scripts are not in the wheel. |
| Gate | `make quality`: formatting, lint, types, import boundaries, 62 passing tests (96.74% branch-enabled coverage including subprocesses), an isolated 44-test core suite without the SDK or Apple bindings, and an installed-wheel smoke check passed. `uv audit --locked` found no known advisories or adverse project statuses in 55 examined dependencies on that date. |

## Contract carried into feature slices

- The CLI and MCP consume the same typed operation registration, decoder,
  authorized scope, and response mapping. Each feature must register only its
  supported read operation once native feasibility and that slice are verified.
  Grant administration cannot be registered as a tool.
- A successful data envelope carries `data`, `coverage` and
  `omitted_matches`; the last two fields are independent. Failure contains
  only a fixed error category. Missing or ungranted lookups both use
  `unavailable`. Fixture limits and fields are not release choices.
- Native helpers, when implemented, must use private captured subprocess
  streams and never inherit protocol stdout; native permission behavior and
  helper output capture have not been exercised. The fixture used a child
  with captured synthetic stdout/stderr to test that exception detail is not
  forwarded. Actual native helper behavior belongs to the native slices.

This result does not verify either installed Codex client, any native access
or permission, or release acceptance.
