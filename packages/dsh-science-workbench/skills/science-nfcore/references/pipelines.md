# 从问题选择 pipeline

这是入口示例，不是完整目录，也不固定所谓“最新版”。先从研究问题和输入类型选择候选，再核对其官方 release、输入 schema、运行配置与输出约定。可运行 `nf-core pipelines list --json` 获取完整目录；[官方 list 文档](https://nf-co.re/docs/nf-core-tools/cli/pipelines/list) 描述检索和 JSON 输出。

|起点|候选|决定是否适合的关键信息|
|---|---|---|
|Bulk RNA-seq|[rnaseq](https://nf-co.re/rnaseq)|文库类型、链特异性、单双端、物种和参考注释；定量后是否还需差异模型|
|单细胞 RNA-seq|[scrnaseq](https://nf-co.re/scrnaseq)|具体 chemistry、barcode/UMI、index/feature library；板式全长数据不能仅按“单细胞”标签套用液滴流程|
|ATAC-seq|[atacseq](https://nf-co.re/atacseq)|生物学重复、读长/配对、参考/blacklist、峰和差异可及性目标|
|ChIP-seq|[chipseq](https://nf-co.re/chipseq)|靶标、对应 input/control、重复、broad/narrow peak 问题|
|WGS/WES|[sarek](https://nf-co.re/sarek)|生殖系/体细胞、患者和样本关系、正常/肿瘤配对、起始数据阶段、参考与已知位点|

其他测序类型用实时目录寻找对应 pipeline。辅助脚本接受符合命名规则的任意 `nf-core/名称`，不只接受表中五个；但特殊 samplesheet、非文件参数、执行环境和验收标准仍需其对应 release 的方法设计。

对候选流程保存版本化的 `docs/usage.md`、`docs/output.md`、`nextflow_schema.json` 和实际 commit。部分流程没有 `assets/schema_input.json`，此时依据该版本的输入实现与文档继续核查，不能凭一个缺失文件宣称验证成功。

区分可交付对象：处理后的 FASTQ、BAM/CRAM、计数矩阵、peak/coverage、VCF、QC/运行报告、统计模型结果。pipeline 能生成前几类，并不自动支持论文中的所有因果、诊断或功能结论。
