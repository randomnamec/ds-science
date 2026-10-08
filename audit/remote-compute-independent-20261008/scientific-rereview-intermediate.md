# dev.7 科学修复复核（阶段性）

当前结论：**INCONCLUSIVE — 等待最终冻结候选/runner2工件**。源码修复与现有中间计算证据通过独立复核，未确认新的科学证据缺陷。此阶段不批准尚未完成的候选包验收；初审 `scientific-review.md/json` 的 dev.6 REQUEST_CHANGES 保持原样。

复核仍为独立 AI 上下文审查，范围仅为受控计算、方法合同和可追溯复现，不能理解为人类领域、临床或生物实验认证。无 provider、付费服务、真实远端或账户算力调用，无产品源码/版本/包修改与 push。

## 修复状态

| 初审问题 | 源码/中间工件复核 | 最终候选状态 |
| --- | --- | --- |
| SCI-01 P2，复现包计算链缺失 | 已验证导出 analysisLineage/runs/computeEvidence，style 包包含原 analysis/原 render/当前 render 共3作业，重算包2作业；source保留 managed-compute | 等待 runner2 最终 managed 工件与冻结包 |
| SCI-02 P2，R 未中心化单位缩放使用 RMS | R 第11–13行独立中心化，再按 sample SD 缩放。两语言四种center/scale组合共8次真实 analysisOnly 重跑，全部符合独立eigh/投影/正交性参考 | 数值修复已验证；待冻结包确认包含同一adapter |
| SCI-03 P3，R 例硬编码均值 | 源码现在实际 `mean(c(1,2,3,4))`，而不是写死2.5 | 等待新候选例真实code/result hash和退出证据 |

## 已完成的独立检查

- `managed-plots-verified` 的四份真实bundle：38个artifact声明均有对应blob，SHA-256与大小一致；10个作业的plan/wire/code/review/input/log hash一致，aggregate evidence hash一致。analysis lineage、runs与job覆盖完整，managed-compute source链接到导出的真实job/spec hash；render fixedResults能按字节哈希追溯到analysis lineage，render输出与固定结果语义相同。日志明确为bounded tail，科学审查保持NOT_RUN。
- 这些中间工件实际plan标明 `compute-runner/1`；源码现为runner2，因此不会冒充最终protocol2验证。
- 新engine inventory共66项实际结果均可解析，figure的PNG/PDF/SVG/TIFF签名有效，独立记录result/figure hash。工件真实性检查不等于所有统计方法独立通过。
- 14个PCA工件（两语言已有/default/style/unscaled/benchmark/新增uncentered-unit-scaling，加上四bundle）均通过独立 `XᵀX` 特征分解、方差、score投影、载荷正交性/特征残差验证。
- 对同一24×8模拟cohort重跑两语言全部四种center/scale组合，8次analysisOnly均退出0、不生成figure并通过独立数值参考。修复后的 `center=false, scale=true` 两语言方差分量最大差为 `1.3877787807814457e-17`，scores Gram最大差 `1.4210854715202004e-13`；初审R的RMS反例已消失。四组合的最大Gram绝对差约 `2.57e-12`，属于相应矩阵尺度下的浮点误差。
- 独立创建4×2明确模拟数据，经过当前runner2/dev.7受管PlotManager实际运行原分析，再注册相同分析触发cache hit。缓存运行只有1个render job，analysisLineage保留当前及原始两个analysis-result，导出共3个job与12个artifact声明；原结果hash相同，plan/wire/code/log/aggregate hash与source/lineage全部独立核验通过。真实退出、停止与收集均验证，scientificValidation保持NOT_IMPLIED。此项证明所测cache-hit分支的分析来源没有随重绘丢失；不替代最终安装包验收。

中间证据路径：`chain-verification-managed-plots-verified.json`、`numerical-rereview-managed-plots-verified.json`、`dev7-scientific-source-snapshot.json`，以及独立cache的 `cache-hit-reproduction.json`、`cache-hit-verification.json`、`chain-verification-cache-hit-reproduction.json`。独立验证脚本为 `verify-rereview-chain.mjs` 与 `verify-rereview-numbers.py`，均不导入产品hash/数值实现作为预期值。

## 保留的证据边界

真实SSH/Slurm/Colab、持续数小时或数天长分析、完整transitive/native环境重建、全部随机算法/统计方法、真实研究设计及人类实验认证仍NOT_RUN。资源活动/heartbeat不等于科学阶段进度；短任务“unbounded”只能证明该计划未设DS Science分析墙钟字段。日志可能仅有限捕获，不能把bounded tail标成完整日志；snapshot hash提供内容一致性而非外部数字签名认证。

最终复核需：冻结源码与新包内容一致；最终runner2 managed bundle仍满足完整哈希/链；两语言候选例是真实计算、哈希与退出/停止/收集一致；所测小型bundle能够复跑。通过后结论只可升级为 **APPROVE_CONDITIONAL_COMPUTATIONAL_EVIDENCE**，不升级整个生物学科学结论。
