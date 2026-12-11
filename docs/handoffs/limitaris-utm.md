# Limitaris: handoff to Codex in the UTM VM

## Operator: transfer and start

Copy `limitaris-utm-handoff.bundle` into the disposable macOS guest. The
bundle contains the local `master` history, including work that has not been
pushed. In the guest, clone it into a fresh directory:

```sh
git clone --branch master "/path/to/limitaris-utm-handoff.bundle" limitaris-vm
cd limitaris-vm
git status --short --branch
```

Open that checkout in the installed Codex CLI and VS Code Codex extension.
Sign in to the guest clients yourself if needed. Paste this into the initial
Codex session:

> Read `docs/handoffs/limitaris-utm.md` and continue the Limitaris v1 plan from
> the **Codex: resume here** section. Verify and commit each slice locally.
> This is the disposable UTM guest; use only the synthetic fixtures. Do
> not push or publish.

## Codex: resume here

**Goal:** Continue [the v1 implementation plan](../plans/limitaris-v1-plan.md)
slice by slice against the [accepted specification](../specs/limitaris-v1-spec.md)
(`LIM-001`, revision 2). Verify and locally commit each completed slice before
moving on. Continue independent work if one native path is blocked. Do not mark
a requirement complete on the strength of offline tests, and don't push or
publish.

### Starting state

- Implementation through `3b2ad21` is in the bundle. `T01`, `T05`, `T06`,
  and `CP2` are complete. All five operation contracts pass
  [fixture-only checks](../evidence/offline-operations.md) through both the
  CLI and MCP stdio (`T07-V1`–`T11-V1`).
- The host's last automated gate passed: 109 tests, 97.66% coverage,
  81 isolated core tests and an installed-wheel smoke check. The Mail
  AppleScript compiled and the Swift EventKit probe linked on the host;
  neither ran against a native store.
- [T02](../evidence/t02-launch.md) passed for both installed clients in the
  original UTM guest. Repeat it if the guest, client or launch configuration
  changes; otherwise proceed to `T03` and `T04` after confirming the guest
  is synthetic-only.
- Production registration is deliberately empty. Native feasibility
  (`T03` and `T04`), shipped native operations and release acceptance are
  **not verified**.

### Confirm the guest before accessing native services

1. Confirm this is the operator's disposable guest and that Mail and
   Calendar contain only synthetic fixtures or empty stores. Do not use
   production accounts, inherited permissions, private app databases, Full
   Disk Access, or a substitute integration. If isolation is uncertain,
   stop native work and ask the operator.
2. Check the commit and working tree, and record the actual guest macOS,
   Codex CLI and VS Code extension versions separately from the host
   evidence. Use Python 3.13 and uv 0.13.14. For the Swift probe, verify
   that the guest can run `swiftc` with a macOS SDK.
3. From the repository root, run `make quality` (see
   [development checks](../../README.md#development-checks)). Do not count
   a passing gate or a standalone SDK child as either installed Codex
   client's native evidence. Leave client sign-in and approval of macOS
   permission prompts to the operator; record which identity was shown.

### Execute the first open slices

| Order | Task | Evidence required before closing it |
| --- | --- | --- |
| 1 (only if the launch context changed) | [T02: no-data stdio launch](../evidence/t02-launch.md) | Run the prepared probe in **real sessions in both the Codex CLI and the VS Code extension**. Record the tool result, redacted process chain, clean stdio and absence of a Limitaris listener. This probe needs no Mail or Calendar permission. |
| 2 | [T03: Mail feasibility](../evidence/t03-mail.md) | Use the [VM replay fixtures](../evidence/t12-vm-replay.md). Demonstrate source scope and the effect of moves and replacement, bounded body reads, and lack of observed side effects with valid controls. The installed host Mail dictionary exposed no mailbox ID; account ID plus mailbox name is only a way to select the fixture, not a durable grant. Do not adopt it as an identity fallback. |
| 3 | [T04: EventKit feasibility](../evidence/t04-calendar.md) | Build the helper on the guest. Record permission attribution and refusal under denied, revoked and write-only permission. Verify exact calendar selection, later/detached occurrence identity, date and zone handling, and bounded work. Counts from the prepared probe alone don't establish a working identity or date mapping. |
| 4 | CP1, then native operation and final gates | Review the findings against `LIM-001`. Finish and register only operations backed by a verified native strategy. Then follow T12–T14 and the final handoff gates, including the operator's approval of measured workload limits. |

Keep working evidence in the linked `docs/evidence/` files and the plan's
checkboxes. For each run retain the guest revision, client and process identity,
fixture revision, expected and observed behavior, and any limits of
observation. Do not retain native account or source IDs, raw native errors,
credentials, or content in transcripts or commits. If a probe is inconclusive,
record the specific missing observation and keep that check open. Remove
disposable server entries and temporary permissions after the relevant tests.

If you finish work in the VM, report the verified and open checks, commit IDs,
and whether the working tree is clean. Do not use the bundle as a push target.
