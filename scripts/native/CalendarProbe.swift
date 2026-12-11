import EventKit
import Foundation

@main
struct CalendarProbe {
    static let attestation = "limitaris-utm-synthetic-only"
    static let fixtureTitle = "Limitaris-Probe"
    static let callbackLimit = 32
    static let maxWindow: TimeInterval = 31 * 86400

    static func main() async {
        let args = Array(CommandLine.arguments.dropFirst())
        guard args.count >= 2, args[0] == attestation else {
            print("invalid")
            return
        }
        let status = EKEventStore.authorizationStatus(for: .event)
        let command = args[1]
        switch command {
        case "status":
            print(statusReport(status))
        case "request-read", "request-write-only":
            guard args.count == 2, status == .notDetermined else {
                print(statusReport(status))
                return
            }
            do {
                let store = EKEventStore()
                if command == "request-read" {
                    _ = try await store.requestFullAccessToEvents()
                } else {
                    _ = try await store.requestWriteOnlyAccessToEvents()
                }
                print(statusReport(EKEventStore.authorizationStatus(for: .event)))
            } catch {
                print("failed")
            }
        case "discover", "scan", "scan-window":
            // Do not call getters under write-only permission: those can prompt for full access.
            guard status == .fullAccess else {
                print(statusReport(status))
                return
            }
            let store = EKEventStore()
            if command == "discover" {
                // Private operator terminal only; this command is not exposed over MCP.
                for calendar in store.calendars(for: .event) where calendar.title == fixtureTitle {
                    print(calendar.calendarIdentifier)
                }
                return
            }
            print(scan(store, args))
        default:
            print("invalid")
        }
    }

    static func statusReport(_ status: EKAuthorizationStatus) -> String {
        switch status {
        case .fullAccess: "status:full-access"
        case .writeOnly: "status:write-only"
        case .notDetermined: "status:not-determined"
        case .denied: "status:denied"
        case .restricted: "status:restricted"
        @unknown default: "status:unknown"
        }
    }

    static func scan(_ store: EKEventStore, _ args: [String]) -> String {
        let exactWindow = args[1] == "scan-window"
        guard args.count == (exactWindow ? 6 : 5),
              let lower = Int64(args[3]), let upper = Int64(args[4]),
              lower >= 0, upper <= 4_102_444_800, upper > lower,
              Double(upper - lower) <= maxWindow else { return "invalid" }
        let start = Date(timeIntervalSince1970: Double(lower))
        let end = Date(timeIntervalSince1970: Double(upper))
        var predicateStart = start
        var predicateEnd = end
        var window: ProbeWindow?
        if exactWindow {
            guard let zone = TimeZone(identifier: args[5]) else { return "invalid" }
            let projected = ProbeWindow(start: start, end: end, queryZone: zone, nativeZone: .current)
            guard let bounds = projected.predicateBounds else { return "invalid" }
            (predicateStart, predicateEnd) = bounds
            window = projected
        }
        guard let calendar = store.calendar(withIdentifier: args[2]),
              calendar.calendarIdentifier == args[2],
              calendar.title == fixtureTitle else { return "scope-unavailable" }
        let predicate = store.predicateForEvents(
            withStart: predicateStart, end: predicateEnd, calendars: [calendar])
        var examined = 0
        var matched = 0
        var allDay = 0
        var detached = 0
        var occurrenceDate = 0
        var wrongCalendar = 0
        var capped = false
        var invalidTiming = false
        store.enumerateEvents(matching: predicate) { event, stop in
            if examined == callbackLimit {
                capped = true
                stop.pointee = true
                return
            }
            examined += 1
            guard event.calendar.calendarIdentifier == args[2] else {
                wrongCalendar += 1
                return
            }
            if let window {
                guard let overlaps = window.matches(
                    start: event.startDate, end: event.endDate,
                    allDay: event.isAllDay, nativeEventZone: event.timeZone
                ) else {
                    invalidTiming = true
                    stop.pointee = true
                    return
                }
                guard overlaps else { return }
            }
            matched += 1
            if event.isAllDay { allDay += 1 }
            if event.isDetached { detached += 1 }
            if event.occurrenceDate != nil { occurrenceDate += 1 }
        }
        let status = EKEventStore.authorizationStatus(for: .event)
        guard status == .fullAccess else { return statusReport(status) }
        guard !invalidTiming else { return "failed" }
        let counts = "ok:\(examined):\(allDay):\(detached):\(occurrenceDate):\(wrongCalendar):\(capped ? 1 : 0)"
        return exactWindow ? counts + ":\(matched)" : counts
    }
}

struct ProbeWindow {
    let start: Date
    let end: Date
    private let query: Calendar
    private let native: Calendar

    init(start: Date, end: Date, queryZone: TimeZone, nativeZone: TimeZone) {
        self.start = start
        self.end = end
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = queryZone
        query = calendar
        calendar.timeZone = nativeZone
        native = calendar
    }

    var predicateBounds: (Date, Date)? {
        guard let lastDay = query.dateInterval(of: .day, for: end),
              let civilStart = Self.transferDay(start, from: query, to: native),
              let civilEnd = Self.transferDay(
                end == lastDay.start ? end : lastDay.end, from: query, to: native
              ) else { return nil }
        // Include timed candidates at the lower edge and the same civil dates in the native zone.
        let lower = min(start, civilStart).addingTimeInterval(-1)
        let upper = max(end, civilEnd)
        guard upper.timeIntervalSince(lower) <= 35 * 86400 else { return nil }
        return (lower, upper)
    }

    func matches(start eventStart: Date, end eventEnd: Date, allDay: Bool, nativeEventZone: TimeZone?) -> Bool? {
        if !allDay {
            guard eventEnd >= eventStart else { return nil }
            if eventEnd == eventStart { return eventStart >= start && eventStart < end }
            return eventStart < end && eventEnd > start
        }
        guard nativeEventZone == nil, native.startOfDay(for: eventStart) == eventStart else { return nil }
        // The local fixtures end at 23:59:59. Accept an exclusive day boundary as well.
        let nextSecond = eventEnd.addingTimeInterval(1)
        let exclusiveEnd = native.startOfDay(for: eventEnd) == eventEnd ? eventEnd : nextSecond
        guard native.startOfDay(for: exclusiveEnd) == exclusiveEnd,
              let projectedStart = Self.transferDay(eventStart, from: native, to: query),
              let projectedEnd = Self.transferDay(exclusiveEnd, from: native, to: query),
              projectedStart < projectedEnd else { return nil }
        return projectedStart < end && projectedEnd > start
    }

    private static func transferDay(_ date: Date, from source: Calendar, to target: Calendar) -> Date? {
        let fields: Set<Calendar.Component> = [.year, .month, .day]
        let day = source.dateComponents(fields, from: date)
        guard let projected = target.date(from: day), target.dateComponents(fields, from: projected) == day else {
            return nil
        }
        return target.startOfDay(for: projected)
    }
}
