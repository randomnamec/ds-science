# 0.10.0-dev.8 独立复核与 GitHub 候选交付

用户在首次本地交付后明确要求“继续进行独立安全审计和科学审查然后提交到github”。本轮据此提交审查分支和 pull request；不发布 GitHub Release，不部署、不覆盖不可变历史包。起点仍是 `65d40823d697e32f50caf2e98327a0cf962d95a4`（dev.5）；首次 dev.6 候选和初审报告保留，首次修复采用 dev.7；其封包复核又发现 RC-SEC-005，因此保留包/REQUEST_CHANGES，进一步修复采用 dev.8。

两个独立上下文的 AI 审计者分别复核安全与科学计算，没有编辑产品源码，也未使用收费模型、真实远端或账户算力。该独立性是实现上下文和验证路径的分离，不是独立人类研究者或第三方认证。初审 REQUEST_CHANGES 与修复复核分别保留。

| 发现 | 实际修复 | 证据范围 |
| --- | --- | --- |
| RC-SEC-001：远端不接收撤销 | `ComputeService.revokeGrant/retryRevocation`、SSH 固定 revoke RPC、runner 持久签名账本；排队 dispatch 和运行心跳重读撤销 | 本地真实 + 模拟远端合同；真实网络离线/Slurm 清理 NOT_RUN |
| RC-SEC-002：无输入代码/固定数据仍可外发 | `authorizeComputePayload` 对完整 wire 保存精确哈希工件，用户分类 PUBLIC/SYNTHETIC 并授予 scoped upload；permit 绑定完整载荷 | 零输入代码、固定数据、变更内容、撤销负例 |
| RC-SEC-003：排队后包/固定文件可漂移 | `verify_dispatch` 重查签名、协议、code/input/fixed_files、解释器与实际包/环境 | 良性漂移拒绝与排队 TTL 分离 |
| RC-SEC-004：依赖元数据未完整授权 | 声明依赖纳入预检；所有远端版本/直接环境查询经 `remoteEnvironment` 授权真实推断依赖 RPC | 未授权 metadata RPC 调用数为 0；有授权精确范围为 1 |
| RC-SEC-005：提交仍在飞行时提前释放资源 | in-flight 提交不核实释放；签名 CLOSE_ADMISSION 与 submit 共用受保护每作业锁，无目录时持久关闭；迟到提交拒绝，有目录无owner维持未知 | 良性延迟提交/取消、普通NOT_FOUND拒绝释放、签名关闭/迟到拒绝合同；shared scratch NOT_RUN |
| SCI-01：导出不能独立验证作业链 | 保留 managed-compute 工件来源，export 含复用 analysis lineage/runs、计划/代码/审查/监控/资源/退出及有界日志快照 | 两语言 style/recompute 与独立 cache hit 验证 |
| SCI-02：R 未中心化缩放与 UI/Python 不同 | R 使用样本 SD，center 独立可选 | 双语言全部四个 center/scale 组合及 eigendecomposition/Gram 验证 |
| SCI-03：R demo 写常量 | 真实 `mean(c(1,2,3,4))` | 安装后的 Python/R 模拟例 |

协议更新为 `compute-runner/3`，旧 SSH/Slurm runner 拒绝提交并提示升级。断网撤销保存未确认状态、阻止新准入并有限重试，不能宣称远端已立即停止。元数据、预检和最终冻结内容分别授权，缺项明确返回工件 ID；版本门不会为减少交互放宽数据范围。R 缩放修复会改变相关旧结果，应明确重新计算。

独立初审：[安全](../audit/remote-compute-independent-20261008/security-review.md)、[科学](../audit/remote-compute-independent-20261008/scientific-review.md)。最终结论以 [安全复核](../audit/remote-compute-independent-20261008/security-dev8-review.md)、[科学复核](../audit/remote-compute-independent-20261008/scientific-dev8-review.md) 的实际状态为准；工程结果、安装包身份和 NOT_RUN 见 [最终机器记录](../audit/remote-compute-0.10.0-dev.8/final-results.json)。完整架构映射见 [dev.6 实施记录](REMOTE_COMPUTE_IMPLEMENTATION.zh-CN.md)。

真实 SSH/Slurm/个人 Colab、跨设备桥接、Colab R/GPU、磁盘/GPU/费用硬执行、通用 checkpoint、受管 Nextflow、完整依赖闭包和整个宿主不可绕过仍未完成。Colab 实际计算与无受管 Nextflow adapter 的模型回退在代码中拒绝。真实领域/人类科学验证 NOT_RUN，受控数值通过不会把生产作业的 scientific_review 改成 PASS。


提交核实的锁等待有界；缺少精确关闭证明始终保留额度。dev.7 的 [安全 REQUEST_CHANGES](../audit/remote-compute-independent-20261008/security-rereview.md) 和 [限定科学复核](../audit/remote-compute-independent-20261008/scientific-rereview.md) 保留，不作为 dev.8 最终批准。

## 最终候选与验证

| 候选 | 字节 | SHA-256 | 验证 |
| --- | --- | --- | --- |
| [dev.8 产品](../dist/dsh-science-workbench-0.10.0-dev.8.tgz) | 8,050,693 | `f44ee0a264395979b660b11c46893980400c950a5c069d22226c5d5d57838232` | 隔离 DSH 缓存离线安装、2,113 文件及声明直接宿主入口核验 |
| [dev.8 根组合包](../dist/dsh-science-workbench-0.10.0-dev.8-root.tgz) | 8,124,709 | `8a060eae5d7a2872ced8fc1a2e00a4f3164f02e095e337b0cabfef2d200ac6c7` | 解压后 2,115 文件、模式和嵌套身份；root 原生安装 NOT_RUN |

[SHA256SUMS](../dist/dsh-science-workbench-0.10.0-dev.8.SHA256SUMS)。最终 Node 130/130、Python 121/121 通过；包含独立重跑的 26 项计算/本地隔离合同和 11 项运行器合同。两语言 protocol3 analysis/render/style/recompute 共10个真实本地作业通过，安装后两语言代表例实际均值2.5，原生DSH三项权限/监控/收集检查通过。用户点击和版本源为受控模拟；付费科学模型调用0。测试宿主已停止，生产profile未修改。

66项原生 renderer 工件由dev.7实际运行，此后两adapter的冻结字节完全相同；明确按相同源码复用证据，未复制冒充dev.8新运行。独立科学审查对14项PCA证据、两语言四个center/scale组合、cache来源和最终CLI复跑另行验证，不把工件存在等同于所有统计方法通过。dev.6/dev.7包及最初32个dist文件摘要保持原样。

最终独立安全结论 **APPROVE_WITH_LIMITS**，RC-SEC-001–005 均关闭；科学结论 **APPROVE_CONDITIONAL_COMPUTATIONAL_EVIDENCE**，SCI-01–03 均关闭。已确认问题闭合不证明未知风险不存在，真实远端/人类/第三方认证继续 NOT_RUN。

GitHub 已提交 [PR #2](https://github.com/randomnamec/ds-science/pull/2)；分支 `codex/remote-compute-audited-dev.8`，实现 commit `4b1c4da08978bb09013f5e3a7912baec9b6152cd`。详细 [GitHub交付记录](REMOTE_COMPUTE_GITHUB_DELIVERY.zh-CN.md)。
