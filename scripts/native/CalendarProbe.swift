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
        case "discover", "scan":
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
        guard args.count == 5,
              let lower = Int64(args[3]), let upper = Int64(args[4]),
              lower >= 0, upper <= 4_102_444_800, upper > lower,
              Double(upper - lower) <= maxWindow else { return "invalid" }
        guard let calendar = store.calendar(withIdentifier: args[2]),
              calendar.calendarIdentifier == args[2],
              calendar.title == fixtureTitle else { return "scope-unavailable" }
        let start = Date(timeIntervalSince1970: Double(lower))
        let end = Date(timeIntervalSince1970: Double(upper))
        let predicate = store.predicateForEvents(withStart: start, end: end, calendars: [calendar])
        var examined = 0
        var allDay = 0
        var detached = 0
        var occurrenceDate = 0
        var wrongCalendar = 0
        var capped = false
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
            if event.isAllDay { allDay += 1 }
            if event.isDetached { detached += 1 }
            if event.occurrenceDate != nil { occurrenceDate += 1 }
        }
        guard EKEventStore.authorizationStatus(for: .event) == .fullAccess else {
            return statusReport(EKEventStore.authorizationStatus(for: .event))
        }
        return "ok:\(examined):\(allDay):\(detached):\(occurrenceDate):\(wrongCalendar):\(capped ? 1 : 0)"
    }
}
