-- Disposable fixture probe only. No production mailbox identity is inferred.
on run argv
    if (count of argv) is not 2 then return "invalid"
    if item 1 of argv is not "limitaris-utm-synthetic-only" then return "invalid"
    set accountKey to item 2 of argv
    if accountKey is "" then return "invalid"
    set examined to 0
    set matchesFound to 0
    set unavailableCount to 0
    set readStable to 1
    set flagStable to 1

    try
        with timeout of 5 seconds
            tell application "/System/Applications/Mail.app"
                set fixtureAccounts to every account whose id is accountKey
                if (count of fixtureAccounts) is not 1 then return "scope-unavailable"
                set fixtureAccount to item 1 of fixtureAccounts
                set fixtureBoxes to every mailbox of fixtureAccount whose name is "Limitaris-Probe"
                if (count of fixtureBoxes) is not 1 then return "scope-unavailable"
                set fixtureBox to item 1 of fixtureBoxes
                set total to count of messages of fixtureBox
                if total > 16 then return "fixture-limit"

                repeat with messageIndex from 1 to total
                    set locator to id of message messageIndex of fixtureBox
                    if message size of («class mssg» id locator of fixtureBox) > 65536 then return "fixture-limit"
                    set wasRead to read status of («class mssg» id locator of fixtureBox)
                    set wasFlagged to flagged status of («class mssg» id locator of fixtureBox)
                    set examined to examined + 1
                    -- Raw class code avoids confusion with Mail's “message id” property.
                    -- Keep the mailbox in the content request, not just the preceding lookup.
                    set fixtureText to content of («class mssg» id locator of fixtureBox)
                    if fixtureText is missing value then
                        set unavailableCount to unavailableCount + 1
                    else if fixtureText contains "limitaris-fixture-body-only" then
                        set matchesFound to matchesFound + 1
                    end if
                    if (read status of («class mssg» id locator of fixtureBox)) is not wasRead then set readStable to 0
                    if (flagged status of («class mssg» id locator of fixtureBox)) is not wasFlagged then set flagStable to 0
                end repeat
            end tell
        end timeout
    on error number errorNumber
        if errorNumber is -1743 then return "permission"
        if errorNumber is -1712 then return "timeout"
        return "failed"
    end try
    return "ok:" & examined & ":" & matchesFound & ":" & unavailableCount & ":" & readStable & ":" & flagStable
end run
