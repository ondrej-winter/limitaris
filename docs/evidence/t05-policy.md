# T05: Shared policy and disclosure boundary

**Checked on 2026-12-11:** macOS 27.2.1 (26B131), Python 3.13.15, uv
0.13.14, pytest 9.2.0. Fixtures: committed typed in-memory reader, throwaway
policy directories, and child processes in `tests/core`. No Apple or MCP
integration was installed in the isolated core environment.

| Check | Evidence |
| --- | --- |
| Exact grants and scope | `test_access.py`, `test_policy_cli.py`, and `test_policy_file.py`: CLI grant/revoke with an injected exact-source selector; search-only vs read; omitted scope; mixed, duplicate, wrong-kind, and deny-only scopes; empty/missing/malformed policy; no rebinding to a substitute source. |
| Source-constrained disclosure | `test_access.py`: fake records moved while being resolved/read or before output; zero denied-source reads; mismatched provenance discarded; missing and out-of-scope responses are identical. |
| Policy effect and multiprocessing | `test_policy_process.py`: two concurrent readers paused by pipes, busy refusal with byte-for-byte unchanged policy, process termination without flushing a payload, restart with the old reference denied and other grants still working. A reader starting before the atomic rename cannot load policy. |
| File boundary | `test_policy_file.py`: stable lock inode, local ownership/mode checks, unsafe file forms rejected, and atomic publication failure leaves prior bytes intact. |
| Gate | `make quality`: formatting, Ruff, types, import boundaries, 45 tests (95.48% branch-enabled coverage), isolated core suite (44 tests), and installed-wheel smoke passed. |

The default store is `~/.limitaris/policy.json` for the process's OS user
(not the `HOME` environment variable). Production grant selection is not
available until the approved native selectors land; fixture registration is
available only to tests. The shared lock is held from before policy loading
until a serving process can no longer emit output. Stop all serving
processes before attempting a change; a busy refusal leaves policy unchanged.
Do not replace, delete, or edit the store or lock outside this procedure.
The store is not a security boundary against arbitrary programs running as
the same OS user.

This is synthetic authorization and filesystem evidence, not proof of native
identity, macOS permission, or either installed Codex client's behavior.
