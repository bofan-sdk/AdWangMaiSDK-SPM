import Foundation
import PackagePlugin

private struct Integration: Decodable {
    let adapters: [String: [String]]
    let automaticLinking: [String]
    let resources: [String: [String]]
}

@main
struct WangMaiResources: BuildToolPlugin {
    func createBuildCommands(context: PluginContext, target: Target) throws -> [Command] {
        Diagnostics.error("请在 App Target 的 Build Phases 中添加 WangMaiResources。")
        return []
    }
}

#if canImport(XcodeProjectPlugin)
import XcodeProjectPlugin

extension WangMaiResources: XcodeBuildToolPlugin {
    func createBuildCommands(context: XcodePluginContext, target: XcodeTarget) throws -> [Command] {
        let project = context.xcodeProject
        let root = URL(fileURLWithPath: project.directory.string)
        let projectName = project.displayName.hasSuffix(".xcodeproj") ? project.displayName : project.displayName + ".xcodeproj"
        let pbx = root.appendingPathComponent(projectName + "/project.pbxproj")
        let plist = try PropertyListSerialization.propertyList(from: Data(contentsOf: pbx), format: nil)
        guard let document = plist as? [String: Any],
              let objects = document["objects"] as? [String: [String: Any]],
              let host = objects.values.first(where: { $0["isa"] as? String == "PBXNativeTarget" && $0["name"] as? String == target.displayName }),
              host["productType"] as? String == "com.apple.product-type.application" else {
            Diagnostics.error("WangMaiResources 只支持 iOS App Target。")
            return []
        }
        let phases = (host["buildPhases"] as? [String] ?? []).compactMap { objects[$0] }
        if phases.contains(where: { $0["isa"] as? String == "PBXShellScriptBuildPhase" && $0["name"] as? String == "XAdSPM 自动资源" && ($0["shellScript"] as? String)?.contains("XAD_SPM_RESOURCES") == true }) {
            Diagnostics.remark("此 Target 已使用旺脉资源脚本，本次由脚本处理。")
            return []
        }

        let package = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
        let config = try JSONDecoder().decode(Integration.self, from: Data(contentsOf: package.appendingPathComponent("SPMIntegration.json")))
        let products = (host["packageProductDependencies"] as? [String] ?? []).compactMap { objects[$0]?["productName"] as? String }
        let adapters = Set(products).intersection(config.adapters.keys)
        guard products.contains("AdWangMaiSDK") || !adapters.isEmpty else {
            Diagnostics.error("请先将旺脉产品添加到当前 App Target。")
            return []
        }
        let selected = adapters.union(["AdWangMaiSDK"])
        let manual = selected.subtracting(config.automaticLinking)
        if !manual.isEmpty {
            Diagnostics.warning("以下产品需要在 App Target 的 Other Linker Flags 中包含 -ObjC，或使用 ConfigureWangMai：" + manual.sorted().joined(separator: "、"))
        }
        var emitted = Set<String>()
        var commands: [Command] = []
        for module in ["AdWangMaiSDKSupport"] + adapters.sorted().map({ $0 + "Support" }) {
            for bundle in config.resources[module] ?? [] {
                // 主 SDK 的隐私清单由 SwiftPM 放在资源包顶层，保留旧脚本所需的输入。
                if module == "AdWangMaiSDKSupport" && bundle == "AdWangMaiSDKPrivacy.bundle" { continue }
                guard emitted.insert(bundle).inserted else { continue }
                let source = package.appendingPathComponent("Sources/\(module)/Resources/\(bundle)")
                let contents = try FileManager.default.subpathsOfDirectory(atPath: source.path)
                let hasBundleID = try contents.filter { ($0 as NSString).lastPathComponent == "Info.plist" }.contains { path in
                    let data = try Data(contentsOf: source.appendingPathComponent(path))
                    let plist = try PropertyListSerialization.propertyList(from: data, format: nil) as? [String: Any]
                    return plist?["CFBundleIdentifier"] != nil
                }
                if hasBundleID {
                    Diagnostics.error(bundle + " 已有 Bundle ID。请移除此构建插件，改用 ConfigureWangMai 或 Python，让脚本移动资源并清理嵌套副本。")
                    return []
                }
                let inputs = [source.path] + contents.sorted().map { source.appendingPathComponent($0).path }
                commands.append(.buildCommand(displayName: "同步 " + bundle, executable: Path("/usr/bin/rsync"),
                    arguments: ["-a", "--delete", "--", source.path + "/", context.pluginWorkDirectory.appending(bundle).string + "/"],
                    inputFiles: inputs.map { Path($0) }, outputFiles: [context.pluginWorkDirectory.appending(bundle)]))
            }
        }
        return commands
    }
}
#endif
