# Phase 0 审计交付

STATUS: PASS（仅本轮有界审计的交付标准）  
PHASE: 0  
IMPLEMENTED: 审计记录、证据清单、能力拆解与实现建议；产品功能 NOT_STARTED。  
TESTED: 本机版本/元数据、公开固定提交静态核对、原设计包 18 项 hash、7 个合成 schema 样例及负例。  
NOT_RUN: 宿主集成、安装/卸载、科学 kernel、连接器 live、模型、远程算力、浏览器 E2E、对标评估。  
REUSE_DECISIONS: 采用 DSH 原生扩展；社区代码逐文件候选，专有/来源不明实现不进入发行源码。  
RISKS: DSH 版本差异、Host 插件权限、数据出口、第三方来源及尚未运行的科学/模型测试。  
NEXT_PHASE: 用户另行授权后，按明确范围执行 Phase 1；当前停止。

推荐原生独立插件：借助 DSH 已有扩展能力实现科学服务，社区 dsh-science/OpenScience 仅作参考与逐文件复用候选。这个选择基于接口、代码行为和许可证据；没有做兼容性或性能实测，不能称已经与 Claude Science 效果相当。

关键结果：本机 DSH 0.1.1-rc.2；官方审计固定源码为 0.1.7-rc.2。OpenAI 科研插件仍标 Proprietary。Anthropic marketplace 与完整 Claude Science 不同。dsh-science 的复现工具返回步骤、评审工具只归档。OpenScience 有明确第三方来源风险。DMG 只读挂载被拒，内部保持 UNKNOWN，未绕过访问限制。

## 要求的九项交付

1. [ENVIRONMENT_AUDIT.md](../audit/ENVIRONMENT_AUDIT.md)
2. [SOURCE_ACCESS_MATRIX.md](../audit/SOURCE_ACCESS_MATRIX.md)
3. [LICENSE_REUSE_MATRIX.md](../audit/LICENSE_REUSE_MATRIX.md)
4. [REFERENCE_DESIGN_MAP.md](REFERENCE_DESIGN_MAP.md)
5. [DSH_EXTENSION_VERIFICATION.md](DSH_EXTENSION_VERIFICATION.md)
6. [GAP_ANALYSIS.md](GAP_ANALYSIS.md)
7. [IMPLEMENTATION_BACKLOG.md](IMPLEMENTATION_BACKLOG.md)
8. [DECISION_LOG.md](DECISION_LOG.md)
9. [EVIDENCE_MANIFEST.json](../audit/EVIDENCE_MANIFEST.json)

[PROJECT_STATE.json](../PROJECT_STATE.json) 已更新；原文保留在 audit/PROJECT_STATE.before.json。设计状态及 ACCEPTANCE_POLICY 仍为 PROPOSED。

Phase 1 建议只完成：锁定宿主与隔离 profile → 原生打包安装 → doctor/project_open/一个真实本地工具 → 拒绝/失败/取消 → 浏览器重放 → 卸载清理。主要风险是 DSH 版本漂移、Host 插件权限、数据出口与第三方来源；具体测试、停止条件和后续完整能力见待办。
