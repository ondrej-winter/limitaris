import AppKit
import Darwin
import EventKit
import Foundation

private enum Command: String { case lookup, discover }

private struct Metadata: Encodable {
    let id: String
    let name: String
    let account: String
    let color: [CGFloat]?
}

private struct Reply: Encodable {
    let status: String
    var id: String? = nil
    var name: String? = nil
    var calendars: [Metadata]? = nil
}

@MainActor
private final class Worker: NSObject, NSApplicationDelegate {
    let action: () async -> Void

    init(_ action: @escaping () async -> Void) {
        self.action = action
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        Task { @MainActor in
            await action()
            NSApp.terminate(nil)
        }
    }
}

@MainActor
private final class Launch {
    var app: NSRunningApplication?
    var failed = false
    var active = true
}

@main
@MainActor
struct CalendarHelper {
    private static let unavailable = Reply(status: "unavailable")

    static func main() async {
        let args = Array(CommandLine.arguments.dropFirst())
        switch args {
        case ["authorize"]:
            runApp {
                let status = EKEventStore.authorizationStatus(for: .event)
                if status == .notDetermined || status == .writeOnly {
                    let store = EKEventStore()
                    _ = try? await store.requestFullAccessToEvents()
                }
                emit(Reply(status: hasReadAccess ? "ok" : "permission"))
            }
        case ["lookup"]:
            let deadline = ContinuousClock.now.advanced(by: .seconds(2))
            guard fcntl(STDIN_FILENO, F_SETFL, O_NONBLOCK) != -1,
                  let key = await CalendarPipes.receive(STDIN_FILENO, limit: 257, by: deadline)
            else { return emit(unavailable) }
            await supervise(.lookup, key: key, deadline: deadline, watchCaller: true)
        default:
            if args.count == 2, args[0] == "discover" {
                await supervise(.discover, key: Data(args[1].utf8),
                                deadline: ContinuousClock.now.advanced(by: .seconds(2)),
                                watchCaller: false)
            } else if args.count == 3, args[0] == "worker", let command = Command(rawValue: args[1]) {
                runApp { await lookupInApp(command, directory: URL(fileURLWithPath: args[2])) }
            } else {
                emit(unavailable)
            }
        }
    }

    private static func runApp(_ action: @escaping () async -> Void) {
        let app = NSApplication.shared
        let worker = Worker(action)
        app.delegate = worker
        withExtendedLifetime(worker) { app.run() }
    }

    private static func supervise(
        _ command: Command, key: Data, deadline: ContinuousClock.Instant, watchCaller: Bool
    ) async {
        guard !key.isEmpty, key.count < CalendarPipes.requestLimit,
              !key.contains(10), Bundle.main.bundleURL.pathExtension == "app" else {
            return emit(unavailable)
        }
        let directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        do {
            try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: false,
                                                    attributes: [.posixPermissions: 0o700])
        } catch { return emit(unavailable) }
        defer { try? FileManager.default.removeItem(at: directory) }
        let request = directory.appendingPathComponent("request")
        let response = directory.appendingPathComponent("response")
        guard mkfifo(request.path, 0o600) == 0, mkfifo(response.path, 0o600) == 0,
              let input = CalendarPipes.openPipe(request, O_RDWR) else { return emit(unavailable) }
        defer { close(input) }
        guard let output = CalendarPipes.openPipe(response, O_RDWR) else { return emit(unavailable) }
        defer { close(output) }

        let launch = start(command, in: directory)
        defer {
            launch.active = false
            if let app = launch.app, !app.isTerminated { _ = app.forceTerminate() }
        }
        while launch.app == nil, !launch.failed, ContinuousClock.now < deadline,
              !watchCaller || !CalendarPipes.callerClosed() {
            try? await Task.sleep(for: .milliseconds(10))
        }
        guard let app = launch.app, !app.isTerminated, !watchCaller || !CalendarPipes.callerClosed(),
              await CalendarPipes.send(key + Data([10]), to: input, by: deadline),
              let frame = await CalendarPipes.receive(output, limit: CalendarPipes.replyLimit,
                                                     by: deadline, watchCaller: watchCaller),
              !watchCaller || !CalendarPipes.callerClosed() else { return emit(unavailable) }
        FileHandle.standardOutput.write(frame + Data([10]))
    }

    private static func start(_ command: Command, in directory: URL) -> Launch {
        let launch = Launch()
        let bundle = Bundle.main.bundleURL.resolvingSymlinksInPath()
        Task { @MainActor in
            let options = NSWorkspace.OpenConfiguration()
            options.createsNewApplicationInstance = true
            options.allowsRunningApplicationSubstitution = false
            options.activates = false
            options.addsToRecentItems = false
            options.promptsUserIfNeeded = false
            options.arguments = ["worker", command.rawValue, directory.path]
            guard let app = try? await NSWorkspace.shared.openApplication(at: bundle, configuration: options),
                  app.bundleURL?.resolvingSymlinksInPath() == bundle else {
                launch.failed = true
                return
            }
            if launch.active { launch.app = app }
            else if !app.isTerminated { _ = app.forceTerminate() }
        }
        return launch
    }

    private static func lookupInApp(_ command: Command, directory: URL) async {
        let deadline = ContinuousClock.now.advanced(by: .seconds(2))
        guard let input = CalendarPipes.openPipe(directory.appendingPathComponent("request"), O_RDONLY) else { return }
        defer { close(input) }
        guard let key = await CalendarPipes.receive(input, limit: CalendarPipes.requestLimit, by: deadline),
              let text = String(data: key, encoding: .utf8),
              let output = CalendarPipes.openPipe(directory.appendingPathComponent("response"), O_WRONLY)
        else { return }
        defer { close(output) }
        _ = await CalendarPipes.send(frame(perform(command, key: text)), to: output, by: deadline)
    }

    private static var hasReadAccess: Bool { EKEventStore.authorizationStatus(for: .event) == .fullAccess }

    private static func perform(_ command: Command, key: String) -> Reply {
        guard hasReadAccess else { return Reply(status: "permission") }
        let store = EKEventStore()
        let reply: Reply
        switch command {
        case .lookup:
            guard let calendar = store.calendar(withIdentifier: key),
                  calendar.calendarIdentifier == key, calendar.title.utf8.count <= 4096 else {
                return hasReadAccess ? unavailable : Reply(status: "permission")
            }
            reply = Reply(status: "ok", id: calendar.calendarIdentifier, name: calendar.title)
        case .discover:
            let matches = store.calendars(for: .event).lazy.filter { $0.title == key }.prefix(33)
            let rows = Array(matches.map { calendar in
                Metadata(id: calendar.calendarIdentifier, name: calendar.title,
                         account: calendar.source.title, color: calendar.cgColor.components)
            })
            guard rows.count <= 32 else { return unavailable }
            reply = Reply(status: "ok", calendars: rows)
        }
        return hasReadAccess ? reply : Reply(status: "permission")
    }

    private static func frame(_ reply: Reply) -> Data {
        if let data = try? JSONEncoder().encode(reply), data.count < CalendarPipes.replyLimit {
            return data + Data([10])
        }
        return Data("{\"status\":\"unavailable\"}\n".utf8)
    }

    private static func emit(_ reply: Reply) {
        FileHandle.standardOutput.write(frame(reply))
    }
}
