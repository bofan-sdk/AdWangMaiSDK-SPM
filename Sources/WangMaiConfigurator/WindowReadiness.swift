import AppKit

@MainActor
final class WindowReadiness: NSObject {
    private let window: NSWindow
    private let file: URL
    private let token: Data
    private var timer: Timer?

    init?(window: NSWindow) {
        let arguments = CommandLine.arguments
        guard let fileIndex = arguments.firstIndex(of: "--ready-file"), fileIndex + 1 < arguments.count,
              let tokenIndex = arguments.firstIndex(of: "--ready-token"), tokenIndex + 1 < arguments.count else { return nil }
        let path = arguments[fileIndex + 1]
        guard (path as NSString).isAbsolutePath, !arguments[tokenIndex + 1].isEmpty else { return nil }
        let file = URL(fileURLWithPath: path)
        let token = Data(arguments[tokenIndex + 1].utf8)
        guard (try? Data(contentsOf: file)) != token else { return nil }
        self.window = window
        self.file = file
        self.token = token
        super.init()
        let timer = Timer(timeInterval: 0.05, target: self, selector: #selector(checkWindow), userInfo: nil, repeats: true)
        self.timer = timer
        RunLoop.main.add(timer, forMode: .common)
        RunLoop.main.add(timer, forMode: .modalPanel)
    }

    @objc private func checkWindow() {
        guard window.isVisible, window.isOnActiveSpace, window.occlusionState.contains(.visible),
              window.windowNumber > 0 else { return }
        stop()
        do {
            try token.write(to: file, options: .atomic)
        } catch {
            FileHandle.standardError.write(Data(("无法报告配置窗口已显示：" + error.localizedDescription + "\n").utf8))
        }
    }

    func stop() {
        timer?.invalidate()
        timer = nil
    }
}
