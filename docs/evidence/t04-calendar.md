# T04: Synthetic EventKit feasibility probe

**Prepared, not run natively.** The helper is an experimental executable,
not a product adapter. Its plist passed `plutil -lint`, Swift linked it
against the installed macOS SDK, and the Python report tests passed. No
permission request or EventKit data call was made. Do not execute it
against a real Calendar store.

The probe checks authorization status before creating a read-capable event
store. It treats write-only as no read permission and never writes an event.
Apple documents the [required permission strings and authorization
behavior](https://developer.apple.com/documentation/EventKit/accessing-the-event-store)
and the [risk of an implicit permission upgrade after a
fetch](https://developer.apple.com/documentation/technotes/tn3153-adopting-api-changes-for-eventkit-in-ios-macos-and-watchos).
The helper's embedded plist identity is a candidate, not a verified TCC
attribution.

The scan accepts the exact candidate calendar ID and a window up to 31
days. It passes only that calendar to the [EventKit
predicate](https://developer.apple.com/documentation/eventkit/ekeventstore/predicateforevents%28withstart%3Aend%3Acalendars%3A%29)
and caps enumeration callbacks at 32 accepted observations. It reports
counts of all-day and detached events, occurrences with an original date,
and unexpected calendars without returning any summaries or IDs. Callback
and direct subprocess bounds do not prove that the EventKit daemon limits
or cancels all underlying work. The probe does not establish a durable
identity or a correct all-day date mapping.

## Build and run only with VM fixtures

Build without launching Calendar:

```sh
out=$(mktemp -d)
plutil -lint scripts/native/CalendarProbe-Info.plist
swiftc -parse-as-library -module-cache-path "$out/cache" \
  scripts/native/CalendarProbe.swift -o "$out/CalendarProbe" \
  -Xlinker -sectcreate -Xlinker __TEXT -Xlinker __info_plist \
  -Xlinker "$PWD/scripts/native/CalendarProbe-Info.plist"
```

1. On the disposable VM, complete [T02](t02-launch.md) and create the
   [synthetic-only attestation](t03-mail.md). Create a local calendar named
   `Limitaris-Probe` and a denied control. Seed a timed event, an all-day
   event, and a recurring event with a later occurrence moved to a different
   date. Include a same-named replacement scenario. Use Calendar's UI to
   seed fixtures; the helper does not mutate them.
2. Configure `scripts/native_probe.py` as a disposable stdio server with
   one of these sets of arguments, then start a fresh session in each
   supported client and invoke `probe_calendar`. Replace the configuration
   only between sessions.

   ```text
   calendar /absolute/path/to/utm-attestation /absolute/path/to/CalendarProbe status
   calendar /absolute/path/to/utm-attestation /absolute/path/to/CalendarProbe request-write-only
   calendar /absolute/path/to/utm-attestation /absolute/path/to/CalendarProbe request-read
   calendar /absolute/path/to/utm-attestation /absolute/path/to/CalendarProbe scan CALENDAR_ID START_EPOCH END_EPOCH
   ```

   Use disposable permission resets between scenarios. Observe absent,
   denied, revoked, write-only and full access. Record which identity
   macOS prompted for and check its actual Privacy & Security entry. If the
   executable's attribution or permissions cannot be demonstrated, do not
   substitute a different process as passing evidence.
3. For the **local operator only**, the built helper's
   `limitaris-utm-synthetic-only discover` mode privately lists IDs of
   matching fixture calendars; it is not exposed over MCP. Run it only
   in the VM with established synthetic access. Keep the IDs private;
   identify exactly one allowed ID before adding a same-name control.
   Re-run with the old ID after restart, sync or replacement; a match to a
   different calendar is a failed identity check.
4. Scan the expected old and new windows of the detached occurrence and
   compare counts with the seeded fixture. Then establish whether
   [EventKit's occurrence fields](https://developer.apple.com/documentation/eventkit/ekevent)
   can support source-constrained dereference of an exact later instance.
   Test non-host query zones and daylight-saving transitions using
   date-only fixtures. This first probe does not prove that the original
   date, effective date and actual event ID can be combined reliably, or
   that date-only information survives the native mapping.
5. Record redacted results and limitations. Remove the probe configuration
   and test permission when done. Do not close T04 or register a native
   Calendar tool on the strength of the build or the initial count scan.
