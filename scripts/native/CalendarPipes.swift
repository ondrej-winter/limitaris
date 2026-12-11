import Darwin
import Foundation

enum CalendarPipes {
    static let requestLimit = 1024
    static let replyLimit = 32 * 1024

    static func openPipe(_ url: URL, _ mode: Int32) -> Int32? {
        let fd = open(url.path, mode | O_NONBLOCK | O_CLOEXEC | O_NOFOLLOW)
        guard fd >= 0 else { return nil }
        var attributes = stat()
        guard fstat(fd, &attributes) == 0,
              attributes.st_mode & S_IFMT == S_IFIFO,
              attributes.st_mode & 0o777 == 0o600,
              attributes.st_uid == geteuid() else {
            close(fd)
            return nil
        }
        return fd
    }

    static func callerClosed() -> Bool {
        var caller = pollfd(fd: STDIN_FILENO, events: 0, revents: 0)
        return poll(&caller, 1, 0) > 0 && caller.revents != 0
    }

    static func receive(
        _ fd: Int32, limit: Int, by deadline: ContinuousClock.Instant, watchCaller: Bool = false
    ) async -> Data? {
        var frame = Data()
        var buffer = [UInt8](repeating: 0, count: 4096)
        while ContinuousClock.now < deadline, !watchCaller || !callerClosed() {
            let count = read(fd, &buffer, min(buffer.count, limit + 1 - frame.count))
            if count > 0 {
                frame.append(contentsOf: buffer.prefix(count))
                if frame.count > limit { return nil }
                if frame.last == 10 { return frame.dropLast() }
            } else {
                guard count == -1, errno == EAGAIN || errno == EINTR else { return nil }
                try? await Task.sleep(for: .milliseconds(10))
            }
        }
        return nil
    }

    static func send(_ frame: Data, to fd: Int32, by deadline: ContinuousClock.Instant) async -> Bool {
        var offset = 0
        while offset < frame.count, ContinuousClock.now < deadline {
            let count = frame.withUnsafeBytes { bytes in
                write(fd, bytes.baseAddress?.advanced(by: offset), frame.count - offset)
            }
            if count > 0 {
                offset += count
            } else {
                guard count == -1, errno == EAGAIN || errno == EINTR else { return false }
                try? await Task.sleep(for: .milliseconds(10))
            }
        }
        return offset == frame.count
    }
}
