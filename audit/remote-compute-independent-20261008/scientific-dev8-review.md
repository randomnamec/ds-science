# dev.8 独立科学证据最终审查

结论：**APPROVE_CONDITIONAL_COMPUTATIONAL_EVIDENCE**。冻结dev.8/runner3的所测受控计算、分析来源链与本地复现证据可接受，初审三项科学证据发现保持验证关闭，未确认新的科学证据缺陷。

这是独立AI上下文审查，不是人类领域/临床/实验认证，不批准生物学科学结论整体成立，也不代替独立安全审查或发布决策。生产作业scientific_review继续NOT_RUN。dev.6初审与dev.7限定批准原样保留，dev.7证据没有被改名冒充dev.8运行。

## 冻结身份

| 候选包 | 字节 | 文件 | SHA-256 |
| --- | ---: | ---: | --- |
| 产品0.10.0-dev.8.tgz | 8,050,693 | 2,113 | `f44ee0a264395979b660b11c46893980400c950a5c069d22226c5d5d57838232` |
| 根组合0.10.0-dev.8-root.tgz | 8,124,709 | 2,115 | `8a060eae5d7a2872ced8fc1a2e00a4f3164f02e095e337b0cabfef2d200ac6c7` |

审查者实际读取两tgz全部成员并重新hash：产品2,113文件全同manifest；根包2,115文件的hash/size/mode全同manifest，嵌入2,113产品文件同产品manifest。实际候选安装2,113文件及根包解压2,115文件再次直接hash全部匹配；根包解压核验不记为完整原生宿主执行。源码关键入口和实运行adapter与冻结包同字节。

R/Python adapter分别为`a4c9534661eecb6b443eac2684c7685b3f5e127fad8cfed90e56f63024065aac`和`9cf800a1b59c6cd117d6b3b6e4efb610847109d8b1a53252e561e68258aae339`，与dev.7冻结产品完全相同。运行协议实际为compute-runner/3。

## 独立核验

- dev.8最终四份实际bundle有10个job快照、38个artifact声明。style每语言3jobs，重算每语言2jobs；plan/wire/code/review/input/log/aggregate hash、blob大小、run/job/source/analysis lineage全部核验正确。render的fixedResults字节hash匹配原analysis来源，render输出与固定结果语义一致，最终job代码hash匹配冻结adapter。十个作业均dev.8/runner3、真实退出0、终止确认、VERIFIED collection，科学审查NOT_RUN。日志保持bounded tail，内容hash不视为外部签名认证。
- 四个dev.8新PCA bundle结果用独立XᵀX特征分解、方差、score投影、载荷正交性/特征残差重算通过。最大方差误差1.1796119636642288e-16，score投影误差4.884981308350689e-15；其余不变量均低于1e-8阈值。
- 审查者实际在新目录CLI复跑两份dev.8最终bundle，均PASS_NUMERICAL_EQUIVALENCE且图像字节一致，scientificValidation=NOT_IMPLIED；CLI及捕获adapter与冻结包同字节。
- 安装候选Python真实sum/4、R真实mean(c(1,2,3,4))，两者mean=2.5与独立期望一致。登记code/result/plan/wire hash、artifact source/job绑定、实际dev.8/runner3、退出0、停止确认、VERIFIED收集及NOT_RUN科学状态全部核验正确。seed=42只是确定性例的元数据。
- engine66项结果与其中10个PCA数值检查来自**dev.7实际运行**；两语言全部四个center/scale组合8次analysisOnly重跑及独立cache-hit实运行也来自dev.7。这些证据因冻结adapter/PlotManager相关字节一致而支持方法证据复用，不能计作dev.8新engine/参数覆盖/cache执行。没有复制工件来虚构8的新运行。

初审SCI-01（计算链导出缺失）由dev.8实际完整链关闭；SCI-02（R未中心化缩放误用RMS）由同字节正确adapter、保留的原参数实运行及dev.8新数值关闭；SCI-03（R均值硬编码）由dev.8安装候选真实计算关闭。R已显式中心化再除sample SD，原方法差异见[R官方scale文档](https://stat.ethz.ch/R-manual/R-devel/library/base/html/scale.html)。

## 批准范围和未运行项

批准仅适用于上述冻结身份、明确模拟输入、所测参数分支与观测环境。真实SSH/Slurm/个人Colab、账户/付费资源、持续数小时/数天分析健康、完整transitive/native依赖重建、所有随机算法/统计方法、真实研究设计/数据质量/因果解释以及人类领域或生物实验认证仍NOT_RUN。heartbeat/资源活动不证明科学阶段进度；缺少阶段指标仍应NOT_OBSERVED。新版本/代码/输入/环境变化需要重新绑定证据。

安全提交/资源预留竞态RC-SEC-005的修复验收由独立安全审查负责，本报告只验证runner3迁移后的受控科学计算链，未对安全修复作独立认证。图稿与小型计算成功不代表整个宿主不可绕过、完整远端功能或生物学结论通过。

此次工作没有读取科研数据、外传源码或数据、调用provider/付费服务、真实远端或账户算力；未修改产品源码/版本/包，未push。

独立证据位于同目录的scientific-dev8-review.json、dev8-frozen-package-verification.json、chain-verification-dev8-managed-plots-final.json、numerical-rereview-dev8-managed-plots-final.json、dev8-candidate-examples-verification.json、dev8-candidate-plan-wire-verification.json，以及两语言dev8 CLI replay目录。dev.7方法覆盖保留原路径和版本标记。
