# 设计差距与路线建议

2026-09-26，Asia/Shanghai；证据获取时间以 EVIDENCE_MANIFEST.json 为准。

**推荐：DSH 原生独立插件。** 不把 dsh-science 或 OpenScience 作为整体运行依赖；有价值且许可清楚的局部实现保留为未来 ADAPT_WITH_NOTICES 候选。当前没有产品源码，只有设计包、审计材料和审计辅助脚本。

## 三条路线比较

| 路线 | 证据与收益 | 主要成本 | 本轮判断 |
|---|---|---|---|
| 原生独立插件 | DSH 已有注册、权限、session/job/subagent/client 扩展；可以只实现科学领域服务 | 需自建可信执行、证据/成果、复现与审查；科学功能要分阶段完成 | **推荐**；架构可行性有静态依据，runtime 兼容仍待 P1 |
| 依赖社区 dsh-science | MIT、现成研究状态/成果/远程工具及测试文本 | 旧版本集成依据；执行可信度与边界缺口；耦合额外路由依赖 | 当前不推荐整体依赖；未执行兼容测试，因此不声称“不兼容已复现” |
| 局部复用后独立实现 | 可吸收锁/hash、环境/进程身份、receipt availability 思路 | 逐文件权利来源、依赖裁剪和重新验证；OpenScience 深度绑定 Bun 与自身框架 | 作为后续代码层优化选项；当前没有足够证据承诺可直接复用的生产组件 |

## 关键差距

| ID/优先级 | 已观察事实与推断 | 影响与下一步 |
|---|---|---|
| G01 P0 | 本机 0.1.1-rc.2 vs 审计源码 0.1.7-rc.2；`local-versions.json` | 选独立锁定环境，保留生产 DSH；P1 验证包而非仅源码加载 |
| G02 P0 | [artifact_reproduce](https://github.com/biociao/dsh-science/blob/23767ab2f8d7bcf84a0820daa4c6ae79549da000/engines/artifact-registry.mjs#L533) 只返回步骤 | 缺真实复跑；独立 executor + C03/C04/C08 |
| G03 P0 | [research_review](https://github.com/biociao/dsh-science/blob/23767ab2f8d7bcf84a0820daa4c6ae79549da000/engines/research-loop.mjs#L593) 接收 verdict 并归档 | 缺独立 reviewer 执行保证；将“保存意见”和“完成审查”分开 |
| G04 P0 | [hardlink](https://github.com/biociao/dsh-science/blob/23767ab2f8d7bcf84a0820daa4c6ae79549da000/engines/artifact-registry.mjs#L132) 相同文件版本硬链接；输入缺失在 178–189 行被忽略 | 静态风险：可写版本可能共享 inode，缺输入不能认证复现；P2 修改新版本/缺输入负例，不声称本轮已复现漏洞 |
| G05 P0 | [root resolution](https://github.com/biociao/dsh-science/blob/23767ab2f8d7bcf84a0820daa4c6ae79549da000/engines/core.mjs#L114) + [direct spawn](https://github.com/biociao/dsh-science/blob/23767ab2f8d7bcf84a0820daa4c6ae79549da000/engines/remote-compute.mjs#L33) 使用本地 fs/child_process | 需绑定显式项目与真实路径/符号链接策略；审批存在不等于进程网络/FS 已隔离 |
| G06 P0 | DSH [base defaults](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/bundle/base/README.md#L45) 的 OTel 与 session-log 分离 | Prompt、日志、反馈分别列出数据面，P1 验证零未授权出口；敏感数据支持不得提前宣称 |
| G07 P0 | 04 候选契约和 schema 只验证结构 | Project、TaskGraph、EnvironmentSpec、KernelSpec、ReviewRecord、Grant、预算 ledger 等没有完整冻结 schema；后续关系、权限、迁移需服务验证 |
| G08 P1 | [bundle test](https://github.com/biociao/dsh-science/blob/23767ab2f8d7bcf84a0820daa4c6ae79549da000/test/verify-bundle.sh) 注明 0.1.0-rc.6，打包后实际安装的是改写依赖的 git+file 副本，并以日志缺少错误判断 boot | 上游测试不是本项目打包安装验收；P1 真 tarball、ready 握手、实际工具调用、浏览器/卸载，失败不得吞掉 |
| G09 P1 | [model-tier](https://github.com/biociao/dsh-science/blob/23767ab2f8d7bcf84a0820daa4c6ae79549da000/cordis.patch.yml) 安装配套路由，示例包含其他 provider；注明按 session opt-in | 不能说安装即自动付费；但本项目应避免这个额外默认依赖，只有明确选择/预算才跨 provider |
| G10 P1 | [Bun store](https://github.com/synthetic-sciences/openscience/blob/adf7cabfe8cebef3dcab20badb1cfa3c1dd2fd1b/backend/cli/src/artifact/store.ts#L1)、[Bun FFI](https://github.com/synthetic-sciences/openscience/blob/adf7cabfe8cebef3dcab20badb1cfa3c1dd2fd1b/backend/cli/src/science/kernel/process.ts#L1) 与本机 Node/DSH 不同 | 非 drop-in；先用 DSH 执行边界重建小闭环，之后再衡量局部移植成本 |
| G11 P0 | OpenAI Proprietary；OpenScience 混合来源与第三方 prompt；见许可矩阵 | 专有/未知来源排除；自主技能、单文件版权记录、NOTICE/SBOM |
| G12 P1 | Claude Science 的审查不等于方法学正确或重跑，官方明确其边界 | 同时建设引用/数字检查、领域方法审查、执行复现三类能力，互不冒充 |
| G13 P1 | 单个版本 receipt/hash 不能代表科学有效性 | provenance 记录支持/反驳/限制；保持负结果、未知与假说；D01–D05 挑战用例 |
| G14 P1 | 当前无真实 DeepSeek 科研流程测量 | D06 同模型、任务、数据、预算比较裸 DSH / DSH+skills / 完整插件；不宣称已媲美 Claude Science 的效果 |
| G15 P2 | 首版设计的轻量 UI 尚不含完整结构/序列/化学/基因组等交互视图 | 建独立 viewer backlog 与成果引用协议；对标长期能力保留，避免把 P1 的卡片说成完整工作台 |
| G16 P2 | Claude Science 组织/模型防护、账号服务不是插件就能复刻 | 自有研究用途和生物安全边界、预算/数据/远程权限；服务准入与组织治理需后续明确范围 |

## 持续能力边界

最终完整闭环至少覆盖：问题与计划 → 实体/证据 → 实际 Python/R 分析 → 成果/环境/代码溯源 → 独立审查 → 干净环境复现 → 重启恢复。领域包和远程计算随后扩展；学科不写死基因/癌种。文档技能、渲染器、专业模型各自有依赖和许可，不能用“有技能文件”代替运行能力。

本次源码和文档足以给出结构与边界建议，但包内 Claude Science 实现、当前用户 provider/预算、所有上游依赖许可证、全部远端服务许可、模型效果、OS 隔离有效性仍为 UNKNOWN/NOT_RUN。它们仅阻断对应依赖项，不阻断已完成的 Phase 0。

Phase 1 的范围、退出标准和风险详见 [IMPLEMENTATION_BACKLOG.md](IMPLEMENTATION_BACKLOG.md)。当前仅授权 Phase 0。下述实现、测试和复用建议均为 PROPOSED；不代表 Phase 1 已获授权。
