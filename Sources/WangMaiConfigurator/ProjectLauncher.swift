import AppKit
import Foundation

private struct ProjectLaunch: Decodable {
    let schema: Int
    let package: String
    let project: String
    let target: String?
    let workspace: String?
}

@MainActor
private final class ProjectProcessSession: NSObject {
    let input = Pipe()
    private let process: Process
    private var timer: Timer?
    private var inputClosed = false
    private var closed = false
    private(set) var requestedQuit = false

    init(process: Process) { self.process = process }

    func requestQuit() -> NSApplication.TerminateReply {
        requestedQuit = true
        if !inputClosed {
            input.fileHandleForWriting.closeFile()
            inputClosed = true
        }
        // 会话持有退出意图；先继续接收后端终态，再由 main 带真实结果退出。
        return .terminateCancel
    }

    func wait() {
        let timer = Timer(timeInterval: 0.05, target: self, selector: #selector(checkProcess(_:)), userInfo: nil, repeats: true)
        self.timer = timer
        RunLoop.main.add(timer, forMode: .common)
        NSApp.run()
        timer.invalidate()
        self.timer = nil
        process.waitUntilExit()
    }

    @objc private func checkProcess(_ timer: Timer) {
        guard !process.isRunning else { return }
        timer.invalidate()
        NSApp.stop(nil)
        if let event = NSEvent.otherEvent(with: .applicationDefined, location: .zero, modifierFlags: [], timestamp: 0,
                                         windowNumber: 0, context: nil, subtype: 0, data1: 0, data2: 0) {
            NSApp.postEvent(event, atStart: true)
        }
    }

    func close() {
        if closed { return }
        closed = true
        timer?.invalidate()
        timer = nil
        input.fileHandleForReading.closeFile()
        if !inputClosed { input.fileHandleForWriting.closeFile(); inputClosed = true }
    }
}

func isProjectApplication() -> Bool {
    !CommandLine.arguments.contains("--selection-ui") &&
    !CommandLine.arguments.contains("--validate-layout") &&
    Bundle.main.url(forResource: "WangMaiLaunch", withExtension: "json") != nil
}

@MainActor
func showProjectResult(_ text: String, succeeded: Bool) throws {
    _ = NSApplication.shared
    try prepareApplication()
    let alert = NSAlert()
    alert.messageText = succeeded ? "配置完成" : "配置未完成"
    alert.informativeText = String(text.suffix(1500))
    alert.alertStyle = succeeded ? .informational : .critical
    alert.addButton(withTitle: "好")
    alert.buttons[0].target = NSApp
    alert.buttons[0].action = #selector(NSApplication.terminate(_:))
    let window = alert.window
    window.collectionBehavior.insert(.moveToActiveSpace)
    window.center()
    window.makeKeyAndOrderFront(nil)
    NSApp.activate(ignoringOtherApps: true)
    window.orderFrontRegardless()
    NSApp.run()
}

@MainActor
func runProjectApplication() throws -> Int32 {
    guard let resources = Bundle.main.resourceURL,
          let executable = Bundle.main.executableURL else {
        throw NSError(domain: "WangMai", code: 20, userInfo: [NSLocalizedDescriptionKey: "配置器应用包不完整，请重新运行 ConfigureWangMai 菜单。"])
    }
    let launch = try JSONDecoder().decode(ProjectLaunch.self, from: Data(contentsOf: resources.appendingPathComponent("WangMaiLaunch.json")))
    guard launch.schema == 1, (launch.package as NSString).isAbsolutePath,
          (launch.project as NSString).isAbsolutePath,
          launch.workspace == nil || (launch.workspace! as NSString).isAbsolutePath else {
        throw NSError(domain: "WangMai", code: 21, userInfo: [NSLocalizedDescriptionKey: "配置器工程信息无效，请重新运行 ConfigureWangMai 菜单。"])
    }
    let expectedContainer = URL(fileURLWithPath: launch.project).deletingLastPathComponent()
        .appendingPathComponent("WangMaiIntegration/Configurators").standardizedFileURL.resolvingSymlinksInPath()
    let actualContainer = Bundle.main.bundleURL.deletingLastPathComponent().deletingLastPathComponent()
        .standardizedFileURL.resolvingSymlinksInPath()
    guard actualContainer == expectedContainer else {
        throw NSError(domain: "WangMai", code: 23, userInfo: [NSLocalizedDescriptionKey: "配置器或工程的位置已变化。请在当前工程重新运行 ConfigureWangMai 菜单，使用新生成的配置器。"])
    }
    _ = NSApplication.shared
    try prepareApplication()
    let process = Process()
    process.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
    var arguments = ["-B", resources.appendingPathComponent("Tools/wangmai.py").path,
                     "configure", "--package", launch.package, "--project", launch.project,
                     "--gui", "--ui-tool", executable.path, "--cancel-on-stdin-close",
                     "--parent-pid", String(ProcessInfo.processInfo.processIdentifier)]
    if let target = launch.target { arguments += ["--target", target] }
    if let workspace = launch.workspace { arguments += ["--workspace", workspace] }
    process.arguments = arguments
    let session = ProjectProcessSession(process: process)
    process.standardInput = session.input
    defer { ConfigurationLifecycle.shared.terminationRequest = nil; session.close() }
    let temporary = FileManager.default.temporaryDirectory.appendingPathComponent("wangmai-app-" + UUID().uuidString)
    try FileManager.default.createDirectory(at: temporary, withIntermediateDirectories: false,
                                            attributes: [.posixPermissions: 0o700])
    defer { try? FileManager.default.removeItem(at: temporary) }
    let log = temporary.appendingPathComponent("result.log")
    guard FileManager.default.createFile(atPath: log.path, contents: Data(), attributes: [.posixPermissions: 0o600]),
          let output = FileHandle(forWritingAtPath: log.path) else {
        throw NSError(domain: "WangMai", code: 22, userInfo: [NSLocalizedDescriptionKey: "无法创建配置结果日志。"])
    }
    var outputClosed = false
    defer { if !outputClosed { output.closeFile() } }
    process.standardOutput = output
    process.standardError = output
    try process.run()
    ConfigurationLifecycle.shared.terminationRequest = { session.requestQuit() }
    session.wait()
    let status: Int32 = process.terminationStatus == 0 ? 0 : (process.terminationStatus == 130 ? 130 : 1)
    ConfigurationLifecycle.shared.finish(with: status)
    session.close()
    let collected = (try? Data(contentsOf: log)) ?? Data()
    output.closeFile()
    outputClosed = true
    try? FileManager.default.removeItem(at: temporary)
    if status == 130 || session.requestedQuit { return status }
    let message = String(decoding: collected.suffix(64 * 1024), as: UTF8.self)
    do {
        try showProjectResult(message.isEmpty ? "配置结果：\(status == 0 ? "成功" : "失败")。" : message,
                              succeeded: status == 0)
    } catch {
        FileHandle.standardError.write(Data(("无法展示配置结果：" + error.localizedDescription + "\n").utf8))
    }
    return status
}
