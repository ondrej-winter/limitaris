# T04: Synthetic EventKit feasibility probe

**Feasibility verified.** The real guest CLI from Terminal verified the scoped
recurrence and zone-boundary replays. The separately launched, signed probe
app also read the detached occurrence. When the CLI ran under VS Code,
macOS blocked both Calendar permission requests because the responsible
process lacked the Calendar entitlement. The actual extension reproduced
the same attribution. LaunchServices then ran the signed helper from the
extension and the helper read the expected detached occurrence.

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

## UTM continuation evidence (2026-12-11)

The operator confirmed that this disposable guest has only empty or synthetic
Mail and Calendar stores, no production accounts or cloud sync, and no
inherited native permissions. The original isolated guest checkout and client
profiles were present; the handoff bundle was merged locally at `affaad7`.
Tracked product code, tests, probe scripts and lockfiles match `9adf837`.

| Preflight | Observation |
| --- | --- |
| Guest | macOS 27.2.1 (26B131), arm64; Codex CLI 0.177.1; previously verified isolated VS Code profile with extension 26.1209.21055 installed. |
| Toolchain | Python 3.13.18, uv 0.13.14, MCP SDK 2.3.0; macOS SDK available. |
| `make quality` | Passed from the restored guest checkout: 109 tests, 97.66% coverage, 81 isolated core tests, and successful installed-wheel smoke. |
| Native build | Plist lint, Swift linking and Mail AppleScript compilation passed; builds alone are not native operation evidence. |

The original isolated Codex CLI profile launched the guest checkout's Python
and `scripts/native_probe.py` with the newly built helper and a temporary
operator-attested marker. The constant placeholder calendar ID for the scan
was not a native identifier. No native fixture content was required or read
for these checks. Both real ephemeral CLI sessions invoked the configured MCP
tool and returned structured results:

| Scenario | Expected | Observed |
| --- | --- | --- |
| Calendar authorization status, before any permissions request | `not-determined` | `not-determined`, 316 ms |
| Scan with no read authorization, placeholder ID and finite window | Refuse before creating an event store | `not-determined`, 54 ms |

The scan probe was observed as a direct child of `codex` (redacted chain:
`python` → `codex`). No Internet socket was listed for the probe, and the
socket/ancestry observer emitted no diagnostic. The completed tool result
was decoded from the real CLI's structured event. Neither run verifies the
identity macOS will attribute to a permission prompt. A CLI-only, per-tool
approval override was used for these fixed no-permission probes; OS consent
was neither requested nor granted. The isolated VS Code profile was also
reopened. The configured probe was
observed in the chain `python` → extension-bundled `codex` → Code Helper
(Plugin) → Code, with no Internet socket listed. No actual IDE tool-call
result was obtained, so this is launch-only evidence. The operator was
asked to invoke the tool and confirm availability for native permission
prompts; these interactions were not completed in this run.

The synthetic import copies were prepared but have not been imported or
validated. VS Code permission refusal, denied/revoked/write-only/full-access
scenarios, native source and occurrence identity, and bounded-work evidence
remain open. The temporary server entry and attestation were removed, the
probe was stopped, and no remaining process matched the temporary probe.
No native permission was requested or changed.

## CLI permission requests under VS Code (2026-12-11)

The operator confirmed the current UTM guest contains synthetic or empty
stores. With the same `9adf837` probe source, a fresh ephemeral Codex CLI
0.177.1 session returned the constant T02 result over stdio. The subsequent
Calendar sessions used the real CLI with the disposable server configured
for one fixed action per session. The Python probe was a direct child of
`codex`. The socket check listed no Internet socket for the live probe.

| Action | Structured result |
| --- | --- |
| Scan with a placeholder calendar ID | `not-determined`, 308 ms |
| Request write-only access | `not-determined`, 95 ms |
| Request full access | `not-determined`, 103 ms |

TCC attributed the requests to `com.microsoft.VSCode` as the responsible
process, `CalendarProbe` as the accessing process, and
`com.apple.calaccessd` as the requesting process. The log identified
`com.apple.security.personal-information.calendars` as missing from the
responsible process under its hardened-runtime prompting policy. The
returned state was still `not-determined`; the requests did not establish
an operator denial, write-only authorization, or read authorization.
The installed extension still needs its own native tool result and TCC
attribution. Apple documents the Calendar permission requirements in
[Accessing the event store](https://developer.apple.com/documentation/EventKit/accessing-the-event-store).

## CLI permission and scoped replay from Terminal (2026-12-11)

The same real Codex CLI launched from Terminal returned `full-access`
for `request-read` in 158 ms. The macOS privacy log attributed the Calendar
probe to `com.apple.Terminal`. The user-facing permission prompt was not
observed in this run.

A separate fixture setup executable seeded two new, local calendars named
`Limitaris-Probe` using the dates and recurrence in the tracked replay files.
It saved the later recurrence as a detached instance and stored the two
source IDs in a private guest file. The four scans ran in independent,
ephemeral Codex CLI sessions with the existing read-only probe.

| Calendar and window | Examined | All-day | Detached | Elapsed |
| --- | ---: | ---: | ---: | ---: |
| Allowed, first occurrence | 1 | 0 | 0 | 41 ms |
| Allowed, original slot | 1 | 1 | 0 | 44 ms |
| Allowed, effective slot | 1 | 0 | 1 | 47 ms |
| Same-named control, effective slot | 1 | 0 | 0 | 51 ms |

Each scan returned `ok`, `wrong_calendar: 0`, and `capped: false`.
The original slot returned the all-day event. The moved occurrence appeared
only in its effective slot when scanning the allowed calendar.

A separate read-only EventKit diagnostic from Terminal verified the exact
original and effective times on the detached instance. It re-enumerated the
same calendar and bounded effective window in a fresh store, and found
exactly one event with the same event identifier, original occurrence
time, and effective start. This is a candidate for scoped dereference.
The test covers a local calendar and one detached instance.

The guest's default time zone was `Europe/Prague`. The floating all-day
event began at March 29 00:00 local and ended at March 29 23:59:59 local.
The interval expected by R10 ends exclusively at March 30 00:00 local.
Extracting the native end's calendar date directly yields March 29.
A follow-up checked the one-day event and a separate two-day fixture.
For each, the diagnostic advanced the observed local 23:59:59 end by
one second, extracted the start and exclusive-end date components in
the guest's zone, and projected both dates into UTC. Both projected
intervals matched their seeded dates. This check covers the conversion
for these two events. A separate narrow query at March 29 22:30–23:00
UTC missed the projected all-day match when its UTC instants went
straight into the native predicate. An exact-source predicate covering
March 29 in the guest's zone retained the candidate. A shipped search
must preserve both timed coverage and projected all-day coverage within
its native work limits.
[Apple EventKit floating dates](https://developer.apple.com/documentation/eventkit/ekevent/startdate).

The fixture setup replaced only the control calendar with a new local
calendar of the same name. The old ID returned `scope-unavailable` in
33 ms through the real CLI. A 33-event window on the new calendar
returned `examined: 32`, `capped: true`, and `wrong_calendar: 0` in
43 ms. This verifies the stale-ID refusal and the accepted callback limit
for the local fixtures. A separate 31-day scan found both sentinel events
placed within two seconds of the window endpoints. It returned
`examined: 2` and `capped: false` in 41 ms. Native daemon work and
cancellation remain open.

The disposable helper was also packaged as an ad hoc signed macOS app
with the Calendar entitlement. LaunchServices ran it and its initial
status was `not-determined`. A full-access request produced a TCC prompt
event naming the packaged helper as the accessing process. The saved
result from that request was `full-access`. Scoped reads from the packaged
helper and the extension's own MCP permission result remain open.

## Sandbox continuation (2026-12-11)

The probe now supports `scan-window` for the T04 zone-boundary replay.
It builds one exact-calendar predicate covering both the timed window
and the native days corresponding to the query's civil dates. It then
checks each candidate for exact overlap in the query zone. A probe
window is limited to 31 elapsed days and the expanded predicate to 35
elapsed days, below EventKit's documented four-year truncation threshold.
The existing callback limit counts candidates, including those filtered
out by the overlap check. An uninterpretable all-day boundary fails the
scan. [Apple EventKit predicate limits](https://developer.apple.com/documentation/eventkit/ekeventstore/predicateforevents%28withstart%3Aend%3Acalendars%3A%29).

The Swift helper linked in the sandbox. Twelve assertions using synthetic
dates checked coverage of Prague's DST boundary from UTC, all-day exclusive
ends, timed overlap and zero-duration endpoints, and span expansion across
widely separated zones. An SDK stdio call with the real rebuilt helper
returned `not-determined` in 8 ms before opening a read-capable event store.
The offline `make quality` gate passed with 111 tests, 97.66% coverage,
81 isolated core tests, and an installed-wheel smoke check.
LaunchServices could not open the packaged app from the sandbox.

## CLI zone-boundary replay and packaged scan (2026-12-11)

The probe was rebuilt from the `9adf837` checkout with the working-tree
`scan-window` changes. Each replay ran through a fresh Codex CLI 0.177.1
session launched from Terminal in the same disposable guest and against
the same Terminal-seeded allowed calendar. The guest was in
`Europe/Prague` and both results returned `ok`.

| Replay window and query zone | Examined | Matched | All-day | Elapsed |
| --- | ---: | ---: | ---: | ---: |
| March 29 22:30–23:00 UTC, `UTC` | 2 | 1 | 1 | 90 ms |
| March 29 01:45–02:15 UTC, `America/Los_Angeles` | 2 | 1 | 0 | 41 ms |

Both scans returned zero wrong-calendar candidates and reported no cap.
The first retained the projected floating date after the native day had
ended. The second retained the timed match even though the query zone was
still on the previous civil day.

A third CLI replay queried the same-named replacement calendar from
March 30 11:00–11:05 UTC. The expanded predicate reached its 33-event
fixture cluster later that day, outside the exact search window. The
tool reported `examined: 32`, `matched: 0`, `capped: true`, and
`wrong_calendar: 0` in 50 ms. The callback cap remains visible even
when the exact filter yields an empty result. Apple documents synchronous
enumeration. The measured cap applies to callback processing. EventKit
daemon work and cancellation remain unverified.
[Apple EventKit enumeration](https://developer.apple.com/documentation/eventkit/ekeventstore/enumerateevents%28matching%3Ausing%3A%29).

LaunchServices also ran the previously authorized ad hoc signed probe app
outside the command sandbox. An exact-source scan of the allowed calendar's
effective slot returned one examined event, one detached event with an
original occurrence date, zero wrong-calendar candidates, and no cap.
Two fresh app identities, staged for the denial and write-only scenarios,
both returned `not-determined` for the same scan before any permission
request. An app-only Calendar permission reset failed because
`tccutil` could not resolve the previously authorized app's bundle ID,
including on retry from Terminal. No permission change was confirmed.
These runs established the absent-permission baseline for the follow-up
checks below.

## Actual VS Code extension attribution (2026-12-11)

In the disposable VS Code profile, extension `26.1209.22210` returned
`{"probe":"limitaris-stdio-ok"}` from the constant stdio probe. The
separately configured `request-read` tool returned `not-determined` in
111 ms. At 20:20:11 CET, the guest's TCC log attributed the Calendar
request to `com.microsoft.VSCode` as the responsible process,
`CalendarProbe` as the accessing process, and `calaccessd` as the
requesting process. TCC identified the missing Calendar entitlement on
VS Code as the reason for withholding the prompt. The result establishes
the behavior of the direct child and leaves the separately attributed
signed-helper path to verify under the actual extension.

### Extension-initiated signed-helper scan

The actual extension invoked a second, disposable MCP entry that launched
the previously authorized signed app through LaunchServices. The entry
passed one fixed window and the exact allowed fixture ID from a private
guest receipt. It returned one examined event, one detached event with an
original occurrence date, zero wrong-calendar candidates, and no cap in
137 ms. The helper's saved counter output matched the extension result.

At 20:23:39 CET, the TCC log identified the signed bundle as the accessing
identity and `calaccessd` as the requesting process. This demonstrates a
read-capable setup from the installed extension. The disposable launcher
captured one fixed response in a private temporary directory. The private
pipe and deadline experiments below inform the shipped launcher.

In a separate guest run, LaunchServices redirected the same signed helper's
output to a FIFO inside a private directory. Metadata-only discovery
returned the exact allowed and replacement fixtures once each and omitted
the stale control ID. Comparing those IDs with the operator's fixture
receipt required no event read. The exact-source scan sent the expected
detached occurrence counts through the same kind of pipe. These results
establish a private pipe option for the packaged helper. Child lifetime
and daemon cancellation remain open.

The local allowed ID resolved in fresh helper processes. Apple documents
that a full sync can invalidate this local identifier. If exact lookup no
longer resolves, the grant yields unavailable and the operator must select
and grant the current identity. The same-name replacement test exercised
that refusal. The guest used local calendars throughout.
[Apple EventKit calendar identifiers](https://developer.apple.com/documentation/eventkit/ekcalendar/calendaridentifier).

### Packaged-helper permission checks

The fresh write-only app returned `write-only` from its request and again
from a scan of the same synthetic window. The scan returned only the
authorization status. The same packaged scan, invoked through Codex CLI
0.177.1 from Terminal, returned `write-only` in 366 ms. The fresh app
intended for denial returned `full-access` and read the expected detached
occurrence. That first run did not exercise denial.

The previously authorized second app also read that occurrence on repeat.
An app-only Calendar reset failed while its bundle was under the temporary
directory. A verified copy under the guest's `~/Applications` returned
`full-access` for the same signed identity. With that placement,
`tccutil reset Calendar` succeeded for that bundle only. The identical
scan then returned `not-determined` without scan counters. After removing
the staged copy, the real Codex CLI invoked the helper from its original
location and also returned only `not-determined` in 266 ms. The successful
targeted reset establishes grant removal. The explicit denial scenario
was then exercised separately in System Settings.

The installed VS Code extension repeated both packaged scans. It returned
only `write-only` in 347 ms and `not-determined` after the app-only reset
in 273 ms. The two helpers' private output matched the extension results.

A second independent app identity began at `not-determined`. Its foreground
`request-read` again returned `full-access`, and the follow-up scan read
the expected fixture. A signed copy of that test app was then staged
under the guest's `~/Applications` for the operator to set Calendar access
to None. The staged app still reported `full-access` on the follow-up
status check. After Calendar access was turned off in System Settings,
the same signed app returned `denied` for its status and for the exact
fixture scan, with no scan counts. The real Codex CLI repeated the
packaged scan and returned only `denied` in 258 ms. The real VS Code
extension returned only `denied` in 366 ms. Its private output matched.
The specific denial test setting was cleared and the staged app removed
from the guest's Applications folder.

LaunchServices emitted a wait warning during the permission sequence.
Each helper produced a complete result in its dedicated output file.
The `open -W` exit status alone is insufficient lifecycle evidence for
the shipped launcher.

### Packaged-helper process lifetime

A no-data lifecycle probe tested `NSWorkspace.openApplication` with
fresh-instance launch enabled and application substitution disabled. The
command-line-style test bundle wrote its readiness marker but failed the
launcher check. With the AppKit application lifecycle, two instances
reported ready and provided distinct handles. Forcing the first to stop
left the second running. Stopping the second by its own handle succeeded,
and both handles reported termination. This test covers termination after
the launcher gets a handle.
[Apple NSWorkspace launch API](https://developer.apple.com/documentation/appkit/nsworkspace/openapplication%28at%3Aconfiguration%3Acompletionhandler%3A%29).

A second experiment used a private, single-use pipe to admit work only
after a verified app launch and before the monotonic deadline. A timely
no-data helper received the token. An 800 ms startup delay against a
200 ms deadline caused the launcher to close the pipe. The late helper
started but received no token and did no work.

The same guard then wrapped the signed EventKit probe. Under a normal
launch the probe returned the expected single detached occurrence for
the allowed fixture. Against the 200 ms startup deadline, the delayed
signed helper refused work before invoking the EventKit probe. In a
separate run the launcher paused that exact signed helper at the work
handoff, then stopped it by its application handle after the deadline
and verified that it emitted no response. These are probe settings.
The measurements cover helper work and response suppression. They leave
cancellation inside the EventKit daemon unmeasured.

The signed bundle, exact source lookup, occurrence tuple, finite expanded
predicate, and callback limit establish a scoped Calendar design for the
next slice. Shipped operations have their own integration and workload
checks. The disposable entries and dedicated app grants were cleared after
the replay. The synthetic sources remain available for the native slices.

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
   calendar /absolute/path/to/utm-attestation /absolute/path/to/CalendarProbe scan-window CALENDAR_ID START_EPOCH END_EPOCH QUERY_ZONE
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

### Standalone permission checks

Use the built helper from the previous section. Create a distinct app
bundle ID and display name for each permission scenario so decisions from
other runs cannot affect the result. The app launches only inside the
synthetic-only guest.

```sh
label="Limitaris Probe Write Only"
bundle_id=org.limitaris.disposable-calendar-probe.write-only
app="$out/$label.app"
mkdir -p "$app/Contents/MacOS"
cp "$out/CalendarProbe" "$app/Contents/MacOS/"
info="$app/Contents/Info.plist"
cp scripts/native/CalendarProbe-Info.plist "$info"
plutil -replace CFBundleIdentifier -string "$bundle_id" "$info"
plutil -replace CFBundleName -string "$label" "$info"
plutil -insert CFBundleDisplayName -string "$label" "$info"
plutil -insert CFBundleExecutable -string CalendarProbe "$info"
plutil -insert CFBundlePackageType -string APPL "$info"
plutil -insert LSUIElement -bool YES "$info"
cat > "$out/calendar-entitlements.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
  <key>com.apple.security.personal-information.calendars</key><true/>
</dict></plist>
PLIST
codesign --force --sign - --entitlements "$out/calendar-entitlements.plist" "$app"
codesign --verify --strict "$app"
```

| Scenario | Operator action | Expected next scan |
| --- | --- | --- |
| Absent | Start with a fresh app identity and scan first | `not-determined` |
| Denied | Use `request-read` and decline the prompt for that identity | `denied` |
| Write-only | Use `request-write-only` and allow only the requested access | `write-only` |
| Revoked | First confirm a scoped read. Remove this app's Calendar access in System Settings and relaunch the same app | Permission status only, with no scan counts |

Use LaunchServices from the interactive guest login and save the fixed
output to a private location. Pass only the exact synthetic calendar ID.
The example assumes the signed bundle's executable is `CalendarProbe`.

```sh
open -n -W -a "$app" --stdout "$out/scan.out" --stderr "$out/scan.err" \
  --args limitaris-utm-synthetic-only scan "$fixture_id" 1774872900 1774874700
```

For the request, use separate output paths and replace `scan` and its
arguments with `request-read` or `request-write-only`. The app needs the
Calendar entitlement and the usage-description strings in the checked-in
plist. Standalone app results supplement the actual Codex launch checks.
[Apple Calendar permissions](https://developer.apple.com/documentation/eventkit/accessing-the-event-store).

### Fixed replay windows

For the [imported replay fixtures](t12-vm-replay.md#prepare-the-guest), use
a guest set to UTC and record the time zone used at import. Pass the epoch
pairs below to `scan`. In full-access scans the expected `wrong_calendar`
count is zero and `capped` is false. Use the private exact fixture IDs;
run the control scan deliberately against the control calendar, not as a
fallback for an unsuccessful allowed scan.

| Calendar and window (UTC) | Start epoch | End epoch | Expected examined / all-day / detached |
| --- | ---: | ---: | --- |
| Allowed, March 22 12:15–12:45 (first occurrence) | 1774181700 | 1774183500 | 1 / 0 / 0 |
| Allowed, March 29 12:15–12:45 (original slot) | 1774786500 | 1774788300 | 1 / 1 / 0 |
| Allowed, March 30 12:15–12:45 (effective slot) | 1774872900 | 1774874700 | 1 / 0 / 1 |
| Same-named control, March 30 12:15–12:45 (effective slot) | 1774872900 | 1774874700 | 1 / 0 / 0 |

These are expected observations, not native results. The March 29 scan is
not expected to be empty: it overlaps the all-day fixture. Test the final
date mapping separately: March 29 in `Europe/Prague` spans 1774738800
through (not including) 1774821600, a 23-hour interval. The date-only
fixture must still be March 29 in that query zone. An epoch-only count
cannot establish that mapping or prove exact occurrence dereference.

### Zone-boundary replay

With the earlier Terminal-seeded fixtures and the guest in
`Europe/Prague`, run `scan-window` on the exact allowed calendar.
The report should show `wrong_calendar: 0` and `capped: false`, with
`examined` at least as large as `matched`.

| UTC window | Start epoch | End epoch | Query zone | Expected matched / all-day |
| --- | ---: | ---: | --- | --- |
| March 29 22:30–23:00 | 1774823400 | 1774825200 | `UTC` | 1 / 1 |
| March 29 01:45–02:15 | 1774748700 | 1774750500 | `America/Los_Angeles` | 1 / 0 |

The first window overlaps March 29 in UTC after March 29 in Prague has
ended. The second overlaps the timed fixture that spans Prague's DST
transition. Los Angeles is still on March 28, so scanning only the
corresponding native day would miss the timed event.
