# ConfigureWangMai 实施事实记录

主计划：docs/superpowers/plans/2026-12-07-configure-wangmai.md。

- 用户明确继续实现菜单＋自动添加 Git 仓库依赖＋宿主 SDK 复用；版本主包／managed 为 8.2.4，host 同仓库发行标识 8.2.4-host.1，业务版本仍8.2.4；禁止改现有tag、提交或上传。
- 工作位置四个现有目录；主包main@2318cb4，三adapter无HEAD。上轮拆包更改保持，目录已有大量预期删除，不可git reset/clean。
- 当前任务证据目录 /private/tmp/wm-spm-menu-implementation-x1sdtwyd；上轮完整二进制基线 /private/tmp/wm-spm-four-layout-cchyv950/baseline.json，备用原文件在该目录backup/。
- ccc 当前根已初始化，m/mm映射cpp，Binaries排除；MCP socket runtime需与 /private/tmp/cocoindex-code-runtime-AdWangMaiSDK-SPM-8f54cc82a215 对齐。MCP搜索已成功，后续改动稳定后只刷新一次。

## 已完成模块与定向证据

- Tools/wangmai/common.py、catalog.py、release.py；Tools/export_host_packages.py。已生成三个 adapter/HostVariant 模板（未发布）。目录 schema2，实际SDK公共头和必需符号契约。3项 test_catalog 通过；host导出不带vendor和私有注入符号。
- Tools/wangmai/project.py：沿用OpenStep parser局部编辑；真实package/product/framework/资源阶段、保护非受管adapter。3项 test_project 通过。
- Tools/_project_settings.py 的 Node 新增 key_spans，按精确语法范围删除键，不用rfind猜测键位置。
- Tools/wangmai/transaction.py：工程级锁、Darwin renameatx_np RENAME_SWAP 实测、实际旧inode保留、日志、finish/rollback。4项 test_transaction 通过，包括最后预检后外写和成功后旧FD晚写。
- Tools/wangmai/resources.py：嵌入式自包含脚本、跨包真实包装名、逐文件沙箱清单、内容校验、冷交接。Tools/integrate.py 的 sync_resources增加extra和真实wrapper名，旧调用保持默认。5项 test_resources通过。
- Tools/wangmai/engine.py：生成按Target产品及全工程渠道并集、不可变generation、共享root图外版本化CLI、预检host SDK实际提供方、SDK头/符号/资源。5项 test_engine通过。修复“主包->加SDK->回原选择”误复用旧代次清冷门禁，已有失败后通过证据。
- Tools/wangmai/verify.py和cli.py、Tools/wangmai.py已写；test_verify/test_cli在session19359执行，需要取最终输出。
- GUI Sources/WangMaiConfigurator/main.swift 已写，AppKit三行checkbox/供应模式/SDK目录/Target选择/确认；--validate-layout数值检查。Package@swift-5.7.swift新增exe和plugin依赖，插件改异步子进程取消。首次编译在session66514，需检查输出；注意manifest的plugin初始化括号可能多一个。

## 未完成与已知需检查

1. 完成GUI实际编译、布局验证、真实窗口/取消验证，实际Xcode插件API编译/调用证据。
2. CLI引用migration.detach尚无该模块；需实现图外detach（升级）、bootstrap/migrate旧图恢复入口。
3. transaction在prepared/aborted且最终外部修改发生但未swap时rollback目前可能拒绝；应按实际原inode角色判断，并补失败后修复测试。
4. 补充unknown SDK/缺组件/不兼容头、跨Target混合供应、未受管传递SDK约束等异常与反事实检查。
5. verify的真实Git夹具测试待收尾。catalog.core.files与managed/host.files是早期快照，代码稳定后必须最后重新 --refresh-catalog；之后复验source fingerprints/host清单，避免旧快照假通过。
6. 旧 Tools/integrate.py CLI不能允许覆盖新配置多渠道资源，需guard。
7. 源SDK打包器生成入口未修改（路径 /Users/wangmai/Documents/code/wm_sdk/ios_tomm_sdk/tools/sdk-packager），需完成同步集成或在对照表明确剩余；不能声称以后生成会保留新功能。
8. 更新README/整改文档R01-R15对照、8.2.4要求、菜单/host/CI/恢复使用；旧文档大多状态还写未实现。
9. 集中一次完整 unittest discover、5+host清单解析、真实当前Xcode GUI/插件及本地映射宿主构建/资源证据；最低Xcode14/远程发布/真实广告无环境不能假称通过。
10. 所有稳定后一次独立最终需求/质量审查，适用executing-plans要求允许派 fresh reviewer；不能提前派或多轮重复全量。最终核对SHA并发/二进制未变。

## 实施判断

- 使用用户已批准设计直接执行，没有要求再次批准。沿用现有四目录，不建worktree、不动git分支。
- SDK复用不按文件名信任，当前实作支持完整已验证XCFramework；单framework/.a只有device slice，默认双平台契约会明确拒绝，文档需如实写支持边界。头签名+所需符号强校验；SDK完整组及资源都需存在并有宿主链接/Pods/SPM供应证据。
- 主包已有8.2.4tag是旧全量，不能擅自覆盖。新verify会用原生revision和已解析文件内容识别旧tag。当前只能本地验证实现，正式发布仍需用户处理tag/版本指向，最终须明确披露。
- 所有生成脚本/xcfilelist冻结代次，保留旧generation和事务原inode不自动删除。

## 最新进展（续接以此为准）

- verify/CLI原5项均通过；Engine新增Owner保护与旧integrate覆盖保护已红后绿；Host公有头不兼容检查通过。
- Engine已有apply_many；migration.py提供detach/restore/migrate，2项迁移测试通过，detach在Core引用已变9.0.0时也可图外解除，并保留升级选择快照。
- 新owner协议 .owner.json 防止覆盖非SDK的同名工具目录；恢复内核改为临时目录完整写入后rename，旧内核不改。
- transaction已用candidateInode区分未swap中止，预检外部修改可安全结束rollback；新增测试通过。
- GUI源改名 Sources/WangMaiConfigurator/Configurator.swift，@main+@MainActor，真实swift build成功。--validate-layout已运行通过（700x200，3行无越界/重叠）。
- 原生CUA识别无bundle的exe失败，随后临时.app调用getApp卡403秒并报expired node_repl continuation。已正确发browser-complete，已通过SIGTERM取消2个仅临时App工程的GUI流程，两者退出130；未点击应用，不得宣称实际点击通过。暂不继续CUA长调用。临时.app仅测试外壳，生产UI代码不依赖它。
- verify补上PBXFrameworks真实链接、资源阶段、-ObjC、project本地包引用和Git工作树干净检查；新“声明但断开链接”测试先失败后通过。
- 当前源打包器初次只读检查确认HEAD仍f585f14，spm.py export_package 243-384仍旧全量；spm_templates.py常量旧菜单，CLI spm.py只有旧单仓模式。下一步需把新payload落到源packager并给显式四仓库导出入口，保留旧模式。新模式按用户只支持8.2.4，不能暗自变9。
- 尚未做全部测试/最终refresh catalog/host实际清单解析/真实iOS本地映射构建/插件XcodeProjectPlugin分支编译/最终独立审查。没有代理在做当前实现或最终审查，不要把此前layout_review的结果当新代码审查。

## 2026-12-07 最终返修事实

- 已实现CLI/GUI/插件、图外迁移和恢复、实际链接/原生revision/完整制品集合核验、跨代次资源门禁；当前准备最终同步。
- GUI和真实Xcode插件API编译通过；窗口自动化403秒超时，未当作点击通过；最低Xcode14仍未验收。
- 已有三渠道managed、Funtee host、三渠道同时host三个本地映射iOS构建通过，最终App厂商类一份、宿主三份资源不在旺脉所有权内；非公开Git/真机/广告证据。
- 客户端原35项与首轮返修50项通过；新增元数据/取消/跨名合包/pending-only交接后最终56项，最终结果以client-tests-final-delivery.log为准。源packager645项通过；最终模板同步后只重跑受影响modular测试和实际四仓库导出。
- 源spm.py新增--layout four-repositories；packager/spm_modular.py+spm_payload生成4仓及host模板。源/tools原被Git忽略，普通SDK提交不含这些改动，需随工具归档部署；未改旧网页/远端流水线。
- 最终审查发现13项，已按供应、资源、验证、恢复与迁移轴修正，后续仅复核未关闭范围。最新4项修复：Pods未取得逐平台解析，删除成功分支并明确暂不开放；跨名字手工/SPM二进制命中当前vendor符号直接拒绝；冷交接使用managed∪pending.managed；取消只清本操作明确记录且inode一致的创建路径，不删除原有/第三方新空目录。
- R06当前只实现手工完整XCFramework与安全核验的显式SPM，Pods自动复用仍是功能待办；不能声称原方案所有供应形态全部完成。未审计包装/传递供应拒绝。
- 主包/managed保持8.2.4，host业务同版本、发行tag8.2.4-host.1。现有8.2.4旧全量tag未动；没有提交、暂存、推送或部署。

- 独立审查所有已支持范围内的问题已关闭；末项跨名趣盟非类符号采用类与必需符号并集检测，新增用例先失败后通过。Pods成功分支已删除，不能再宣称支持自动复用Pods。最后同步与验证结果补在下方。

## 最终验证

- 客户端最终56项通过，client-tests-final-delivery.log；源打包器完整645项先前通过，最终payload的3项定向验证与final-generated-repositories实际四仓库导出通过。
- 8份最终发行清单解析通过；1260个SDK/资源文件摘要不变，最终release catalog与当前源码匹配。
- 使用最终导出模板、标准SwiftPM沙箱重新应用三渠道host后构建成功（10.2秒）；App/嵌入趣盟Framework中厂商代表类及趣盟非类符号各一份，适配器类4/5/6，宿主三份资源摘要一致且不归旺脉所有权。
- 独立审查末项已关闭；无未关闭的已支持范围内审查问题。公开tag、实际菜单点击/最低Xcode、真机/Archive/广告、Pods自动复用和网页发布流水线仍按实现对照文档列为待办。
