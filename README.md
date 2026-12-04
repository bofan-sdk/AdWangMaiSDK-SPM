# AdWangMaiSDK Swift Package

在 Xcode 的 Add Package Dependencies 中添加本仓库，再把需要的产品添加到 App Target。仅使用主 SDK 时选择 `AdWangMaiSDK`。接入 Funtee 时选择 `XAdFunteeSDKAd`，它会自动引入主 SDK 和 OneAdSDK。实际可选产品以当前版本为准。

## 每个 App Target 任选一种接入方式

| 方式 | 首次配置 | 后续维护 |
| --- | --- | --- |
| Xcode 菜单（推荐） | 在项目导航栏右键蓝色宿主工程，选择 `ConfigureWangMai`，选中 App Target，点击 Run，并按提示允许写入工程 | 提交工程和生成的 xcfilelist。升级 SDK 或增减适配器后重新运行 |
| Python | 在宿主工程目录运行下面的命令 | 与菜单共用安装器，可在 CI 中运行。升级 SDK 或增减适配器后重新运行 |
| Xcode 构建插件 | 在 App Target → Build Phases → Run Build Tool Plug-ins 点 +，添加 `WangMaiResources`。首次按 Xcode 提示信任插件 | 插件按当前 Target 直接依赖的产品生成根目录资源，随构建更新 |

```bash
python3 "/实际的包检出路径/Tools/integrate.py"
```

包检出路径可以在 Xcode 的 Package Dependencies 下右键本包，通过 Show in Finder 查看。多工程或多 App Target 时可指定 `--project MyApp.xcodeproj --target MyApp`。通过其他产品间接引入 SDK 时使用 Python 的 `--adapters XAdFunteeSDKAd` 显式指定所需适配器。菜单和命令会自动配置 `-ObjC`。资源插件的自动链接支持范围见包内 `SPMIntegration.json` 的 `automaticLinking`，其余产品沿用宿主的 `-ObjC` 设置。

主 SDK 的隐私清单位于 SwiftPM 资源包顶层。带独立 Bundle ID 且需要出现在 App 根目录的其他厂商资源请使用菜单或 Python，以保留唯一的 Bundle ID。

Xcode 14 及以上支持菜单和构建插件。使用较早的 SwiftPM 5.3 及以上工具链时可选 Python。既有工程升级后可以继续使用原来的命令和资源阶段。两种配置同时存在时，已有脚本负责复制资源。要切换为单独的构建插件，请在移除该 Target 的“XAdSPM 自动资源”阶段后执行一次 Clean Build Folder。

Funtee 通过 App 根目录的 `XrsImage.bundle` 读取图片。只勾选产品还需完成表中的任一项配置。插件方式为了兼容既有脚本的资源包装，App 中会同时保留嵌套副本。
