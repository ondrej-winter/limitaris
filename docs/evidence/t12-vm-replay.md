# T12: Disposable VM replay inputs

**Prepared, not run natively.** These synthetic files are also useful for
the initial `T03` and `T04` probes. No fixtures were imported into a native
store and no HTTP listener was started on the development Mac. After the
probes, rerun these checks with the shipped adapters to satisfy T12.

## Prepare the guest

Use the operator's disposable UTM guest with no production Mail or Calendar
accounts, cloud sync, or inherited macOS permissions. Complete
[T02](t02-launch.md) first; then use the [Mail](t03-mail.md) and
[EventKit](t04-calendar.md) probe configurations. Record the guest's
macOS and client versions and process identities separately from host metadata.

The files under [`scripts/native/fixtures`](../../scripts/native/fixtures)
contain only synthetic data. Install them as follows:

- **Mail.** Use Mail's [File → Import Mailboxes → Files in mbox format
  procedure](https://support.apple.com/en-ie/guide/mail/mlhlp1030/mac).
  Move the messages into the allowed and control fixture mailboxes, e.g.
  identically named `Limitaris-Probe` mailboxes in separate synthetic
  accounts. Both bodies contain `limitaris-fixture-body-only`; neither
  subject does. The allowed fixture also has a synthetic attachment, inline
  image URL and plain link. Record actual received dates after import before
  using a received-date predicate. Seed distinct read and flagged states.
  Use an uncached synthetic server-backed message for the unavailable-body
  and attachment-transfer scenarios; a local mbox import alone cannot
  exercise them.
- **Calendar.** Use Calendar's [import
  procedure](https://support.apple.com/en-am/guide/calendar/icl1023/mac) to
  load each `.ics` into a separate fixture calendar. Files are stored as
  LF for review; for wire-format CRLF, make a guest-only copy with
  `awk '{printf "%s\r\n",$0}' SOURCE.ics > IMPORT.ics` using distinct
  paths. Compare the imported fixtures in Calendar before running the probe.
  The allowed file has a weekly series and the
  [original recurrence ID](https://www.rfc-editor.org/rfc/rfc5545.html#section-3.8.4.4)
  of its moved member: 2026-03-29 12:00 UTC moves to March 30 at 12:00 UTC.
  The denied calendar has a separate event at the effective start.
  The allowed calendar also has a March 29 all-day event and a timed
  event crossing Central European daylight saving time. If import does
  not reproduce the detached occurrence, recreate the move through
  Calendar before counting results. Test original versus effective
  windows and check all-day dates in `Europe/Prague` with the VM in
  a different zone.

## Observe Mail side effects

Only in the disposable guest, serve the dedicated two-file directory with:

```sh
python3 -m http.server 8412 --bind 127.0.0.1 --directory scripts/native/fixtures/http
```

This is the fixture endpoint, not Limitaris's transport. Establish an idle
baseline, note Mail privacy settings and whether remote content is already
cached, and use an isolated positive control to show that the monitored
endpoint receives the request. A manual request merely validates the
listener; if Mail's resource path cannot be observed under the relevant
settings, mark that scenario inconclusive. Record time-correlated hits
for each native operation without retaining real traffic. Verify attachment
body-section access separately against the uncached synthetic Mail server;
HTTP logs and an empty tool attachment field are not attachment evidence.

## Record the result

For each client and CLI path, record scenario, fixture revision, source
relation (allowed/same-name control/moved/replaced), authorization before
and after, outcome category, fixture state change, and any resource
requests in the observation window. For paused native work record busy
refusal, shutdown with no old payload, the policy change, and denial of
the retained reference after restart. Record errors using categories,
not raw native details, account identifiers or message/event content.

Remove the disposable server entries, stop the fixture endpoint, delete
the attestation and restore guest permissions when finished. Do not mark
T12 checked until both real integrations and launch identities have been
observed with the required controls.
