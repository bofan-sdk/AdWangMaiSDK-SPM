import AppKit
import Foundation

@MainActor
final class ConfigurationLifecycle: NSObject, NSApplicationDelegate {
    static let shared = ConfigurationLifecycle()
    private var ownerPID: pid_t = 0
    private var timer: Timer?

    func start() -> Bool {
        stop()
        ownerPID = getppid()
        guard ownerPID > 1 else { return false }
        let timer = Timer(timeInterval: 0.25, target: self, selector: #selector(checkOwner(_:)), userInfo: nil, repeats: true)
        self.timer = timer
        RunLoop.main.add(timer, forMode: .common)
        RunLoop.main.add(timer, forMode: .modalPanel)
        return true
    }

    func stop() {
        timer?.invalidate()
        timer = nil
    }

    @objc private func checkOwner(_ timer: Timer) {
        if getppid() != ownerPID {
            stop()
            exit(130)
        }
    }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        stop()
        exit(130)
    }
}
