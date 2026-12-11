# Next: resume Limitaris in the UTM VM

## On the development Mac

Copy `.tmp/limitaris-utm-handoff.bundle` into the disposable macOS UTM guest.
Do not run the native probes on your regular macOS login.

## In the VM

Use a guest with no production Mail or Calendar accounts. Install Git,
Python 3.13, uv 0.13.14, the Codex CLI, and the VS Code Codex extension.
The later EventKit probe also needs `swiftc` and a macOS SDK. Sign in to
Codex yourself when prompted.

Clone the bundle (replace the path with its location in the guest):

```sh
git clone --branch master "/path/to/limitaris-utm-handoff.bundle" limitaris-vm
cd limitaris-vm
```

The [full VM handoff](docs/handoffs/limitaris-utm.md) records the current
state. Open this checkout in Codex and paste:

> Read `docs/handoffs/limitaris-utm.md` and continue
> `docs/plans/limitaris-v1-plan.md` from **T02**. Use only
> synthetic fixtures in this disposable VM. Verify and commit each slice
> locally. Keep unverified checks open. Do not push or publish.

The first check is the [no-data stdio probe](docs/evidence/t02-launch.md)
in real sessions in **both** the Codex CLI and VS Code extension. It needs no
Mail or Calendar permission. After it passes, follow the
[VM replay checklist](docs/evidence/t12-vm-replay.md) for T03 and T04;
fixture-only host tests do not count as native evidence.
