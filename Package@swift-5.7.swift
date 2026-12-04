// swift-tools-version:5.7
// 自动生成；内部 .a 和 BaseSDK 头不属于用户接口。
import PackageDescription

let package = Package(
    name: "AdWangMaiSDK", platforms: [.iOS("11.0")],
    products: [
        .library(name: "AdWangMaiSDK", targets: ["AdWangMaiSDKSupport"]),
        .plugin(name: "ConfigureWangMai", targets: ["ConfigureWangMai"]),
        .plugin(name: "WangMaiResources", targets: ["WangMaiResources"]),
        .library(name: "XAdFunteeSDKAd", targets: ["XAdFunteeSDKAdSupport"]),
        .library(name: "XAdQMAd", targets: ["XAdQMAdSupport"]),
        .library(name: "XAdSigmobAd", targets: ["XAdSigmobAdSupport"])
    ],
    targets: [
        .plugin(name: "ConfigureWangMai", capability: .command(intent: .custom(verb: "configure-wangmai", description: "配置旺脉 SDK"), permissions: [.writeToPackageDirectory(reason: "为所选 App Target 安装旺脉资源阶段和链接设置。")])),
        .plugin(name: "WangMaiResources", capability: .buildTool()),
        .binaryTarget(name: "AdWangMaiSDK", path: "Binaries/AdWangMaiSDK.xcframework"),
        .binaryTarget(name: "OneAdSDK", path: "Binaries/OneAdSDK.xcframework"),
        .binaryTarget(name: "QuMengAdSDK", path: "Binaries/QuMengAdSDK.xcframework"),
        .binaryTarget(name: "WindFoundation", path: "Binaries/WindFoundation.xcframework"),
        .binaryTarget(name: "WindSDK", path: "Binaries/WindSDK.xcframework"),
        .binaryTarget(name: "XAdFunteeSDKAd", path: "Binaries/XAdFunteeSDKAd.xcframework"),
        .binaryTarget(name: "XAdQMAd", path: "Binaries/XAdQMAd.xcframework"),
        .binaryTarget(name: "XAdSigmobAd", path: "Binaries/XAdSigmobAd.xcframework"),
        .target(name: "AdWangMaiSDKSupport", dependencies: ["AdWangMaiSDK"], resources: [.copy("Resources/adwangmai_sdk.bundle"), .copy("Resources/AdWangMaiSDKPrivacy.bundle"), .copy("PrivacyInfo.xcprivacy")], publicHeadersPath: "include", linkerSettings: [.linkedFramework("Foundation"), .linkedFramework("UIKit"), .linkedFramework("WebKit"), .linkedFramework("StoreKit"), .linkedFramework("AdSupport"), .linkedFramework("CoreLocation"), .linkedFramework("CoreMotion"), .linkedFramework("CoreImage"), .linkedFramework("AVFoundation"), .linkedFramework("CoreMedia"), .linkedFramework("CoreVideo"), .linkedFramework("CoreGraphics"), .linkedFramework("QuartzCore"), .linkedFramework("AudioToolbox"), .linkedFramework("Security"), .linkedFramework("SystemConfiguration"), .linkedFramework("ImageIO"), .linkedFramework("Accelerate"), .linkedFramework("AppTrackingTransparency"), .linkedFramework("CoreTelephony"), .linkedFramework("CFNetwork"), .linkedFramework("Metal"), .linkedFramework("MobileCoreServices"), .linkedLibrary("z"), .linkedLibrary("c++"), .linkedLibrary("sqlite3")]),
        .target(name: "XAdFunteeSDKAdSupport", dependencies: ["XAdFunteeSDKAd", "AdWangMaiSDKSupport", "OneAdSDK"], resources: [.copy("Resources/XrsImage.bundle")], publicHeadersPath: "include", linkerSettings: [.linkedFramework("Foundation"), .linkedFramework("UIKit"), .linkedFramework("WebKit"), .linkedFramework("StoreKit"), .linkedFramework("AdSupport"), .linkedFramework("CoreLocation"), .linkedFramework("CoreMotion"), .linkedFramework("CoreImage"), .linkedFramework("AVFoundation"), .linkedFramework("CoreMedia"), .linkedFramework("CoreVideo"), .linkedFramework("CoreGraphics"), .linkedFramework("QuartzCore"), .linkedFramework("AudioToolbox"), .linkedFramework("Security"), .linkedFramework("SystemConfiguration"), .linkedFramework("ImageIO"), .linkedFramework("Accelerate"), .linkedFramework("AppTrackingTransparency"), .linkedFramework("CoreTelephony"), .linkedFramework("CFNetwork"), .linkedFramework("Metal"), .linkedFramework("MobileCoreServices"), .linkedLibrary("z"), .linkedLibrary("c++"), .linkedLibrary("sqlite3")]),
        .target(name: "XAdQMAdSupport", dependencies: ["XAdQMAd", "AdWangMaiSDKSupport", "QuMengAdSDK"], publicHeadersPath: "include", linkerSettings: [.linkedFramework("Foundation"), .linkedFramework("UIKit"), .linkedFramework("WebKit"), .linkedFramework("StoreKit"), .linkedFramework("AdSupport"), .linkedFramework("CoreLocation"), .linkedFramework("CoreMotion"), .linkedFramework("CoreImage"), .linkedFramework("AVFoundation"), .linkedFramework("CoreMedia"), .linkedFramework("CoreVideo"), .linkedFramework("CoreGraphics"), .linkedFramework("QuartzCore"), .linkedFramework("AudioToolbox"), .linkedFramework("Security"), .linkedFramework("SystemConfiguration"), .linkedFramework("ImageIO"), .linkedFramework("Accelerate"), .linkedFramework("AppTrackingTransparency"), .linkedFramework("CoreTelephony"), .linkedFramework("CFNetwork"), .linkedFramework("Metal"), .linkedFramework("MobileCoreServices"), .linkedLibrary("z"), .linkedLibrary("c++"), .linkedLibrary("sqlite3")]),
        .target(name: "XAdSigmobAdSupport", dependencies: ["XAdSigmobAd", "AdWangMaiSDKSupport", "WindFoundation", "WindSDK"], resources: [.copy("Resources/WindFoundationPrivacy.bundle"), .copy("Resources/WindSDKPrivacy.bundle")], publicHeadersPath: "include", linkerSettings: [.linkedFramework("Foundation"), .linkedFramework("UIKit"), .linkedFramework("WebKit"), .linkedFramework("StoreKit"), .linkedFramework("AdSupport"), .linkedFramework("CoreLocation"), .linkedFramework("CoreMotion"), .linkedFramework("CoreImage"), .linkedFramework("AVFoundation"), .linkedFramework("CoreMedia"), .linkedFramework("CoreVideo"), .linkedFramework("CoreGraphics"), .linkedFramework("QuartzCore"), .linkedFramework("AudioToolbox"), .linkedFramework("Security"), .linkedFramework("SystemConfiguration"), .linkedFramework("ImageIO"), .linkedFramework("Accelerate"), .linkedFramework("AppTrackingTransparency"), .linkedFramework("CoreTelephony"), .linkedFramework("CFNetwork"), .linkedFramework("Metal"), .linkedFramework("MobileCoreServices"), .linkedLibrary("z"), .linkedLibrary("c++"), .linkedLibrary("sqlite3")])
    ]
)
