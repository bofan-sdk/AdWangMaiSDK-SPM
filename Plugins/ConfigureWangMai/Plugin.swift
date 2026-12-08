import Foundation
import PackagePlugin

private final class ConfigurationProcess {
    private let process = Process()
    private let cancellationInput = Pipe()

    init(package: URL, project: URL, target: String?, ui: String) {
        process.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
        var values = ["-B", package.appendingPathComponent("Tools/wangmai.py").path,
                      "configure", "--package", package.path, "--project", project.path,
                      "--gui", "--ui-tool", ui,
                      "--cancel-on-stdin-close",
                      "--parent-pid", String(ProcessInfo.processInfo.processIdentifier)]
        if let target = target { values += ["--target", target] }
        process.arguments = values
        process.standardInput = cancellationInput
    }

    func run() throws -> Int32 {
        try Task<Never, Never>.checkCancellation()
        var inputClosed = false
        defer {
            cancellationInput.fileHandleForReading.closeFile()
            if !inputClosed { cancellationInput.fileHandleForWriting.closeFile() }
        }
        try process.run()
        while process.isRunning {
            if Task<Never, Never>.isCancelled && !inputClosed {
                cancellationInput.fileHandleForWriting.closeFile()
                inputClosed = true
            }
            Thread.sleep(forTimeInterval: 0.05)
        }
        process.waitUntilExit()
        return process.terminationStatus
    }
}

@main
struct ConfigureWangMai: CommandPlugin {
    func performCommand(context: PluginContext, arguments: [String]) throws {
        Diagnostics.error("请在 Xcode 宿主工程运行；CI 请使用 Tools/wangmai.py。")
    }
}

#if canImport(XcodeProjectPlugin)
import XcodeProjectPlugin

extension ConfigureWangMai: XcodeCommandPlugin {
    func performCommand(context: XcodePluginContext, arguments: [String]) throws {
        let project = context.xcodeProject
        let projectDirectory = URL(fileURLWithPath: project.directory.string)
        let package = URL(fileURLWithPath: #filePath)
            .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
        var extractor = ArgumentExtractor(arguments)
        let selected = extractor.extractOption(named: "target")
        // 输入可以是顶层工程；App 列表由后端根据真实 project.pbxproj 解析。
        // 明确的单一名称/GUID才用于预选，多输入交给窗口选择。
        let target = selected.count == 1 ? selected[0] : nil
        let projectURL = projectDirectory.appendingPathComponent(project.displayName.hasSuffix(".xcodeproj") ? project.displayName : project.displayName + ".xcodeproj")
        let tool = try context.tool(named: "WangMaiConfigurator")
        let command = ConfigurationProcess(package: package, project: projectURL, target: target,
                                           ui: tool.path.string)
        Diagnostics.remark("正在读取工程并打开旺脉渠道配置窗口。")
        let result = try command.run()
        if result == 130 {
            Diagnostics.remark("配置已取消。")
        } else if result != 0 {
            Diagnostics.error("配置未完成，请查看具体校验或恢复信息。")
        } else {
            Diagnostics.remark("配置已应用。插件退出后请等待 Xcode 解析；需要时执行 Resolve Package Versions。")
        }
    }
}
#endif
