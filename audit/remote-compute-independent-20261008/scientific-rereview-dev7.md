# dev.7 独立科学证据最终复核

结论：**APPROVE_CONDITIONAL_COMPUTATIONAL_EVIDENCE**。初审三项发现已在冻结dev.7代码与实际新工件中复核关闭；本报告只接受所测受控计算、方法合同和可追溯复现证据。不是人类领域/临床/实验认证，也不批准生物学科学结论整体成立。生产作业的科学状态保持NOT_RUN。

dev.7另有独立安全审查报告的资源提交/监控竞态，主代理正在准备dev.8；本科学结论**不是产品发布批准**。dev.8/runner3尚未验证。初审dev.6 REQUEST_CHANGES和阶段性INCONCLUSIVE报告分别保留，后续候选必须重新绑定身份及真实证据。

## 冻结身份与独立核验

起点commit为`65d40823d697e32f50caf2e98327a0cf962d95a4`。本结论固定到0.10.0-dev.7与compute-runner/2。

| 包 | 字节 | 文件 | SHA-256 |
| --- | ---: | ---: | --- |
| 产品tgz | 8,048,911 | 2,113 | `0184c7c30a067392125b52ad72186e6adfa77ffcd368e306e21b67254665d33e` |
| 根组合tgz | 8,122,397 | 2,115 | `70fb0872df38c4f4dac3bf55f18842020b4db6967d661e9a8079497083c49ecb` |

审查者独立读取tgz真实字节和每个成员：产品2,113个hash与manifest全同；根包2,115个hash/size/mode与manifest全同，嵌入产品2,113个hash与产品manifest全同。再次直接读取安装候选2,113文件与根包解压目录2,115文件逐项hash，全部匹配。根包解压核验没有被记为完整原生宿主运行。冻结包中adapter/PlotManager/ComputeService/runner/代表例/CLI与相应审阅内容一致。

只读取产品、审计与明确模拟输入并执行小型本地重跑，没有科研数据扫描或外传、provider/付费调用、真实远端或账户算力；未修改产品源码/版本/包，未push。

## 初审问题关闭

| 问题 | 最终dev.7状态 | 独立依据 |
| --- | --- | --- |
| SCI-01 P2，复现包计算链缺失 | CLOSED_VERIFIED_DEV7 | PlotManager.export第82–90行保存analysisLineage/runs/computeEvidence；有界logs、plan/code/review/退出/资源/版本/remote refs与managed-compute来源保留。四份最终bundle完整hash和分析来源链验证通过。 |
| SCI-02 P2，R未中心化单位缩放误用RMS | CLOSED_VERIFIED_DEV7 | 冻结recipe.R第11–13行显式中心化再除sample SD；全部四种center/scale组合独立原生数值重跑通过。 |
| SCI-03 P3，R均值例硬编码 | CLOSED_VERIFIED_DEV7 | 冻结local-demo.mjs第21行真实mean(c(1,2,3,4))；安装候选实际code/result/plan/wire hash与mean=2.5、退出/停止/工件证据均正确。 |

原缩放差异依据[R官方scale文档](https://stat.ethz.ch/R-manual/R-devel/library/base/html/scale.html)，修复正确性依据独立本地数值。

## 已验证的证据与支持范围

- 最终runner2四份bundle共38个artifact声明、10个job快照。style每语言3jobs（原analysis、原render、当前render），重算每语言2jobs。blob/hash/size、plan/wire/code/review/input/log与aggregate hash全部正确，source/run/job/analysis lineage完整，render fixedResults字节hash匹配原analysis结果，render结果与固定结果语义一致。十个job均dev.7/runner2、退出0、终止确认、VERIFIED collection，scientific_review=NOT_RUN。日志是bounded tail；hash一致性不是外部数字签名认证。
- 首分析使用unbounded/null、绘图bounded/300；后续分析bounded/7200、绘图仍300。记录和短实运行证明分析与绘图分离，不能证明数天运行健康。
- 66项engine输出真实存在、JSON可解析、媒体签名合法，已独立记录hash。14个PCA工件通过XᵀX特征分解、方差、score投影、载荷正交性/特征残差验证：最大方差误差1.1796119636642288e-16，投影误差4.884981308350689e-15，正交误差1.9984014443252818e-15，相对特征残差4.429045150840279e-15，均低于1e-8。66项工件真实性不等于66项方法科学验证。
- 同一24×8模拟cohort，两语言四种center/scale组合已实际analysisOnly重跑8次，退出0、不生成figure且独立参考全部通过。修复后的未中心化单位缩放方差语言差1.3877787807814457e-17，scores Gram差1.4210854715202004e-13。该adapter字节与最终冻结包一致，因此最终阶段没有重复8次不变分析；最终工件数字仍重新核验。
- 审查者实际CLI重跑两份最终bundle，数值PASS_NUMERICAL_EQUIVALENCE且图片字节一致，scientificValidation=NOT_IMPLIED。所执行CLI/捕获adapter与冻结包同字节；只证明本机小型复跑，不证明完整跨主机环境重建。
- 审查者独立用4×2模拟输入实际测试dev.7/runner2 cache hit：缓存运行只有1个render，lineage=2、导出jobs=3、artifact声明=12，原结果hash相同、完整plan/wire/code/log/aggregate/source链核验正确。
- 安装候选Python实际sum/4、R实际mean；独立期望均为2.5。两例code/result/plan/wire hash、版本7/runner2、退出0、停止确认、VERIFIED收集及NOT_RUN科学状态均正确。seed=42在此确定性例中只是元数据。
- 初审独立验证ROC逐对AUC=0.75、KM风险集乘积[1,0.75,0.375,0]仍仅为有限基准，没有把CI/Cox/GSEA/ORA/UMAP/聚类等完整方法升级为独立通过。

## 条件、NOT_RUN与审查工件

批准仅适用于上述冻结身份、明确模拟输入、所测方法分支和观测环境。后续代码或候选变化需重新绑定并核验。真实SSH/Slurm/个人Colab、账户/付费资源、持续数小时/数天长分析、完整transitive/native依赖重建、所有随机/统计方法、真实数据质量/研究设计/样本独立性/因果解释，以及人类领域/实验认证仍NOT_RUN。资源与heartbeat不证明科学阶段进度，缺少阶段指标仍应NOT_OBSERVED。

初审三项发现在本范围内已关闭，未确认新的P0–P3科学证据问题；这不表示无未知问题。全宿主不可绕过、隔离与提交竞态由安全审查独立评估，本报告不替代它。dev.8尚未验证，不可据此批准dev.8。

证据文件：scientific-rereview.json；dev7-frozen-package-verification.json；dev7-frozen-root-and-installed-verification.json；chain-verification-managed-plots-final.json；numerical-rereview-managed-plots-final.json；dev7-candidate-examples-verification.json；dev7-candidate-plan-wire-verification.json；两语言dev7最终CLI目录的replay-report.json；参数组合的numerical-rereview-managed-plots-verified.json；cache-hit-reproduction/verification及chain-verification-cache-hit-reproduction.json。验证逻辑独立于产品数值/hash实现。
