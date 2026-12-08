import AppKit
import Foundation

@MainActor
final class ChannelRow: NSObject {
    let id: String
    let checkbox: NSButton
    let mode = NSPopUpButton()
    let path = NSTextField()
    let browse = NSButton(title: "选择…", target: nil, action: nil)

    init(id: String, title: String, y: CGFloat, choice: [String: Any]) {
        self.id = id
        checkbox = NSButton(checkboxWithTitle: title, target: nil, action: nil)
        super.init()
        checkbox.frame = NSRect(x: 0, y: y, width: 158, height: 28)
        checkbox.state = choice.isEmpty ? .off : .on
        mode.frame = NSRect(x: 166, y: y, width: 188, height: 28)
        mode.addItems(withTitles: ["由旺脉提供 SDK", "复用宿主 SDK"])
        mode.selectItem(at: choice["mode"] as? String == "host" ? 1 : 0)
        path.frame = NSRect(x: 360, y: y, width: 266, height: 28)
        path.stringValue = choice["providerRoot"] as? String ?? ""
        path.placeholderString = "SDK 与资源所在目录"
        path.toolTip = "复用时选择已接入的厂商 SDK 完整目录；Sigmob 需同时包含 WindSDK、WindFoundation 和资源。"
        browse.frame = NSRect(x: 634, y: y, width: 62, height: 28)
        for control in [checkbox, mode] as [NSControl] {
            control.target = self
            control.action = #selector(update)
        }
        browse.target = self
        browse.action = #selector(chooseDirectory)
        update()
    }

    var controls: [NSView] { [checkbox, mode, path, browse] }

    @objc func update() {
        mode.isEnabled = checkbox.state == .on
        let host = checkbox.state == .on && mode.indexOfSelectedItem == 1
        path.isEnabled = host
        browse.isEnabled = host
    }

    @objc func chooseDirectory() {
        let panel = NSOpenPanel()
        panel.title = "选择厂商 SDK 与资源目录"
        panel.canChooseFiles = false
        panel.canChooseDirectories = true
        panel.allowsMultipleSelection = false
        panel.treatsFilePackagesAsDirectories = true
        if !path.stringValue.isEmpty {
            panel.directoryURL = URL(fileURLWithPath: path.stringValue)
        }
        if panel.runModal() == .OK, let url = panel.url {
            path.stringValue = url.path
        }
    }
}

@MainActor
func form(channels: [[String: Any]], selection: [String: Any]) -> (NSView, [ChannelRow]) {
    let view = NSView(frame: NSRect(x: 0, y: 0, width: 700, height: 200))
    for (title, x, width) in [("接入渠道", CGFloat(0), CGFloat(158)), ("厂商 SDK 提供方式", CGFloat(166), CGFloat(188)), ("宿主 SDK 与资源目录", CGFloat(360), CGFloat(336))] {
        let label = NSTextField(labelWithString: title)
        label.frame = NSRect(x: x, y: 174, width: width, height: 20)
        view.addSubview(label)
    }
    var rows: [ChannelRow] = []
    for (index, channel) in channels.enumerated() {
        guard let id = channel["id"] as? String, let name = channel["name"] as? String else { continue }
        let row = ChannelRow(id: id, title: name, y: 132 - CGFloat(index) * 48, choice: selection[id] as? [String: Any] ?? [:])
        for control in row.controls { view.addSubview(control) }
        rows.append(row)
    }
    return (view, rows)
}

@MainActor
func validateLayout() throws {
    let channels: [[String: Any]] = [["id": "funtee", "name": "Funtee"], ["id": "qm", "name": "趣盟"], ["id": "sigmob", "name": "Sigmob"]]
    let (view, rows) = form(channels: channels, selection: [:])
    guard rows.count == 3 else { throw NSError(domain: "WangMai", code: 1) }
    for (index, control) in view.subviews.enumerated() {
        guard view.bounds.contains(control.frame), control.frame.width > 0, control.frame.height > 0 else {
            throw NSError(domain: "WangMai", code: 2, userInfo: [NSLocalizedDescriptionKey: "控件越界"])
        }
        for other in view.subviews.dropFirst(index + 1) where control.frame.intersects(other.frame) {
            throw NSError(domain: "WangMai", code: 3, userInfo: [NSLocalizedDescriptionKey: "控件重叠"])
        }
    }
    print("{\"status\":\"passed\",\"rows\":3,\"width\":700,\"height\":200}")
}

@MainActor private var applicationPrepared = false

@MainActor
func prepareApplication() throws {
    if applicationPrepared { return }
    NSApp.delegate = ConfigurationLifecycle.shared
    if NSApp.activationPolicy() != .regular { _ = NSApp.setActivationPolicy(.regular) }
    guard NSApp.activationPolicy() == .regular else {
        throw NSError(domain: "WangMai", code: 6, userInfo: [NSLocalizedDescriptionKey: "当前进程没有创建窗口的权限。请从 Finder 双击菜单生成的“配置旺脉SDK.app”，不要在 Xcode 插件沙箱中直接运行选择窗口。"])
    }
    NSApp.finishLaunching()
    applicationPrepared = true
}

@MainActor
func present(_ alert: NSAlert) -> NSApplication.ModalResponse {
    let window = alert.window
    window.collectionBehavior.insert(.moveToActiveSpace)
    window.level = .modalPanel
    window.center()
    window.makeKeyAndOrderFront(nil)
    NSApp.activate(ignoringOtherApps: true)
    window.orderFrontRegardless()
    let readiness = WindowReadiness(window: window)
    defer { readiness?.stop() }
    return alert.runModal()
}

@MainActor
func run() throws -> Int32 {
    _ = NSApplication.shared
    if CommandLine.arguments.contains("--validate-layout") {
        try validateLayout()
        return 0
    }
    let data = FileHandle.standardInput.readDataToEndOfFile()
    guard let input = try JSONSerialization.jsonObject(with: data) as? [String: Any],
          input["schema"] as? Int == 1,
          let targets = input["targets"] as? [[String: Any]], !targets.isEmpty,
          let channels = input["channels"] as? [[String: Any]], channels.count == 3 else {
        throw NSError(domain: "WangMai", code: 4, userInfo: [NSLocalizedDescriptionKey: "选择器输入格式不兼容"])
    }
    guard ConfigurationLifecycle.shared.start() else { return 130 }
    defer { ConfigurationLifecycle.shared.stop() }
    try prepareApplication()
    var target = input["target"] as? String
    if target == nil && targets.count > 1 {
        let choose = NSAlert()
        choose.messageText = "选择 App Target"
        choose.informativeText = "本次只修改选中的 Target；其他 Target 的渠道选择会保留。"
        let popup = NSPopUpButton(frame: NSRect(x: 0, y: 0, width: 340, height: 30))
        popup.addItems(withTitles: targets.map { $0["name"] as? String ?? "" })
        choose.accessoryView = popup
        choose.addButton(withTitle: "继续")
        choose.addButton(withTitle: "取消")
        guard present(choose) == .alertFirstButtonReturn else { return 130 }
        target = targets[popup.indexOfSelectedItem]["id"] as? String
    }
    target = target ?? targets[0]["id"] as? String
    guard let targetID = target, let selected = targets.first(where: { $0["id"] as? String == targetID }) else {
        throw NSError(domain: "WangMai", code: 5, userInfo: [NSLocalizedDescriptionKey: "App Target 无效"])
    }
    let selections = input["selections"] as? [String: Any] ?? [:]
    let (view, rows) = form(channels: channels, selection: selections[targetID] as? [String: Any] ?? [:])
    let alert = NSAlert()
    alert.messageText = "配置旺脉 SDK"
    let project = input["projectPath"] as? String ?? input["project"] as? String ?? ""
    alert.informativeText = "工程：\(project)\n目标：\(selected["name"] as? String ?? targetID)　SDK：8.2.4\n勾选需要的渠道。宿主已有 SDK 时选择复用，并指定完整 SDK 与资源目录。"
    alert.accessoryView = view
    alert.addButton(withTitle: "检查并应用")
    alert.addButton(withTitle: "取消")
    alert.buttons.last?.keyEquivalent = "\u{1b}"
    while true {
        guard present(alert) == .alertFirstButtonReturn else { return 130 }
        var choices: [String: Any] = [:]
        var summary: [String] = []
        var missing: String?
        for row in rows where row.checkbox.state == .on {
            let host = row.mode.indexOfSelectedItem == 1
            var value: [String: Any] = ["mode": host ? "host" : "managed"]
            if host {
                let path = row.path.stringValue.trimmingCharacters(in: .whitespacesAndNewlines)
                if path.isEmpty { missing = row.checkbox.title }
                value["providerRoot"] = path
            }
            choices[row.id] = value
            summary.append(row.checkbox.title + (host ? "：复用宿主 SDK 与资源" : "：由旺脉提供 SDK 与资源"))
        }
        if let missing = missing {
            let warning = NSAlert()
            warning.messageText = "请填写 \(missing) 的宿主 SDK 目录"
            warning.informativeText = "复用模式不会再引入厂商库；应用前需要核对宿主已接入的组件和资源。"
            _ = present(warning)
            continue
        }
        let confirm = NSAlert()
        confirm.messageText = "确认接入配置"
        confirm.informativeText = (summary.isEmpty ? "仅接入主 SDK。" : summary.joined(separator: "\n")) + "\n\n应用后由 Xcode 解析并下载所选依赖。"
        if input["unpublished"] as? Bool == true {
            confirm.informativeText += "\n当前为待发布目录，所选 Git 版本发布后才能正常拉取。"
        }
        confirm.addButton(withTitle: "应用配置")
        confirm.addButton(withTitle: "返回修改")
        guard present(confirm) == .alertFirstButtonReturn else { continue }
        let output: [String: Any] = ["target": targetID, "choices": choices]
        var result = try JSONSerialization.data(withJSONObject: output, options: [.sortedKeys])
        result.append(0x0a)
        FileHandle.standardOutput.write(result)
        return 0
    }
}

@main
struct Configurator {
    @MainActor
    static func main() {
        let projectApplication = isProjectApplication()
        do {
            exit(try projectApplication ? runProjectApplication() : run())
        } catch {
            if projectApplication {
                ConfigurationLifecycle.shared.finish(with: 1)
                try? showProjectResult(error.localizedDescription, succeeded: false)
            }
            FileHandle.standardError.write(Data(("选择器失败：" + error.localizedDescription + "\n").utf8))
            exit(1)
        }
    }
}
