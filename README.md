# dsh-lab-science

当前服务器修复候选为 **Science Workbench 0.9.3**，保留 162 项固定版本的 K-Dense 科研技能和 33 项原生方法，共 195 项，并修正真实 nf-core RNA-seq 结果中嵌套 MultiQC 路径的识别。原 0.9.2 安装包保持不可变。见 [当前交付入口](docs/DELIVERY_INDEX.md)、[K-Dense 集成说明](docs/KDENSE_SKILLS_DELIVERY.zh-CN.md) 和 [0.9.3 安装包](dist/dsh-science-workbench-0.9.3.tgz)。以下保留早期 Phase 3B 记录，不代表当前状态；Phase 3B 最新归因以交付入口中的历史结果为准。

Git 收录内容、保留在本机的材料和克隆后的验证方式见 [仓库说明](docs/GIT_SYNC.zh-CN.md)。

迁移到服务器继续测试时，使用 [服务器交接文本](docs/SERVER_HANDOFF.zh-CN.md)，其中列出当前基线、未入库环境、宿主脚本迁移问题及后续验收顺序。

当前 **Phase3B BLOCKED，Phase3整体PARTIAL**。凭证 resolver、无回显启动入口、官方容量费用上界和已安装原生 provider 到本地 HTTP 的账本绑定已实现并实测通过；唯一剩余启动条件是本地测试密钥。真实DeepSeek/Reviewer尚未运行，沿用原USD0.60累计预算，费用与未结预留均为0。

- [本轮总结](docs/PHASE3B_SUMMARY.md) · [逐项结果](docs/PHASE3B_TEST_RESULTS.json) · [证据清单](audit/phase3b/EVIDENCE_MANIFEST.json)
- [安装包0.3.1-phase3b.9](dist/dsh-lab-science-0.3.1-phase3b.9.tgz) · [源码说明](packages/dsh-lab-science/README.md) · [冻结计划](docs/PHASE3B_TEST_PLAN.json)
- [原34项增量映射](docs/PHASE3B_ACCEPTANCE_MAP.json) · [预算账本](audit/phase3b/MODEL_BUDGET_LEDGER.json) · [阻断依据](docs/PHASE3B_PREFLIGHT.md)
- [Phase3A历史及当前增量](docs/PHASE3_SUMMARY.md) · [Phase2总结](docs/PHASE2_SUMMARY.md) · [固定上游](docs/UPSTREAM_LOCK.json)

固定DSH0.1.7-rc.2 / 477b4f420553e8a52c2fbccc464d7561b239c443，生产未改。MODEL_LIVE_TEST与LLM_REVIEWER_LIVE均NOT_RUN，实际模型费用0。计算仍SYNTHETIC_DEV_ONLY，所有示例和审查fixture有明确标记。测试实例已停止，模型访问关闭，未发布或push，NEXT_PHASE_AUTHORIZED:NO。

本轮脚本在 scripts/phase3b/；已有布局与累计账本不得重置。prepare.py只允许首次建立隔离环境，install.py使用锁定原生CLI和本地包，host.py使用独立profile与loopback端口并保持外部模型关闭，native-package.py提供本地安装/卸载，archive.py只归档本阶段合成数据和非秘密证据。不要把这些脚本视为自动解锁live的入口。

明确授权的本地无回显入口为 `scripts/phase3b/launch_live.py --live`；准确命令见本轮总结。它复核原审批、当前价格和安装证据，使用同一账本和冻结测试，不允许从对话传入密钥。无网络/无凭证准备模式为 `--prepare`。
