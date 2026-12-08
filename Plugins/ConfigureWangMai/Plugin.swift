import Foundation
import PackagePlugin

private final class ConfigurationProcess {
    private let process = Process()

    init(package: URL, project: URL, target: String?, ui: String) {
        process.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
        var values = ["-B", package.appendingPathComponent("Tools/wangmai.py").path,
                      "configure", "--package", package.path, "--project", project.path,
                      "--gui", "--ui-tool", ui,
                      "--parent-pid", String(ProcessInfo.processInfo.processIdentifier)]
        if let target = target { values += ["--target", target] }
        process.arguments = values
    }

    func run() throws -> Int32 {
        try Task<Never, Never>.checkCancellation()
        try process.run()
        while process.isRunning {
            if Task<Never, Never>.isCancelled { process.terminate() }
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
        let appTargets = project.targets.filter { target in
            guard let product = target.product, case .application = product.kind else { return false }
            return selected.isEmpty || selected.contains(target.displayName)
        }
        guard !appTargets.isEmpty, selected.count <= 1 else {
            Diagnostics.error("请选择一个有效的 App Target。")
            return
        }
        let target = appTargets.count == 1 ? appTargets[0].displayName : nil
        let projectURL = projectDirectory.appendingPathComponent(project.displayName.hasSuffix(".xcodeproj") ? project.displayName : project.displayName + ".xcodeproj")
        let tool = try context.tool(named: "WangMaiConfigurator")
        let command = ConfigurationProcess(package: package, project: projectURL, target: target,
                                           ui: tool.path.string)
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
