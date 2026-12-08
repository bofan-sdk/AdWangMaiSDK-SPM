# AdWangMaiSDK-SPM

主 SDK 固定 Git 入口，二进制直接放在仓库。SDK 业务版本和主包版本均保持 **8.2.4**。

## Xcode 菜单接入

1. 添加本仓库，选择精确版本 `8.2.4`，将 `AdWangMaiSDK` 产品关联到 App Target。
2. 在宿主工程上运行 `ConfigureWangMai`，允许写入工程，然后点 Run。菜单只准备独立配置器，完成后立即结束，并在输出中给出 `.app` 路径。
3. 在 Finder 中打开工程目录的 `WangMaiIntegration/Configurators/<代次>/配置旺脉SDK.app`。核对窗口显示的工程和 App Target，勾选 Funtee、趣盟或 Sigmob，选择“由旺脉提供 SDK”或“复用宿主 SDK”。多个 App Target 时先选择一个；全不选只配置主包。
4. 复用时选择已接入 SDK 与资源的完整目录。配置器会核对宿主供应、公共头、架构、必需符号和资源；未知组合会拒绝应用。
5. 确认后，工具添加本地聚合包与对应产品引用，Xcode 负责拉取所选 Git 仓库。必要时运行 Resolve Package Versions。

Xcode 命令插件的沙箱限制窗口服务，因此菜单不直接弹出选择窗口，也不等待用户选择。独立配置器由用户双击启动，应用后显示结果；取消不会在提交前修改工程。`WangMaiIntegration/Configurators/` 为本机生成的应用，加入宿主的 Git 忽略规则即可。配置器需保留在生成位置；移动或复制工程、更新主包工具后，重新运行菜单生成配置器。

首次访问“文稿/Documents”等受保护目录时，macOS 可能请求文件夹访问权限，点击“允许”后继续。首个选择窗口最多等待 15 秒启动；窗口出现后可不限时选择。若系统拒绝终止仍在运行的签名进程，取消最多等待本次签名剩余的 20 秒期限；未发布的暂存目录会保留并在错误中显示路径。

取消渠道或切换供应方式时，按提示执行 Product > Clean Build Folder 或使用新构建输出，避免旧资源所有权记录影响宿主。配置成功与下载／构建成功分别判断。

菜单要求 Xcode 14／SwiftPM 5.7 及以上。当前已在 Xcode 26.5 编译选择器与真实 XcodeProjectPlugin 分支，并完成本地映射 iOS 构建；最低工具链和真实菜单点击仍需发布验收。

## 三个适配器仓库

| 渠道 | 仓库 | 完整产品 | 仅适配器产品 |
| --- | --- | --- | --- |
| Funtee | https://github.com/bofan-sdk/XAdFunteeSDKAd-SPM.git | XAdFunteeSDKAd | XAdFunteeSDKAdAdapterOnly |
| 趣盟 | https://github.com/bofan-sdk/XAdQMAd-SPM.git | XAdQMAd | XAdQMAdAdapterOnly |
| Sigmob | https://github.com/bofan-sdk/XAdSigmobAd-SPM.git | XAdSigmobAd | XAdSigmobAdAdapterOnly |

完整供应依赖精确版本 `8.2.4`。仅适配器使用同仓库的 `8.2.4-host.1` 发行快照，业务 SDK 仍为 `8.2.4`；该快照不声明厂商 Target。仅换产品而保留厂商 Target 可能在 SwiftPM 解析阶段就重名，因此两种模式使用不同清单版本。

同一工程各 Target 可选择不同渠道；同一厂商的不同供应方式不可混用。首版不支持部分组混搭，例如只复用 WindFoundation 而另外补一份 WindSDK。

## CLI 与 CI

```bash
# 完整供应；参数是渠道，不是制品地址
python3 Tools/wangmai.py configure --project MyApp.xcodeproj --target MyApp \
  --channels funtee:managed sigmob:managed

# 宿主 SDK 复用，不替宿主链接或复制厂商资源
python3 Tools/wangmai.py configure --project MyApp.xcodeproj --target MyApp \
  --channels funtee:host --host-sdk funtee=/path/to/vendor

# 仅主包
python3 Tools/wangmai.py configure --project MyApp.xcodeproj --target MyApp --channels

# Xcode／CI 解析之后，核对真实 Git revision、文件与供应证据
python3 Tools/wangmai.py verify --project MyApp.xcodeproj \
  --checkouts /path/to/SourcePackages/checkouts
```

常规 CocoaPods workspace 可加 `--workspace MyApp.xcworkspace`。原生锁应使用实际生效的那一份。CI 顺序为准备宿主原有依赖、解析 SwiftPM、verify、构建；提交工程、WangMaiIntegration 的活动代次、选择、两类锁与恢复工具，不提交临时事务、缓存和锁目录。恢复原件保留在本机事务目录，不自动清理。

支持经过签名核验的完整 XCFramework 组件组，要求当前 Target 的唯一链接与资源供应证据。显式厂商 SPM 产品还需安全解析实际清单；不能启动 SwiftPM 沙箱时停止核验。首版暂不自动复用 Pods 供应的 SDK；须补充各平台实际链接切片与资源解析后再开放，当前会拒绝应用。

首版会拒绝无法审计的普通第三方包装包／传递依赖、BUILT_PRODUCTS_DIR 包装库、自定义 xcconfig、条件化或加工后的 Pods 搜索路径等输入；这些工程需要补充供应闭包支持后再接入，不能仅靠勾选跳过检查。单 Framework／.a 平台不足、未知版本与部分组件混搭也会拒绝；工具不运行 pod install。

## 无法加载插件时的恢复与升级

首次应用前会在宿主复制独立入口 `WangMaiIntegration/Tools/wangmai.py`，它不依赖 Xcode 包图。每次配置保留实际被替换的工程 inode、候选和日志；不能自动删除事务或旧 generation。

```bash
python3 WangMaiIntegration/Tools/wangmai.py status --project MyApp.xcodeproj
python3 WangMaiIntegration/Tools/wangmai.py recover --project MyApp.xcodeproj \
  --operation <错误中显示的事务ID> --action rollback

# 升级前解除全部托管渠道，保留选择快照；更新主包后用新版工具恢复
python3 WangMaiIntegration/Tools/wangmai.py detach --project MyApp.xcodeproj
python3 Tools/wangmai.py restore --project MyApp.xcodeproj

# 旧全量工程须在切换包图前，先取得本版工具并在图外迁移旧产品
python3 Tools/wangmai.py migrate --project MyApp.xcodeproj
```

旧 Python 资源入口 `Tools/integrate.py` 和 `WangMaiResources` 仍供未使用新选配的纯主包工程使用。旧入口不能覆盖新选配配置。新版统一资源阶段存在时构建插件让路，不产生两份资源。

## 发布准备

选配工具更新后，需要刷新发行目录摘要并同步打包模板，再随主包发布。接入以远端 tag 中的实际内容为准；同名 tag 改指时，本机 SwiftPM 仍可能保留原提交的版本指纹和缓存，需要定向刷新。verify 会拒绝旧全量清单或被改过的检出冒充新制品。

```bash
# 从四个已准备的本地仓库刷新目录与 host 模板
python3 Tools/export_host_packages.py --refresh-catalog
# 输出纯适配器发行快照，不覆盖已有目录，不创建或移动 tag
python3 Tools/export_host_packages.py --output /path/to/new-host-output
```

SDK 打包器新增 `--layout four-repositories` 模式，完整工具源模板位于其 `packager/spm_payload`。旧默认／网页任务仍为旧模式，发布者需明确选择新模式；未改正在运行的服务或发布任务。SDK 源仓库原有 `/tools` 忽略规则会排除打包器，普通 SDK Git 提交不会携带此次工具改动；需通过打包工具归档／部署一并交付，新模板可由本仓库的 `Tools/sync_packager_payload.py` 再同步。

详细实现、验收与剩余项见 docs/configure-wangmai-implementation-2026-12-07.md，设计基线见 docs/spm-menu-on-demand-remediation-2026-12-07.md。
