#!/bin/sh
set -eu
umask 077

if test "$#" -ne 1; then
    printf '%s\n' 'usage: sh scripts/native/build_calendar_helper.sh OUTPUT_DIRECTORY' >&2
    exit 2
fi

sources=$(cd "$(dirname "$0")" && pwd -P)
destination=$(cd "$1" && pwd -P)
target="$destination/Limitaris Calendar.app"
if test -e "$target" || test -L "$target"; then
    printf '%s\n' 'Calendar helper destination already exists' >&2
    exit 1
fi

scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
publication=$(mktemp -d "$destination/.limitaris-build.XXXXXX")
trap 'rm -rf "$scratch" "$publication"' EXIT
app="$scratch/Limitaris Calendar.app"
mkdir -p "$app/Contents/MacOS"
cp "$sources/CalendarHelper-Info.plist" "$app/Contents/Info.plist"
cp "$sources/CalendarPipes.swift" "$sources/CalendarHelper.swift" "$scratch/"
cat > "$scratch/entitlements.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
    <key>com.apple.security.personal-information.calendars</key><true/>
</dict></plist>
PLIST

swiftc -O -parse-as-library -module-cache-path "$scratch/cache" \
    "$scratch/CalendarPipes.swift" "$scratch/CalendarHelper.swift" \
    -o "$app/Contents/MacOS/LimitarisCalendar"
codesign --force --sign - --entitlements "$scratch/entitlements.plist" "$app"
codesign --verify --strict "$app"
staged="$publication/Limitaris Calendar.app"
ditto --noextattr --norsrc "$app" "$staged"
codesign --verify --strict "$staged"
mv -n "$staged" "$destination/"
test ! -e "$staged"
