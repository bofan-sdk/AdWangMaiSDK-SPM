import Foundation
import PackagePlugin

@main
struct ConfigureWangMai: CommandPlugin {
    func performCommand(context: PluginContext, arguments: [String]) throws {
        Diagnostics.error("请在 Xcode 中对宿主工程运行此命令。")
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
        guard appTargets.count == 1, let target = appTargets.first else {
            Diagnostics.error("请在 Xcode 中选择一个 App Target。")
            return
        }
        let process = Process()
        process.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
        process.arguments = ["-B", package.appendingPathComponent("Tools/integrate.py").path,
                             "--project", projectDirectory.appendingPathComponent(project.displayName.hasSuffix(".xcodeproj") ? project.displayName : project.displayName + ".xcodeproj").path, "--target", target.displayName]
        try process.run()
        process.waitUntilExit()
        if process.terminationStatus != 0 {
            Diagnostics.error("配置失败，详见命令输出。")
        }
    }
}
#endif
