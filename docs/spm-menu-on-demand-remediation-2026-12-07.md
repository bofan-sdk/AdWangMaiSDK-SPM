# 旺脉 iOS SPM 四仓库与菜单按需接入整改方案

版本：3.0  
日期：2026-12-07  
状态：本地菜单与配置引擎已实现，发布与环境验收仍有剩余项  
适用范围：主 SDK、Funtee、趣盟、Sigmob，以及厂商 SDK、资源和集成工具

> 本次实施状态：已实现菜单选择器、真实工程依赖修改、跨包资源、兼容核验、原生锁验证、图外恢复和 host 快照导出；SDK 二进制未改。主包与完整供应依赖固定 8.2.4，host 同仓库发行标识为 8.2.4-host.1，业务版本仍 8.2.4。现有 8.2.4 tag 未动、公开发行未完成；最低 Xcode、实际菜单点击和真实广告仍待验证。逐项对照见 [实现与验收记录](configure-wangmai-implementation-2026-12-07.md)。 当前host已实现手工XCFramework与可安全核验的显式厂商SPM产品；Pods供应的自动复用暂未开放，需补充各平台实际切片与资源解析。

## 一、最终方案与仓库核查结论

按用户确定的四个固定 Git 仓库发布，XCFramework 和资源直接提交到所属仓库。用户默认只添加主包；需要适配器时运行 ConfigureWangMai，菜单修改宿主内的聚合配置与工程产品引用，再由 SwiftPM 拉取所选 Git 仓库。**本方案不需要 ZIP 地址、制品服务器或用户网页选配。**

| 仓库 | 保存内容 | 何时进入用户依赖图 |
| --- | --- | --- |
| bofan-sdk/AdWangMaiSDK-SPM | 主 SDK 二进制、资源、菜单、配置工具、组件目录 | 用户首次添加主包 |
| bofan-sdk/XAdFunteeSDKAd-SPM | Funtee 适配器、Support；完整版本另含 OneAdSDK 与资源 | 菜单选择 Funtee 后 |
| bofan-sdk/XAdQMAd-SPM | 趣盟适配器、Support；完整版本另含 QuMengAdSDK 与资源 | 菜单选择趣盟后 |
| bofan-sdk/XAdSigmobAd-SPM | Sigmob 适配器、Support；完整版本另含 WindFoundation、WindSDK 与资源 | 菜单选择 Sigmob 后 |

以上是目标仓库职责和地址规划，不代表已核验四个仓库都完成上传或发布可用版本。它们是平级独立 Git 仓库；不能把同一仓库的子目录当成独立 SPM Git 地址。

### 1.1 下载与冲突的边界

1. **未选择渠道：**生成配置不声明该渠道仓库，SwiftPM 不因旺脉主包而新增它的依赖。
2. **选择渠道：**SwiftPM 检出该仓库，读取仓库内的 XCFramework。Git 依赖不能按产品只检出仓库中的部分文件。
3. **宿主已有厂商 SDK：**菜单选择同一仓库的“仅适配器版本”，其清单完全不声明厂商 Target，也不复制厂商资源。完整版本中的厂商文件仍可能存在于本地 Git 历史或缓存中。

首要目标是避免重复库冲突。验收应检查最终链接与 App 资源的唯一提供方，不能把“文件仍在本地”直接判成重复链接，也不能把“没有复制资源”当成已经消除重复库。

### 1.2 与 Taku 的对应关系

用户提供的 Taku 配置确实使用 .package(url: Git 仓库地址, exact: 版本)，再用 .product 引用产品。已核对相应精确版本的官方清单：

- [AnyThinkiOS_SPM 6.5.86](https://github.com/taku-packages/AnyThinkiOS_SPM/blob/6.5.86/Package.swift)。
- [AnyThinkMediationSigmobAdapter_SPM 50203.2.10](https://github.com/taku-packages/AnyThinkMediationSigmobAdapter_SPM/blob/50203.2.10/Package.swift)。
- [AnyThinkMediationAdxSmartdigimktCNAdapter_SPM 60591.2.10](https://github.com/taku-packages/AnyThinkMediationAdxSmartdigimktCNAdapter_SPM/blob/60591.2.10/Package.swift)。

这些清单内部使用远程二进制地址；Sigmob 适配器还依赖厂商 Git 包。本整改借鉴“独立仓库＋按选择生成具体依赖”，内部改用仓库内的 .binaryTarget(name:path:)。Apple 明确支持将 XCFramework 直接放在 Git 仓库中，无需压缩归档。参考：[Apple 二进制包分发](https://developer.apple.com/documentation/xcode/distributing-binary-frameworks-as-swift-packages)、[本地二进制 Target](https://developer.apple.com/documentation/packagedescription/target/binarytarget(name:path:))。

ConfigureWangMai 菜单与宿主 SDK 复用是旺脉需要新增的能力，不能描述成 Taku 已有同款功能。

## 二、需求基线与范围

### 2.1 唯一需求基线

| 编号 | 要求 | 验收证据 |
| --- | --- | --- |
| R01 | 新主包清单与当前版本工作树只保留主 SDK，不依赖另外三个仓库 | 清单、文件树、冷解析 |
| R02 | 用户只手工添加主包固定地址，其他地址由内置目录提供 | 新工程接入记录 |
| R03 | 菜单完成渠道与供应方式选择，无需网页 | 菜单录屏、生成配置 |
| R04 | 聚合包只声明所有受管 Target 所选渠道仓库的并集 | 生成清单、实际解析图 |
| R05 | 取消渠道同时撤销本 Target 的适配器、托管厂商 SDK 和资源使用 | 链接、嵌入、最终 App |
| R06 | 复用宿主的版本清单不声明厂商 Target，且不链接、嵌入或复制第二份 SDK 与资源 | 解析、闭包、实际构建 |
| R07 | 四仓库直接保存二进制，不要求 ZIP 或额外厂商桥接仓库 | tag 文件树、path 型 Target |
| R08 | 保留 ConfigureWangMai；菜单和 CLI 共用配置引擎 | 等价输出、恢复测试 |
| R09 | 同工程多个 App Target 可选不同渠道，保护其他使用者 | 多 Target 矩阵 |
| R10 | 失败、取消、中断、并发不留下不可恢复的半配置 | 日志、故障注入、图外恢复 |
| R11 | 冷检出与 CI 直接解析远程仓库，无需先用菜单补本地二进制 | 冷缓存构建 |
| R12 | 不删除宿主自有库、资源、脚本、引用或 SwiftPM 缓存 | 所有权与差异检查 |
| R13 | 保持主 SDK 模块、API、BaseSDK 合入与广告业务行为 | 符号与业务回归 |
| R14 | 主包、适配器、厂商版本组合由兼容目录固定 | 目录、版本冲突测试 |
| R15 | 资源、隐私清单与 Framework 内资源完整且无重复生产者 | 摘要、Bundle ID、Archive |

### 2.2 首版范围

- 不修改广告请求、竞价、缓存、展示、点击、关闭或上报代码。
- 不使用 Package Traits 作为前提，不为此要求 Xcode 26.4。
- 不改写 SourcePackages/checkouts，不删除缓存控制依赖。
- 不静默修改 Podfile、执行 pod install、删除手工库或替换宿主 SDK。
- 首批只包含当前发布的三个渠道，源码支持爱奇艺不等于首版自动纳入。
- 首版管理一个 App 工程的多个 App Target，不纳入 App Extension。允许这个 App 工程与 Pods 工程组成常规 CocoaPods workspace，按实际 workspace 构建和查锁。多个独立 App 工程共享 workspace 暂不开放，不能生成冲突同名包。
- 同一厂商组件组只支持整组 managed 或整组 host。例如仅装 WindFoundation、未装 WindSDK，先统一供应，首版不混搭。
- 同一工程不同 Target 对同一厂商采用不同供应方式或版本，首版阻止提交；不同渠道选择可以共存。

managed 表示由旺脉仓库提供厂商 SDK 和资源；host 表示宿主已完整接入兼容 SDK 与资源。菜单使用中文描述，不要求用户理解内部标记。

## 三、整改前实现与代码基线

| 对象 | 路径 | 分支与 HEAD |
| --- | --- | --- |
| 发布仓库 | /Users/wangmai/Documents/code/wm_sdk/AdWangMaiSDK-SPM | main，2318cb4ae52316ff4a9f280e83c19a39fa9b1d95 |
| SDK 与打包器 | /Users/wangmai/Documents/code/wm_sdk/ios_tomm_sdk | youku/release_2026_12_03_8.2，f585f14ef39916aebd0d6cfc3f4f413cfc579ad2 |
| 生成源头 | 上述源码的 tools/sdk-packager | packager/spm.py、模板与集成脚本 |

当前主包公开主 SDK 与三个适配器。主 SDK Support 不依赖适配器，但所有二进制都在同一 Git 仓库；三个适配器 Support 又分别强制依赖自带厂商 SDK。因此“只选主产品”不能缩小整个仓库的检出内容。

整改前 ConfigureWangMai 只选择 App Target 并调用 Tools/integrate.py；现已切到新的配置器和 Python 引擎。WangMaiResources 也按 App 的直接产品引用识别资源，新聚合产品会改变这个识别方式，必须一起整改。

资源同步已有摘要所有权保护，但历史输出路径用于旧资源清理，不能原样用于 managed 与 host 交接。Funtee Support 还引用 WMSPMLink_OneAdSDK_*，来自我方对自带静态库的注入，宿主原版库不一定包含。

以上为整改前基线；现已实施目录、菜单、配置引擎、恢复、资源和打包器显式导出模式；SDK 业务层、二进制、既有 tag 和正在运行的发布服务未改。源码仓库既有 .worktrees/ 等未跟踪内容不属于本次成果。

## 四、四仓库文件与产品设计

### 4.1 主包仓库

~~~text
AdWangMaiSDK-SPM/
  Package.swift
  Package@swift-5.7.swift
  Binaries/AdWangMaiSDK.xcframework
  Sources/AdWangMaiSDKSupport/
  Plugins/ConfigureWangMai/
  Plugins/WangMaiResources/
  Tools/
  SPMComponents.json
  SPMIntegration.json
  README.md
~~~

主 SDK 使用 .binaryTarget(name: "AdWangMaiSDK", path: "Binaries/AdWangMaiSDK.xcframework")。主包不声明其他三个仓库的 .package，不暴露原先三个适配器产品，不携带厂商 SDK 或资源。

SPMComponents.json 随主包发布，包含可选地址、精确 tag、产品名、版本兼容和资源规则。菜单读本地目录生成配置，不需要联网获取目录或额外服务器。

### 4.2 每个适配器仓库发布两种版本

**仓库数量不变，供应方式通过同仓库的不同不可变 tag 区分。** 不能仅在同一清单保留全量 Target，再指望选择 AdapterOnly 就排除所有解析冲突。

SwiftPM 上游有未引用 Target 仍参与全图重名校验的复现；本机 SwiftPM 6.3.2 的临时 Git 实验也复现了“未选的厂商 Target 与宿主同名模块冲突”。参考：[SwiftPM #8482](https://github.com/swiftlang/swift-package-manager/issues/8482)。

| 版本变体 | 示例精确 tag | 清单与文件 |
| --- | --- | --- |
| managed，完整供应 | 8.2.4 | 适配器＋厂商 binaryTarget、full Support 和厂商资源 |
| host，仅适配器 | 8.2.4-host.1 | 仅适配器 binaryTarget 与 host Support；不声明厂商 Target／厂商包，不提交本版本厂商资源 |

两个 tag 均在原 adapter 仓库中，不需要新的 Git 地址或 ZIP。示例 host tag 是有效预发布 SemVer，仅用 exact 锁定；此处借用预发布语法表达不同交付变体，不表示可以自动升级到完整版本。不要用 +host 等 build metadata 区分，因为版本比较不能以它可靠区分变体。业务 SDK 版本仍另存原字符串。

以 Sigmob 完整版本为例：

~~~text
XAdSigmobAd-SPM/       # tag 8.2.4
  Package.swift
  Binaries/XAdSigmobAd.xcframework
  Binaries/WindFoundation.xcframework
  Binaries/WindSDK.xcframework
  Sources/SigmobFullSupport/
    include/
    Support.m
    Resources/WindFoundationPrivacy.bundle
    Resources/WindSDKPrivacy.bundle
  SPMIntegration.json
~~~

其清单只提供完整产品：

~~~swift
// swift-tools-version:5.7
import PackageDescription

let package = Package(
    name: "XAdSigmobAd",
    platforms: [.iOS("11.0")],
    products: [
        .library(name: "XAdSigmobAd", targets: ["SigmobFullSupport"])
    ],
    dependencies: [
        .package(url: "https://github.com/bofan-sdk/AdWangMaiSDK-SPM.git",
                 exact: "8.2.4")
    ],
    targets: [
        .binaryTarget(name: "XAdSigmobAd", path: "Binaries/XAdSigmobAd.xcframework"),
        .binaryTarget(name: "WindFoundation", path: "Binaries/WindFoundation.xcframework"),
        .binaryTarget(name: "WindSDK", path: "Binaries/WindSDK.xcframework"),
        .target(
            name: "SigmobFullSupport",
            dependencies: ["XAdSigmobAd", "WindFoundation", "WindSDK",
                .product(name: "AdWangMaiSDK", package: "AdWangMaiSDK-SPM")],
            resources: [.copy("Resources/WindFoundationPrivacy.bundle"),
                        .copy("Resources/WindSDKPrivacy.bundle")],
            publicHeadersPath: "include"
        )
    ]
)
~~~

同仓库 host 版本的当前文件树只保留适配器二进制、host Support 和自身必需文件；Package.swift 如下：

~~~swift
// swift-tools-version:5.7
import PackageDescription

let package = Package(
    name: "XAdSigmobAd",
    platforms: [.iOS("11.0")],
    products: [
        .library(name: "XAdSigmobAdAdapterOnly", targets: ["SigmobHostSupport"])
    ],
    dependencies: [
        .package(url: "https://github.com/bofan-sdk/AdWangMaiSDK-SPM.git",
                 exact: "8.2.4")
    ],
    targets: [
        .binaryTarget(name: "XAdSigmobAd", path: "Binaries/XAdSigmobAd.xcframework"),
        .target(
            name: "SigmobHostSupport",
            dependencies: ["XAdSigmobAd",
                .product(name: "AdWangMaiSDK", package: "AdWangMaiSDK-SPM")],
            publicHeadersPath: "include"
        )
    ]
)
~~~

示例版本和系统链接项需按实际发行补齐。host 当前清单与文件树不带厂商组件，但 Git 历史、缓存仍可能带有完整版本对象，不能承诺完全不传输厂商历史文件。

| 渠道 | 完整版本产品 | host 版本产品 |
| --- | --- | --- |
| Funtee | XAdFunteeSDKAd | XAdFunteeSDKAdAdapterOnly |
| 趣盟 | XAdQMAd | XAdQMAdAdapterOnly |
| Sigmob | XAdSigmobAd | XAdSigmobAdAdapterOnly |

产品名为建议，真实二进制模块名保持不变。目录逐一固定每个变体的 tag、revision 和产品名，不能混配文件或只替换一个模式标记。

### 4.3 二进制与 Support 契约

- 适配器不能已静态合入完整厂商 SDK，否则 AdapterOnly 仍携带重复实现。
- 厂商模块名、静态／动态类型、架构、最低系统和必需资源保持一致，不改名伪装为不同 SDK。
- Funtee host Support 去掉我方注入符号引用；实际验证适配器入口、分类与运行时成员保留。不能直接复制现有 full Support。
- host Support 不默认继承 Pods 或手工库的头搜索路径，应只依赖适配器与主包公开接口。若必须导入厂商头，需另行建立受支持编译契约，未闭环前不开放该模式。
- ObjC 分类、运行时反射与静态成员保留须检查 -ObjC 等实际策略及最终行为，空包装源码不能证明链接正确。
- 主 SDK 只保留一个来源，适配器不得再合入主 SDK 或重复 BaseSDK。

## 五、菜单修改什么配置

### 5.1 本地聚合包

菜单在宿主生成 WangMaiAdapters 本地包，其职责对应用户所贴 ThirdPlatformSDK：写入所需 .package 与 .product。二进制由远程仓库提供，不下载到宿主自建 Binaries，也不改缓存中的主包清单。

以下示例选择 Funtee 复用宿主、Sigmob 由旺脉提供，不选趣盟：

~~~swift
// swift-tools-version:5.7
import PackageDescription

let package = Package(
    name: "WangMaiAdapters",
    platforms: [.iOS("11.0")],
    products: [
        .library(name: "WangMaiFunteeIntegration", targets: ["WangMaiFunteeIntegration"]),
        .library(name: "WangMaiSigmobIntegration", targets: ["WangMaiSigmobIntegration"])
    ],
    dependencies: [
        .package(url: "https://github.com/bofan-sdk/XAdFunteeSDKAd-SPM.git", exact: "8.2.4-host.1"),
        .package(url: "https://github.com/bofan-sdk/XAdSigmobAd-SPM.git", exact: "8.2.4")
    ],
    targets: [
        .target(name: "WangMaiFunteeIntegration", dependencies: [
            .product(name: "XAdFunteeSDKAdAdapterOnly", package: "XAdFunteeSDKAd-SPM")
        ]),
        .target(name: "WangMaiSigmobIntegration", dependencies: [
            .product(name: "XAdSigmobAd", package: "XAdSigmobAd-SPM")
        ])
    ]
)
~~~

为每个包装 Target 生成最小源码，避免空 Target；无趣盟 .package，所以本包不新增趣盟依赖。依赖方向为聚合包 -> 适配器 -> 主包，主包不反向依赖聚合包，不形成环。主包引用统一规范 URL、identity 与兼容版本要求。检查整个实际 Xcode 依赖图，包括未受本工具管理的直接引用与传递依赖；若同一 adapter identity 已有不同版本／供应变体要求，阻止提交并列明来源。可读信息不足以证明兼容时，不自动覆盖原依赖；解析后 verify 再校验一次。

菜单还必须更新 .xcodeproj 的本地包引用、App 产品引用与统一资源阶段。**只修改 selection.json 等自定义文件，不会自动增加 Xcode 依赖。**

### 5.2 界面与结果

每渠道提供“不接入”“由旺脉提供 SDK 和资源”“复用宿主已有 SDK 和资源”。应用前显示 Target、版本、供应方式与新增／移除内容。主包固定保留，全不选不生成空的无效聚合包。

主包已提供 AppKit 伴随选择器与三渠道复选、供应方式、SDK 目录和变更确认。插件通过 context.tool 启动，菜单和 CLI 共用引擎；真实窗口点击与最低 Xcode 权限仍列发布门禁。同步 XcodeCommandPlugin API 通过子进程、任务取消轮询和父进程存活检测传递取消。

目录在主包本地，菜单只写配置，不需要自定义网络下载权限。SwiftPM 负责 Git 认证、拉取、解析、缓存和重试。配置提交后插件退出，由 Xcode 刷新；若不能稳定自动刷新，提示一次 Resolve Package Versions。“配置已应用”与“下载／构建成功”分别显示。

### 5.3 工具链

| 工具链 | 设计支持范围 |
| --- | --- |
| SwiftPM 5.3 基础清单 | path 型主包与传统 CLI 集成，没有图形菜单 |
| Xcode 14／SwiftPM 5.7 及以上 | 新菜单最低设计目标，实际开放以 P0 证据为准 |
| 本机 Xcode 26.5／Swift 6.3.2 | 当前验证环境，不能替代最低版本验收 |

无需为本方案新增 5.9 网络权限清单。基础与 5.7 清单的 SDK 产品、版本和资源保持一致，插件能力在支持的清单声明。

## 六、宿主冲突、资源与多 Target

| 渠道 | 完整厂商组件组 | 外部资源确认 |
| --- | --- | --- |
| Funtee | OneAdSDK | XrsImage.bundle |
| 趣盟 | QuMengAdSDK | Framework 内部资源与实际发行要求 |
| Sigmob | WindFoundation、WindSDK | WindFoundationPrivacy.bundle、WindSDKPrivacy.bundle |

### 6.1 host 准入

工程引用、锁文件、路径和包 identity 仅作线索，不能按文件名自动认定版本。开放组合验证版本、架构、静态／动态类型、符号可见性、资源、隐私清单和链接方式。

首版支持经过验证的直接手工、Pods 或其他 SPM 供应。厂商 SDK 静态合入另一动态 Framework 时，内部有这些类不等于适配器可链接，必须证明所需符号对外导出且没有第二份实现；未验证供应形态明确阻止。

未知版本、缺少整组组件、架构或资源不兼容时不提交，用户确认不能替代兼容证据。首次选择或切换为 managed 时，只要宿主已供应厂商库或资源就阻止重复供应，先明确解除旧来源。同名同摘要资源也不表示同一所有者。

### 6.2 唯一资源执行者

统一资源阶段处理主包与选用产品的 Support 资源，主包 adwangmai_sdk.bundle、主包隐私清单始终保留。元数据记录逻辑所有者、实际包装 bundle 名、提供方、摘要和目标路径，不再硬编码所有包装为 AdWangMaiSDK_ 前缀。

full Support 声明厂商资源，host 不声明厂商复制项或输出。Framework 内资源保留其内部，不无条件展开。WangMaiResources 发现统一脚本时让路，不能有两个生产者。脚本不联网、不修改包图。

### 6.3 供应交接的冷构建边界

managed 与 host 互切不能直接延续旧历史输出清理：旧路径可能已由宿主接管。

首版明确要求 Clean Build Folder 或新构建输出目录，并生成只含新所有权的清单。host 不保留厂商历史输出路径；若仍发现旧管理标记，脚本报告所需清理操作，拒绝破坏性清理。不能仅比较 hash 再删，因为新旧供应内容可能完全相同。

取消渠道时，如果宿主同时接管资源、发现新的复制生产者，或不能排除所有权已交接，也必须走同一冷交接流程，去掉旧输出声明，不直接沿用历史清理。仅在确认没有新供应者且输出仍完全归本工具时，才按原所有权规则清理。冷构建、连续配置、取消后宿主接管和恢复配置均需验收。

### 6.4 多 Target

一个工程共享聚合包，保存所选渠道并集，各 App 只关联自己的包装产品。仍有其他 Target 使用时，不删除共享仓库声明。

Target A 只用主包、B 用 Sigmob，工程仍会解析 Sigmob；A 的 App 不应链接或复制它。同厂商跨 Target 混用 host／managed 或不同版本首版禁止。

## 七、内置目录、锁与冷检出

### 7.1 组件目录

SPMComponents.json 至少包括 schemaVersion、releaseId、SDK 业务版本原字符串、主包 SPM 版本、最低配置器版本；每渠道的 managed／host 变体分别记录规范 Git URL、精确 tag、预期 revision、产品名、二进制路径与文件树摘要、资源归属、架构和兼容供应形态。

目录必须内置每个发布变体的精确资源文件树：相对文件路径、类型、摘要、真实包装 bundle 名、构建目录定位规则和 App 输出映射。首次菜单运行时适配器尚未检出，不能只存目录 hash 或等远程 SPMIntegration.json 才知道逐文件路径。配置器根据这份本地清单生成沙箱所需 xcfilelist；构建时与实际制品逐项核对，不匹配停止，不临时放宽脚本沙箱。

不读取可变 latest，不把版本接近当作兼容证明。SPM tag 符合语义版本要求，SDK 三／四段及前导零业务版本原字符串另存。主包文件不嵌入包含自身的最终 commit SHA；主包实际 revision 从解析结果取得。

tag 一经发布不移动。Git tag／revision 是分发锁定依据，path 型 binaryTarget 不填 URL checksum；发布端仍记录文件树摘要供审计。

### 7.2 宿主目录

~~~text
<宿主工程根>/WangMaiIntegration/
  selection.json
  adapters.lock.json
  Tools/wangmai.py
  Generations/<generation-id>/
    WangMaiAdapters/Package.swift
    WangMaiAdapters/Sources/<所选包装Target>/
    SPMIntegration.json
    Resources/<各Target的inputs与outputs.xcfilelist>
    Tools/<本代资源脚本>
  .transactions/<operation-id>/
  .staging/<operation-id>/
  .locks/
~~~

- selection.json 按 Target ID 保存选择，名称仅显示。
- generation 冻结所有工程直接消费的脚本、规则和 xcfilelist，不能只冻结 Package.swift 后原地覆盖公共文件。
- 聚合包只存源码和 Git 依赖声明，不存二进制。
- 提交活动 generation、选择、工具锁、恢复工具、工程和实际生效的原生锁文件。临时目录、锁和事务不作正常源码提交。
- 自动配置不清理旧 generation，Xcode 可能仍持有旧图。历史清理为显式维护，关闭相关工程／构建并保留回滚材料后执行。

### 7.3 两类锁

Package.resolved 记录 SwiftPM 实际版本和 revision。项目通常使用 <项目>.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved；workspace 通常使用 <工作区>.xcworkspace/xcshareddata/swiftpm/Package.resolved。识别实际路径，不生成竞争锁。

adapters.lock.json 记录期望目录摘要、版本、供应方式、选择和指纹。配置提交时为 awaitingResolution；原生解析后由独立 verify 比对实际 revision、内容和闭包，成功才标 verified，不能冒充原生锁或宣称菜单已完成下载。

CI 为“解析 -> verify -> 构建”。首次新增包后提交更新的原生锁；缺组件、tag 移动、revision 不符时非零退出，不自动采用新版本。

## 八、配置事务与恢复

### 8.1 状态与顺序

~~~text
空闲 -> 读取本地目录与工程 -> 用户选择 -> 计算闭包
     -> 校验供应与计划 -> 暂存完整generation -> 提交前检查
     -> 切换工程 -> 配置已应用／等待解析
     -> SwiftPM拉取Git仓库 -> verify -> 可构建

提交前取消／失败 -> 保留旧配置
提交中断 -> 图外恢复 -> 完成匹配事务或回滚自有变更
~~~

1. 取工程级稳定锁，记录工程和受管配置摘要，按 Target ID 计算并集。
2. 校验目录、版本、host 条件、路径和磁盘，展示变更。
3. staging 生成完整聚合包、源码、资源清单、脚本和工程文本，不下载 SDK、不改活动文件。
4. 重比工程与选择摘要，拒绝覆盖 Xcode、用户或其他进程的修改。
5. 原子落盘 generation，先落盘独立恢复 CLI、日志与候选工程；候选与工程在同一文件系统。
6. 采用经验证的原子交换机制切换工程，并保留实际被替换的原文件及其 inode；不能用预检备份后直接覆盖。立即比较实际原文件摘要与基线；若摘要不符，进入冲突恢复，保留实际原件、候选及日志，不把此次提交标成功，不盲目覆盖恢复。
7. 核对活动工程与实际原件在提交后的摘要，保存选择与期望锁，记录配置已应用。多文件用日志恢复，不宣称天然跨文件原子。
8. 插件退出，由 Xcode 解析；失败用独立 CLI 恢复，不依赖坏图内的插件。

工程最后写入和提交后摘要进入日志。外部工具不参与本锁协议，预检摘要不能消除最终替换窗口。工程交换后可能仍有外部进程持有旧文件描述符，因此事务保留实际原 inode，监测并核对内容变化；失败时保证外部编辑有可恢复副本，允许冲突退出和图外合并，不承诺任意未协作写入下始终自动成功。恢复只覆盖仍匹配预期的自有内容，不能静默丢弃任何已发现的外部编辑。原子交换原件保存、进程退出后的恢复和最终预检之后的写入注入列为 P0/P3 门禁，机制未证明前不能开放自动工程替换。

实际被替换原件的 inode、候选与事务日志在配置成功、工具退出和重启后继续保留，不属于可自动清理的暂存；首版不设置自动到期删除。每次启动也复核已完成事务的原件，若 Xcode 在工具记录成功或退出后仍持旧描述符写入，检测差异并保留双方以供图外合并，不因旧状态为成功而忽略。显式维护仅在确认所有可能持有旧描述符的写入者已退出、外部差异已处理且恢复材料另有备份后清理。验收必须持有旧描述符跨过成功和进程退出，再写入并重启恢复工具，证明内容仍可取回。

### 8.2 失败处理

| 情况 | 终态 | 恢复 |
| --- | --- | --- |
| 权限拒绝、选择取消 | 未应用 | 保留旧图，释放锁与暂存 |
| 目录、版本、供应冲突 | 校验失败 | 指出条件，不改工程 |
| 磁盘不足、生成失败 | 未提交 | 旧 generation 可用 |
| 提交前或替换窗口工程变化 | 冲突退出 | 保存实际被替换原件和候选，图外恢复，不盲目覆盖 |
| generation 落盘但工程未切换 | 旧图生效 | 恢复识别孤立代次，不删旧图 |
| 工程切换后选择未保存 | 提交中断 | 按日志补齐匹配状态或回滚 |
| Git 不可达、认证失败、tag 缺失 | 依赖未就绪 | SwiftPM 重试或图外回滚 |
| 图坏导致菜单不可加载 | 菜单不可用 | 已提交恢复工具在图外执行 |
| 全部渠道关闭 | 主包保留 | 无其他使用者后撤销聚合包引用 |

### 8.3 生命周期

每次配置独立持有 operationId、generation、取消标记、完成锁和上下文。终态、锁释放和恢复记录由引擎消费一次，不依赖窗口可见或对象继续存在。

父插件取消、窗口关闭、工具退出，停止提交前工作；工程切换临界区先完成最小一致状态与日志再退出。重复、晚到 UI 消息不能切换其他代次。锁等待有超时，生成／提交的 watchdog 在实施时按实际任务设置，不共享终态状态。

SwiftPM 下载超时、取消和认证归 SwiftPM，本工具不实现第二个下载器。重启先恢复未完成事务再接受新选择。

| 生命周期 | 责任 |
| --- | --- |
| 初始化 | 活动 generation、选择、日志恢复 |
| 更新 | 汇总所有受管 Target |
| 门禁 | 供应、版本、路径、摘要、代次 |
| 消费 | 工程关联、原生解析、资源输出 |
| 清理 | 仍属本工具的失效 App 输出与本次暂存 |
| 停止 | 提交前取消，提交后与窗口无关 |
| 重启 | 先恢复，再配置 |

## 九、接入、迁移与升级

### 9.1 新用户

1. 添加固定主包 Git 地址与已发布版本，关联 AdWangMaiSDK。
2. 仅主包运行菜单安装主包资源阶段，不增加适配器依赖。
3. 需要渠道时选 Target、渠道和供应方式并应用。
4. 等待解析，必要时 Resolve Package Versions，verify 后构建。

无需填写另外三个地址、编写 Package.swift 或寻找 ZIP。界面展示选择和版本，不暴露事务日志等内部细节。

### 9.2 当前全量 SPM 用户

主包移除旧适配器产品属于产品契约变更。用户明确要求本次仍使用 8.2.4，因此工作树和依赖都按 8.2.4 准备；现有 8.2.4 tag 仍是旧全量快照，本次不覆盖。正式发布前需发布者明确处理这一版本指向，当前不能把旧 tag 视为已迁移的新包。

首次迁移不能依赖尚未能加载的新菜单。先在旧图可用时获取主包发行材料中的独立 MigrationBootstrap 脚本，固定版本与摘要，保存在宿主图外工具目录；可从 Git 材料取得，不要求 ZIP。切换前验证其可执行和可恢复。

顺序为：备份旧产品／资源阶段 -> 图外工具移除旧适配器引用并留快照 -> 更新主包 -> 纯主包解析验证 -> 新菜单恢复渠道 -> 新统一脚本与清单 -> Clean Build Folder 或新输出 -> 链接、资源与广告验收。

首次迁移显式处理旧资源所有权，不使用旧 App 输出证明整改成功。不能把“升级失败后再运行新版菜单”作为唯一恢复方案。

### 9.3 升级、撤销与历史

适配器的主包精确要求可能阻止普通更新。跨主包升级通过图外 CLI 保存选择、暂时解除聚合包引用、更新主包、使用新目录重建；共享旧图的受管 Target 一起处理，失败可恢复旧工程与锁。

同版本增减渠道走普通事务，供应切换走冷构建交接。取消渠道只撤销使用，不删除 SourcePackages 或缓存，本地保留由 SwiftPM 管理。

固定主包历史仍可能包含旧适配器对象，新 tag 工作树精简不等于首次 Git 传输绝对只有主包。不得自动改历史、删 tag 或强推；彻底消除历史传输另行评估迁移。

## 十、改造清单与阶段

### 10.1 修改源头

| 位置 | 工作 |
| --- | --- |
| packager/spm.py | core 与三个 adapter 输出、path 清单、同仓库双版本变体、内置逐文件目录 |
| packager/spm_build.py | 制品构建、版本与架构关系，不因用户选择重编 SDK |
| packager/spm_static_links.py | full／host、Funtee 注入、分类与重复实现审计 |
| packager/spm_templates.py | 主包及按 tag 生成的两种单产品清单、菜单、恢复工具与 README 模板 |
| packager/spm_integration.py | 格式 2、跨包资源名、供应所有权、冷交接、不可变清单 |
| models.py、remote_protocol.py、后台 | 四仓库及双版本字段；适配器变体接受完整 SemVer，主包 SPM 版本沿用三段校验，业务版本保留三段／四段／前导零原字符串；旧任务兼容 |
| 新增目录与客户端模块 | 校验、聚合生成、工程事务、锁验证、恢复；无 SDK 下载器 |
| ConfigureWangMai／伴随工具 | 渠道窗口、计划、取消与完成状态 |
| WangMaiResources／统一脚本 | 新产品识别、唯一执行者 |
| 文档与验证宿主 | 接入、迁移、供应支持表、CI、恢复 |

上述 packager 路径均位于 tools/sdk-packager。仅改发布仓库会被下次打包覆盖，必须修改生成源头。既有 ZIP 导出可留给旧模式，不进入本方案必需流程。

### 10.2 阶段出口

| 阶段 | 工作与出口 |
| --- | --- |
| P0 | 最低 Xcode 窗口、写权限、变体精确解析、同名厂商 SPM 图、工程原件保全、图外恢复实证 |
| P1 | 四仓库双版本拆分、全图名称与依赖闭包、符号审计 |
| P2 | 目录、选择、多 Target、生成、锁验证与幂等 |
| P3 | 不可变文件、工程事务、并发、取消、中断恢复 |
| P4 | 资源、供应交接、Funtee host、真实链接／嵌入 |
| P5 | 图形菜单连接稳定引擎，无网页／手改 |
| P6 | 冷检出、首次迁移、最低工具链、公开发布与回滚 |

按风险轴串行稳定，未关闭问题前不叠加下一轴。P0 后再估工期，拆仓不是全部工作量。

### 10.3 发布与回滚

固定三个适配器的两种版本 tag、目标主包 tag、兼容目录和摘要，在本地镜像／暂存环境完成整组解析、构建与迁移。适配器可能依赖尚未公开的主包 tag，暂存必须提供对应镜像，不能把生产未就绪当成验证通过。

先准备三个适配器的完整／host 不可变 tag，再发布匹配目录的主包 tag，主入口公开时引用均可用。最终用公开地址冷解析和校验后公告；单独一个 adapter tag 不表示整套可用。

确认 tag 包含完整 XCFramework，而非缺文件、失效符号链接或未经验证的 LFS 指针；路径与模块大小写正确，权限和 Git 托管大小限制满足实际发布。历史清理不混入发布。

回滚保留旧 tag、目录、工程、两类锁与 generation，不移动 tag 替换修复内容。

## 十一、行为与异常矩阵

| 入口／状态 | 成功终态 | 异常与恢复 | 保持行为 |
| --- | --- | --- | --- |
| 只用主包 | 无适配器依赖，资源完整 | 权限拒绝不写 | 主 API 可用 |
| 单渠道 managed | 对应仓库 full 产品 | 不可达待解析，可回滚 | 厂商组件完整 |
| 单渠道 host | AdapterOnly 使用宿主 | 版本／符号／资源失败阻止 | 不删除宿主供应 |
| 首次 managed 已有厂商供应 | 阻止重复接入 | 先明确解除旧供应再配置 | 不静默替换宿主 |
| 全选再全不选 | 当前渠道撤销 | 保护其他使用者 | 主包保留 |
| 多 Target | 下载并集，各 App 闭包独立 | 同厂商供应／版本冲突停止 | 不破坏他者 |
| 部分厂商组已装 | 首版阻止混搭 | 先统一整组供应 | 不隐式补第二份 |
| managed／host 互切 | 新输出唯一供应 | 残留标记拒绝破坏性清理 | 宿主资源受保护 |
| 取消渠道同时宿主接管 | 冷交接后旧声明撤销 | 不明所有权则要求新输出 | 不沿用旧清理删新资源 |
| 同配置重跑 | NoChange，摘要不变 | 不叠加对象或 flags | 幂等 |
| 取消、关闭、释放 | 提交前取消，提交后保留 | 晚到不重提交 | 不依赖窗口存活 |
| 外部并发修改 | 实际替换原件也匹配才提交 | 冲突退出留双方内容 | 不静默丢失编辑 |
| 中断 | 日志确定活动代次 | 图外恢复 | 不依赖坏图插件 |
| Git 断网／超时／认证失败 | 待解析 | 原生重试／CLI 回滚 | 不假报成功 |
| CI 冷检出 | 解析、verify、构建 | 缺锁／错 revision 非零 | 无 GUI 补二进制 |
| 跨版本升级 | 受控解绑重建 | 不兼容停止、可恢复 | 不任意放宽版本 |
| nil／空选择／无效 Target | 空渠道合法 | 无效输入失败 | 不改错工程 |
| 最终预检后外部写入 | 不静默丢失编辑 | 以实际原件识别冲突，保留双方 | 可图外恢复 |
| 成功／退出后旧描述符写入 | 原 inode 与日志仍保留 | 重启复核已完成事务并报告差异 | 可取回外部编辑 |
| 广告异步与上报 | 不改变 | 不适用配置状态机 | 单独业务回归 |

## 十二、验收与反事实

### 12.1 依赖、下载和产物

| 编号 | 场景 | 必须直接验收 |
| --- | --- | --- |
| D01 | 全新只用主包 | 无三个适配器依赖，当前 tag 无厂商文件；历史传输另记 |
| D02 | Funtee managed | 只新增 Funtee 仓库，OneAdSDK 与资源一份 |
| D03 | Sigmob host | 版本清单无厂商 Target；与宿主同名厂商 SPM 同时解析成功；App 无第二份库／资源 |
| D04 | 全选后取消 | 链接、嵌入、资源撤销，不以缓存消失判定 |
| D05 | 多 Target | 下载为并集，各 App 内容符合自己选择 |
| D06 | 冷检出 CI | Git 自动恢复二进制，不先用菜单补文件 |
| D07 | 原生锁冲突 | 错 tag／revision 被 verify 拒绝 |
| D08 | 常规 Pods workspace | 从 App＋Pods workspace 构建，主包、host 适配器与供应锁路径正确 |
| D09 | 首次菜单离线生成 | adapter 未检出也可生成准确逐文件清单；联网由后续 SwiftPM 负责 |

### 12.2 链接、资源和运行

Objective-C、Swift 宿主分别验证主模块和适配器入口；每渠道 full／host 检查完整链接输入、定义符号、ObjC 类、动态嵌入、最终资源，不能只看生成文本。Funtee host 用原版 OneAdSDK，证明专用注入引用消除且运行时类仍可用。

验证静态库不被当动态嵌入，隐私 Bundle ID 与资源完整唯一，Framework 内资源位置正确。执行“主包 -> 加渠道 -> 移除 -> 恢复”、供应互切、取消渠道后宿主接管、两个 Target 删除范围和冷交接保护。

静态、构建、模拟器、真机和真实广告证据分别记录。每渠道至少一个支持形式的初始化、加载、展示、关闭；版本影响的其他形式补回归，未覆盖部分明确列出。

### 12.3 故障与反事实

在 generation、日志、工程替换、选择保存、等待解析等边界注入取消、退出、磁盘不足和外部修改；验证最终活动路径及图外恢复。外部写入特别注入到最后预检之后、原子交换之前以及保留原 inode 之后，确认编辑未静默丢失。父插件终止、窗口释放、重复／晚到消息、取消重试、非单调代次均覆盖。

| 人为破坏 | 必须失败的验收 |
| --- | --- |
| 三仓库依赖放回主包 | D01 |
| host 改完整 tag，或清单重新声明未使用厂商 Target | D03 同名 SPM 解析与链接唯一性 |
| 去掉首次 managed 的既有供应门禁 | 已有厂商库／资源被重复接入的验收 |
| 适配器静态合入厂商实现 | 定义符号与重复实现 |
| host 恢复旧 Funtee 注入引用 | 原版库实际链接 |
| 断开资源最终提交 | App 资源摘要 |
| host 或取消接管仍保留旧输出清理路径 | 交接与宿主资源保护 |
| 只冻结清单、覆盖旧代脚本／xcfilelist | 新旧图并存事务 |
| 去掉取消后的代次门禁 | 晚到错误提交 |
| 去掉实际替换原件保全或摘要核对 | 最后预检后并发编辑的恢复保护 |
| 成功后删除原件或跳过已完成事务复核 | 持旧描述符在工具退出后写入的恢复验收 |
| 目录仅保存摘要，删除逐文件路径 | D09 与开启脚本沙箱的真实构建 |
| 改成宿主未提交的本地 Binaries | D06 |
| 移除恢复工具／首次 bootstrap | 坏图恢复 |
| 去掉其他 Target 使用判断 | D05 |

使用结构化清单、工程解析和最终产物，不用宽松跨方法正则、存在关键字或中间 pending 替代行为证明。

发布前依次做需求符合性与代码质量审查，按同一基线一次列出范围问题；返修只复审未关闭问题及直接影响面。公开接口、核心依赖流或证据变化才使最终全量审查失效。

## 十三、证据与源码定位

### 13.1 已核对

- 两仓库分支、HEAD、清单、菜单、资源同步与生成器结构。
- 用户所给 Taku 三个精确版本，外层 Git 结构与内部二进制方式。
- Apple 对 Git 内 XCFramework、path 型 Target 无需 ZIP 的支持。
- 临时资源实验 Funtee -> 主包 -> Funtee 的撤销恢复；不等于新交接已实现。
- SwiftPM 6.3.2 隔离实验：选产品不保证排除同包声明的远程厂商依赖；本方案不依赖该假设。
- 临时 Git 仓库新增三组实测：同 tag 双产品仍与宿主厂商同名 Target 冲突；切到同仓库 host 清单版本后构建并运行得到预期值 43；反事实切回完整清单再次冲突。证据目录 /private/tmp/wm-spm-git-variant-probe-_xty6bax。此为 macOS 纯 Swift 机制实验，不代表真实 iOS XCFramework 或广告通过。
- Traits 实验只解释备选边界，本方案不用 Traits。

### 13.2 实施前待补证据

- 四个公开仓库与最终 tag 的内容、可达、大小、权限；本文地址为目标规划。
- iOS 真实工具链下同仓库版本变体的解析、链接、嵌入、资源闭包；最低版本对预发布 exact tag 的支持。
- 最低 Xcode 伴随窗口、写权限、本地包刷新和脚本沙箱。
- 主包 identity 去重、版本约束与原生锁实际路径。
- Funtee 原版库及各 host 供应形态的构建、广告运行。
- 冷 CI、首次 bootstrap、供应交接与恢复。

这些是发布验收项，不能提前宣称现有菜单已具备。

### 13.3 依据

1. [Taku SPM 集成](https://help.takuad.com/docs/scahWyej)及本文 1.2 精确版本清单。
2. [Apple 二进制包分发](https://developer.apple.com/documentation/xcode/distributing-binary-frameworks-as-swift-packages)。
3. [binaryTarget(name:path:)](https://developer.apple.com/documentation/packagedescription/target/binarytarget(name:path:))。
4. [PackageDescription](https://docs.swift.org/package-manager/PackageDescription/PackageDescription.html)。
5. [Xcode 14 发布说明](https://developer.apple.com/documentation/xcode-release-notes/xcode-14-release-notes)。
6. [SwiftPM #8482](https://github.com/swiftlang/swift-package-manager/issues/8482)：未引用 Target 的全图重名校验问题。

### 13.4 整改前源文件指纹

发布清单的 Support 依赖、ConfigureWangMai 的工程选择、WangMaiResources 的直接产品识别、Tools/integrate.py 的资源与工程安装、Funtee Support 专用符号必须关联整改。实际生成入口为源码 tools/sdk-packager 下的 packager/spm.py、spm_build.py、spm_templates.py、spm_integration.py 与 CLI spm.py。历史 SPM.md 不能替代本次验收。

~~~text
发布 Package.swift
715da070f3b4c93527755c1b027a08defbbb739adc628e7b079ed86abb51bd7d
发布 Package@swift-5.7.swift
9add50c60f5a42d7075eb1237a22dca28bc5a3b1ebbdf8a61e933714895dcc79
发布 Plugins/ConfigureWangMai/Plugin.swift
d04e8bc8fc1fa101f5948942a5926b3ded45d1dcb637a64f3a015d1546495f29
发布 Tools/integrate.py 与源码 packager/spm_integration.py
91782cdfc83cb3adc8419f2f22f45756fc9f8a9e778a48b3486e15038bc19228
源码 packager/spm.py
0c760bf9a88eb7616fed6ad432d0f6d513a0b751309ea6f6ddde63ffa3e85345
源码 packager/spm_build.py
d211f158e6ef27b9c4320cc16a3a8b4964b6eacee450972f8e8a524900ff234a
源码 packager/spm_templates.py
91ecf5c0ca63e117de3631b4193f2cf37955bbc22d11c96295688b227870eeed
~~~

审查开始记录文档和相关代码指纹，结论前复核并发修改；受影响证据变化时只重查影响面，不拼接不同代码状态。

