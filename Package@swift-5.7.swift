// swift-tools-version:5.7
// 自动生成；内部 .a 和 BaseSDK 头不属于用户接口。
import PackageDescription

let package = Package(
    name: "AdWangMaiSDK", platforms: [.iOS("11.0")],
    products: [
        .library(name: "AdWangMaiSDK", targets: ["AdWangMaiSDKSupport"]),
        .plugin(name: "ConfigureWangMai", targets: ["ConfigureWangMai"]),
        .plugin(name: "WangMaiResources", targets: ["WangMaiResources"]),
    ],
    targets: [
        .plugin(name: "ConfigureWangMai", capability: .command(intent: .custom(verb: "configure-wangmai", description: "选择旺脉渠道、管理包依赖与资源"), permissions: [.writeToPackageDirectory(reason: "为所选 App Target 添加渠道依赖、资源阶段和可恢复配置。")]), dependencies: ["WangMaiConfigurator"]),
        .executableTarget(name: "WangMaiConfigurator", path: "Sources/WangMaiConfigurator"),
        .plugin(name: "WangMaiResources", capability: .buildTool()),
        .binaryTarget(name: "AdWangMaiSDK", path: "Binaries/AdWangMaiSDK.xcframework"),
        .target(name: "AdWangMaiSDKSupport", dependencies: ["AdWangMaiSDK"], resources: [.copy("Resources/adwangmai_sdk.bundle"), .copy("Resources/AdWangMaiSDKPrivacy.bundle"), .copy("PrivacyInfo.xcprivacy")], publicHeadersPath: "include", linkerSettings: [.linkedFramework("Foundation"), .linkedFramework("UIKit"), .linkedFramework("WebKit"), .linkedFramework("StoreKit"), .linkedFramework("AdSupport"), .linkedFramework("CoreLocation"), .linkedFramework("CoreMotion"), .linkedFramework("CoreImage"), .linkedFramework("AVFoundation"), .linkedFramework("CoreMedia"), .linkedFramework("CoreVideo"), .linkedFramework("CoreGraphics"), .linkedFramework("QuartzCore"), .linkedFramework("AudioToolbox"), .linkedFramework("Security"), .linkedFramework("SystemConfiguration"), .linkedFramework("ImageIO"), .linkedFramework("Accelerate"), .linkedFramework("AppTrackingTransparency"), .linkedFramework("CoreTelephony"), .linkedFramework("CFNetwork"), .linkedFramework("Metal"), .linkedFramework("MobileCoreServices"), .linkedLibrary("z"), .linkedLibrary("c++"), .linkedLibrary("sqlite3")]),
    ]
)
