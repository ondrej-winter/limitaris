# T03: Synthetic Mail feasibility probe

**Prepared, not run natively.** The operator deferred native verification
until a disposable UTM VM is available. The AppleScript compiled with
`osacompile` against Mail's installed dictionary on macOS 27.2.1 (26B131).
The Python tests verified VM attestation and redacted report parsing. Mail
was not launched or queried. This is not evidence that Mail honors the
scope of the Apple event.

## What this tests

Mail's installed `Mail.sdef` declares an account ID and a message ID. The
mailbox class exposes a name, account and container but no mailbox ID.
The candidate addresses a message ID **under the selected mailbox** in the
content request itself. Account ID and mailbox name are sufficient to
select the deliberately prepared fixture for this test, not to identify a
production mailbox across replacement. Do not reuse this pair as a
durable grant. If a replacement cannot be distinguished without protected
content access, deny that source; do not broaden the lookup.

The probe reports examined, body-only matches and missing bodies, read/flag
stability and elapsed time. It does not return content or identities. It
rejects more than 16 fixture messages or a message reported as over 64 KiB;
these checks do not prove a Mail-side transfer bound. A single Apple event
can time out after five seconds; the wrapper also times out its direct
child. Neither proves Mail cancels work already dispatched.

## Run only in the UTM VM

1. Complete [T02](t02-launch.md) in both clients. Provision a synthetic
   account, top-level mailbox `Limitaris-Probe`, and a denied synthetic
   account with a same-named mailbox. No production accounts or cloud sync.
   Seed only small messages; put `limitaris-fixture-body-only` only in the body
   of one allowed and one denied message. Set distinct read/flag states.
2. In the VM only, determine the native **fixture account** ID via the
   Mail scripting dictionary using the exact fixture account name and a
   metadata-only lookup. Require exactly one result. Keep the ID private.
   Create a VM-only file outside the repo containing exactly
   `limitaris-utm-synthetic-only` and a line ending. This is an operator
   attestation, not automatic detection; never create it on a live account.
3. In the disposable Codex configuration, use the same style of stdio
   entry as T02, pointing at the checkout's Python and
   `scripts/native_probe.py`; pass these script arguments:

   ```text
   mail /absolute/path/to/utm-attestation FIXTURE_ACCOUNT_ID
   ```

   In each client invoke `probe_mail`. Record the permission prompt's
   attribution, the process chain, cold/warm counts and elapsed time, and
   the result when consent is denied and then revoked. Use the fixed report
   only; do not retain account identifiers or message content.
4. Compare the prepared Mail flags and read state before/after. Measure idle
   traffic and the call against a controlled endpoint, including a fixture
   attachment and remote-resource marker as described in `T12-V3`. Compare
   the allowed and control fixture counts. Remove or replace the allowed
   same-named mailbox and record that the dictionary lacks an exact mailbox
   ID; test for an independently verifiable identity before accepting any
   grant strategy. A nonzero result from a replacement is a failure, not a
   successful search. The current report does not prove that a stale ID
   cannot move outside the mailbox between resolution and content read.
5. Remove the disposable MCP entry and attestation after verification.
   Leave `T03` and native Mail slices open unless scoped lookup, safe
   staleness and bounded, side-effect-free read behavior are demonstrated.

Compiler-only check (does not run Mail):

```sh
out=$(mktemp -d)
osacompile -o "$out/mail.scpt" scripts/native/mail_probe.applescript
```
