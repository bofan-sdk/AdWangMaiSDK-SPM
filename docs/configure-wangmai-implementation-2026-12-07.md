# ConfigureWangMai 实现与整改对照

日期：2026-12-07。范围为四个本地仓库和 SDK 打包器显式四仓库模式。本次没有提交、推送、移动 tag 或部署发布服务。

## 已实现的接入行为

主包依赖、完整适配器版本固定8.2.4。ConfigureWangMai 调用真实 AppKit 选择器；确认后修改宿主 .xcodeproj，写入 WangMaiAdapters 的 Git .package/.product 和按渠道包装产品，再交给SwiftPM下载。只选主包不生成适配器包。

宿主复用选择同仓库8.2.4-host.1版本，其清单不声明厂商Target，导出中不夹带厂商资源。HostVariant是发行模板，不是可直接添加的子包。工具不改宿主Pods或替其链接SDK，先核验实际提供方、完整SDK组、公共头签名、平台/架构、适配器必需符号和资源。

## R01–R15 对照

| 要求 | 实现位置 | 当前证据与边界 |
| --- | --- | --- |
| R01 主包独立 | 主包两份清单、SPMIntegration | 当前工作树只有核心；已有8.2.4历史tag仍全量，公开下载未验收 |
| R02 单一入口 | ConfigureWangMai、WangMaiConfigurator、engine.py | 用户只填主包；工具生成本地聚合包并真实修改工程 |
| R03 菜单选配 | Configurator.swift、cli.py | GUI编译/数值布局通过；自动化桥超时，实际点击不能列为已通过 |
| R04 只声明所选仓库 | package_manifest、不可变generation | 单渠道、并集和撤销测试；未选仓库无声明 |
| R05 同时撤销使用 | project.py、resources.py | Target产品/Frameworks移除与资源矩阵；不删除缓存 |
| R06 宿主复用 | catalog.py、provider_evidence、host导出 | 手工/显式SPM产品；Pods自动复用尚未开放；实际OneAdSDK同名SPM宿主构建通过。唯一实际链接提供方、真实切片/逐架构符号；未审计包装、传递供应和缺平台组合不放行 |
| R07 四Git无ZIP | 四仓库布局、spm_modular.py | 实际制品导出4包成功；无制品服务器要求 |
| R08 共用引擎与源头 | wangmai.py、engine.py、spm_payload | GUI/CLI同引擎；打包器显式four-repositories模式同步新工具；旧默认/网页任务仍保留旧模式 |
| R09 多Target | project.py、apply_many | 并集、独立链接、其他Target保留；同厂商供应冲突阻止 |
| R10 失败恢复 | transaction.py、Operation、CLI | 锁、真实原件inode、事务、冷交接；中断和外部晚写测试通过 |
| R11 冷检出 | Git聚合清单、根目录恢复CLI、verify | 不依赖菜单补本地二进制；原生revision+工作树+制品检查。公开Git冷检出等待发布 |
| R12 宿主保护 | .owner.json、对象快照、摘要借用规则 | 不覆盖非受管脚本/产品；宿主资源不成为工具清理对象 |
| R13 业务不变 | SDK二进制摘要、仅工具/模板修改 | 不改广告业务和SDK字节；真实广告回归尚未执行 |
| R14 版本一致 | 固定8.2.4、目录、verify | 版本范围、revision、真实checkout内容、不可变代次；跨版本detach/restore与bootstrap迁移已实现 |
| R15 资源/隐私 | 自包含统一脚本、逐文件xcfilelist | 两个实际模拟器构建最终App资源检查通过；Archive/真机待验收 |

## 代码与文件职责

- Plugins/ConfigureWangMai/Plugin.swift：真实同步 XcodeCommandPlugin，查找伴随工具，传递Target和父PID，处理取消/退出。
- Sources/WangMaiConfigurator/Configurator.swift：选择Target、三渠道勾选、供应方式、SDK目录与应用确认。
- Tools/wangmai/：catalog/release、project、transaction、resources、engine、verify、migration、cli分离职责。
- Tools/wangmai.py：开发/CI入口；首次应用前复制完整版本化内核到宿主，坏图时仍可执行recover。
- Tools/integrate.py：旧入口仍能处理未选配的主包，不能覆盖新版渠道配置；资源函数兼容旧调用并支持真实跨包包装名。
- 三适配器 HostVariant/：纯适配器模板，支持导出同仓库host发行快照，不创建Git子仓库。
- SDK源码 tools/sdk-packager/packager/spm_modular.py 与 spm_payload：新模式生成4包、菜单、兼容目录和host模板。旧模式不受影响。

## 事务与资源判断

工程级锁只能协调本工具，因此提交使用Darwin原子交换保留实际被替换inode。最后预检后外部写入进入冲突，实际原件和候选都保留；成功退出后仍保留原件，下一次运行会检测旧FD晚写。恢复必须匹配活动文件，不能盲目覆盖外部编辑。

资源脚本由一个阶段执行。输入输出来自内置逐文件目录，不需要在首次运行时先下载adapter。host不复制厂商资源，不保留其输出路径；供应交接或移除后要求干净输出。未被工具拥有的同内容资源只借用，不进入删除清单。旧代次/恢复内核不自动清理。

菜单和CLI仅报告配置已应用。SwiftPM随后解析/认证/下载，verify对照原生锁、真实Git HEAD、工作树和制品摘要后才记为verified。原生锁仍由SwiftPM维护。

## 审查后的补充约束

- 主包必须为精确8.2.4，且产品来自指定仓库并实际链接。
- host每个组件只能有一个提供方；SPM绑定实际checkout与原生revision，保留标准SwiftPM沙箱。沙箱不可用即拒绝核验，不无沙箱执行第三方清单。
- 首版暂不自动复用Pods供应的SDK：仅扫描xcconfig不能证明各平台真正链接的切片，因此Pods host返回未证明并拒绝提交。R06的手工/显式SPM部分已实现，Pods部分仍需补充实际解析链路；常规Pods workspace的工程定位与锁文件处理已实现。自定义配置、BUILT_PRODUCTS_DIR包装二进制、未知-l包装库与未审计SPM包装闭包也拒绝。
- 资源门禁读取最终App中实际managed清单，覆盖跳过中间构建；同渠道跨Target宿主二进制指纹必须一致。
- 校验完整发行/生成文件集合，SPMIntegration纳入摘要，SPMComponents单独核对；变更无关渠道保留历史revision。
- 恢复记录交换与控制文件的子阶段，重复中断可重试；归档晚写确认不倒退当前工程。启动器切换和升级快照纳入事务，首次配置取消清除本次代次、内核与owner；工程锁文件可保留用于协调。

## 已取得的集成证据

- 客户端56项测试（含审查新增的供应、非单调资源、恢复、升级和元数据场景）；打包器完整645项已通过，最终模板同步另做定向检查与实际导出。
- 原制品18棵目录、1260个文件与拆分前摘要一致。8份真实SwiftPM清单解析通过。
- 当前Xcode26.5：AppKit选择器实际编译成功，700×200三行控件无越界/相交。
- 使用真实XcodeProjectPlugin模块编译插件成功；同步协议已按实际SDK修正。
- 当前iOS26.5模拟器：三渠道managed构建成功，App根目录有主包、XrsImage和两份Wind隐私bundle；嵌套副本清理后没有同名重复。
- 当前iOS26.5模拟器：宿主以独立SPM产品提供OneAdSDK，只添加Funtee host适配器，构建成功；FTSDKConfig只一份，XrsImage由宿主提供且不在旺脉managed/borrowed清单。
- 三渠道同时host的iOS构建也通过：Funtee/趣盟/Sigmob适配器类分别4/5/6，FTSDKConfig、WindAds、WindFoundationSDK各一份，趣盟仅一个Framework；三份宿主资源均不归旺脉管理或借用。
- iOS夹具仅在临时目录将远程Git声明映射到本地真实制品，证明依赖/链接/资源链路，不代表公开tag或网络下载已通过。
- 厂商二进制有原始构建机.pcm调试路径等警告。为保持SDK字节不变，没有通过改SDK消除这些警告。
- 原生窗口自动化连接超时，两次临时选择流程均被取消并返回130；未把这项标为点击通过。

临时证据在 /private/tmp/wm-spm-menu-implementation-x1sdtwyd，长期验收以仓库测试、最终审查和本记录为准。

## 独立审查结论

按完整需求矩阵完成一次全面审查，之后仅复核未关闭问题及其直接修改范围。已修复供应来源/唯一性、跳过中间构建与pending资源交接、完整元数据集合、可重试恢复、升级快照和取消所有权问题；最后一个趣盟非类符号重复供应检查已通过定向复核。当前已支持范围内没有未关闭的审查问题。Pods自动复用保持未开放，不能把此边界写成已实现。审查为静态复核，构建与测试证据由主执行者取得。

## 发布前仍需处理

1. **8.2.4版本指向：** 已有tag仍旧全量。本次按用户要求固定8.2.4实现，不擅自覆盖tag。发布者需明确处理这一冲突，否则公开SDK不能据此正常拉取新拆分包。
2. **发行host快照：** export_host_packages.py可导出完整快照，但尚未发布三个8.2.4-host.1 tag。先准备适配器两种版本，再公开主入口与匹配目录。
3. **真实菜单与最低工具链：** 当前编译和布局通过，CUA超时导致实际点击/信任/写权限/自动刷新未完整验收；Xcode14最低环境未运行。
4. **更多供应形态：** 实际构建已覆盖三渠道同时host及同名厂商SPM产品；实际菜单中的安全清单解析、真实Pods workspace与原版厂商包仍需验收。Pods SDK自动复用是尚未实现的供应形态，需补充平台解析与资源证明；不能只靠文件名猜测。拒绝未审计包装库是首版边界，不能对外宣称任意宿主依赖都能自动复用。
5. **真机/Archive/广告：** 还需真机架构、Archive隐私/资源、初始化加载展示关闭等业务回归。
6. **发布流水线：** 新CLI四仓库模式已加入源头；网页/远端任务模型仍旧模式，未改正在运行的任务或部署。若用于内部网页发布，还需单独接入新模式并部署。源SDK仓库原有.gitignore排除了整个/tools，普通SDK提交不包含此次打包器改动；需随打包工具归档／部署交付。

以上同时包含发布验收／部署和Pods供应形态的功能待办；当前实现不能描述为全场景正式发行已完成。
