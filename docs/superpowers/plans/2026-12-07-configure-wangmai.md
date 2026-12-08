# ConfigureWangMai 菜单选配实施计划

> **执行说明：** 用户已明确要求继续实现既定整改文档，按 superpowers:executing-plans 在现有四个目录原地执行，完成后一次独立最终审查；不重复请求设计批准，不提交、不发布、不改已有 tag。

**目标：** 主包接入后运行菜单，选择渠道及 SDK 供应方式，生成真实包依赖和工程引用；宿主模式不声明第二份厂商库，完整模式及主包依赖使用 8.2.4。

**架构：** 主包内置目录，AppKit 选择器由命令插件启动；Python 引擎生成不可变本地聚合包，编辑工程并安装统一资源阶段，SwiftPM 负责拉取 Git。各适配器的 host 清单独立导出为同仓库 8.2.4-host.1 发布快照，业务版本保持 8.2.4。

**技术栈：** SwiftPM 5.7 命令插件、AppKit、Python 3 标准库、既有 OpenStep 解析器、unittest。

**审查后支持边界：** 手工完整XCFramework与可安全核验的显式厂商SPM产品已实现；Pods SDK自动复用未开放，需补充每平台实际解析。不把此功能待办计为已经完成。

**规格：** docs/spm-menu-on-demand-remediation-2026-12-07.md，用户最新明确的 8.2.4 版本要求优先。

## 全局约束

- 复用四个当前目录，保留上轮整理结果。主包 main@2318cb4；三个适配器尚无提交。既有 tag、SDK 二进制和广告业务实现不改。
- 主包和 managed 精确版本 8.2.4；host 为同仓库 8.2.4-host.1 清单变体，清单不声明厂商 Target，不需要 ZIP。
- 目录、文件树、SDK 公共头兼容指纹和厂商必需符号随主包内置。宿主 SDK 兼容未知时停止，不能只信文件名或版本输入。
- 宿主路径需要已接入来源证据；工具不编辑 Pods、不替宿主链接第三方库。一个厂商组件组完整复用，不部分混搭。
- 同工程多 Target 合并渠道，同厂商供应方式／版本不一致则阻止。允许一个受管 App 工程及其 Pods workspace，拒绝多个独立 App 工程混用。
- 所有包源、资源清单和脚本冻结在 generation。独立恢复 CLI 不依赖插件或可解析包图。旧 generation 与实际工程原 inode 不自动删除。
- SDK 下载、缓存、认证交给 SwiftPM；菜单只报告配置已提交，原生解析后 verify 才确认 revision 和依赖图。
- 取消前不提交，临界提交后记录一致终态。原子交换保留实际被替换工程，发现外部编辑进入恢复，不静默丢弃内容。
- 供应交接、取消后宿主接管要求新构建输出；host 不保留厂商资源历史输出声明。

## 本次行为矩阵与证据

| 入口／状态 | 成功终态 | 失败／取消／重复 | 恢复与旧行为 |
| --- | --- | --- | --- |
| 仅主包 | 无适配器包，主包资源完整 | 空选择合法，重复为 NoChange | 保留主 SDK 模块和 API |
| 勾选 managed | 对应 Git exact 8.2.4、产品和资源生效 | 未选仓库无声明 | 失败旧工程可恢复 |
| 勾选 host | 对应 host 版本，仅适配器 | 头／符号／架构／资源／提供方不符则拒绝 | 不删宿主库和资源 |
| 多 Target | 包取并集，产品按 Target | 同厂商冲突拒绝 | 移除不损害其他 Target |
| 重复配置 | 工程和 generation 不重复 | UI 重复消息不产生第二次提交 | 相同内容复用 |
| 取消、关闭、释放 | 提交前无文件副作用 | UI 返回取消／父插件终止无后续提交 | 引擎终态不依赖窗口 |
| 提交前后中断 | 日志能判定活动代次 | 故障注入覆盖每个边界 | 图外恢复；保留实际原件 |
| 最后预检后外部写入 | 不丢失实际原文件 | 冲突退出；成功后旧 FD 晚写也复核 | 不自动删日志／原 inode |
| 资源供应切换／撤销 | 冷输出下唯一供应 | 旧标记拒绝清理，host 无厂商输出 | 原有摘要所有权继续保护 |
| 新检出／CI | 解析 -> verify -> 构建 | 缺锁、错 revision 非零 | 无需 GUI 补二进制 |
| 跨版本与旧图 | 图外解除／迁移／恢复可运行 | 不依赖坏图菜单 | 既有 tag 不覆盖 |
| nil、无效 Target、路径穿越、符号链接 | 明确拒绝 | 不改错工程 | 外部内容不受影响 |
| 广告回调、timer、UI Scene | 不适用 | 本轮不改 SDK 生命周期 | 通过二进制摘要保持 |

## 审查重点

- 未受管的直接或传递 adapter 约束不能被工具覆盖；宿主已有 SDK 时 managed 必须阻止重复供应。
- 资源复制的最终 App、隐私 Bundle ID、借用所有权及冷交接，不能只检查生成字符串。
- 最终原子交换窗口与成功后旧 FD 写入必须保留原件，并能在进程重启后恢复。
- host 的 SDK 存在不等于已经链接；需记录真实提供方和兼容证据，未知情况不得假通过。
- GUI 取消、父进程退出和重复应用不能在用户取消后写工程。

## 任务 1：目录与仅适配器发行契约

**文件：** 新增 Tools/wangmai/catalog.py、Tools/export_host_packages.py、Tests/test_catalog.py；更新 SPMComponents.json 和三个 adapter 元数据。

**接口：** load_catalog(root) -> dict；validate_host(channel, provider_root, project_evidence) -> dict；export_host_packages(output) -> 三个完整、可发布的 host 快照。

- [ ] 写失败测试：host 不能夹带厂商 Target／资源／Funtee 私有注入符号；未知头、缺组件、资源冲突拒绝。
- [ ] 实现目录校验、制品兼容签名与 host 导出，保持适配器字节不变。
- [ ] 验证 host 清单真实解析；反事实恢复厂商声明或注入符号时测试失败。

## 任务 2：工程与事务引擎

**文件：** Tools/wangmai/project.py、transaction.py、engine.py；Tests/test_project.py、test_transaction.py、test_engine.py。

**接口：** plan(project, target_id, choices) -> Plan；apply(plan) -> Result；recover(root, operation_id, action) -> Result。

- [ ] 写真实 OpenStep 工程测试：单／多 Target、增删、供应冲突、非受管依赖保护、NoChange。
- [ ] 生成按渠道的本地包装产品，精确 Git 依赖与不可变 generation；只修改相关工程对象。
- [ ] 工程级锁、日志、原子交换及实际原件保留；注入各边界退出和旧 FD 晚写，反事实去掉门禁必须失败。

## 任务 3：统一资源和锁验证

**文件：** Tools/wangmai/resources.py、verify.py，关联 Tools/integrate.py；Tests/test_resources.py、test_verify.py。

**接口：** resource_plan(catalog, choices) -> spec/files；render_script(spec) -> str；verify(project, selection) -> report。

- [ ] 先测真实临时 App：主包／managed／host、移除、借用保护、冷交接、逐文件输入输出与最终摘要。
- [ ] 复用现有同步所有权机制，扩展真实跨包包装名；新流程使用单一阶段，旧入口不能覆盖新选择。
- [ ] 原生锁识别 project／workspace、核对版本、revision、供应指纹和生成内容；CI 缺失或不符非零退出。

## 任务 4：GUI、插件与无图 CLI

**文件：** Sources/WangMaiConfigurator/Configurator.swift、Plugins/ConfigureWangMai/Plugin.swift、Package@swift-5.7.swift、Tools/wangmai.py；Tests/test_cli.py。

**接口：** GUI 标准输入为 JSON（Target、渠道、既有选择、候选 SDK），标准输出为单个选择 JSON；取消返回 130。插件通过 context.tool 启动工具，由 Python 核心实际提交。

- [ ] CLI 失败测试与 GUI 协议测试；独立 apply／verify／recover／detach／migrate 无需插件。
- [ ] AppKit 三渠道复选与供应选择，host SDK 路径和变更确认；插件传递取消与退出状态。
- [ ] 实际编译 GUI 与插件，验证真实窗口和取消；配置后返回，由 Xcode 解析新依赖图。

## 任务 5：源头与整改文档闭环

**文件：** README、整改文档、发行导出与 SDK 打包器的相关生成入口。

- [ ] 对照 R01–R15 标出已实现、已验证和环境／发布待验收，移除不再适用的 9.0.0 示例。
- [ ] 保证后续生成不会覆盖新工具与插件；旧导出模式保留，不混用元数据格式。
- [ ] 全部定向测试通过后一次完整测试、清单解析、工具编译、真实宿主构建／资源检查和最终独立审查。
- [ ] 不移动 8.2.4 tag，不上传。公开仓库可达、最低 Xcode 和真实广告证据若缺失须明确列为发布门禁。
