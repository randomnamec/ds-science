# 可选科研设计包

本包依赖 dsh-lab-science `0.3.1-phase3b.14` 和锁定 DSH `0.1.7-rc.2`，使用原生 `research-domains` preset。不修改核心包的研究 preset。

只接收小型合成样本元数据：先 `science_project_open`，再 `science_domain_catalog` 和 `science_design_check`。调用参数以实际工具 schema 为准。所有样本 ID 以 `syn-` 开始；必须明确 origin=SYNTHETIC、domain、intent、replicate_level、paired、samples 和 parameters。

肿瘤包检查实验分组及生物学单位；单细胞包检查样本/供体层面重复及声明的细胞类型；转录组包检查原始计数单位、混杂与设计。缺字段会留下错误定位；样本不会被自动删除，阈值不会由本包自动选择。`CHECKED_LIMITED` 只说明列明的元数据检查通过，科学有效性仍为 `NOT_ASSESSED`。

通过检查后可用 `science_method_record` 保存方法版本。改变参数须创建新检查，再提供上一方法版本和变更原因。原始记录保持只读；本地登记时间不证明预注册。`science_domain_history` 只读回放，不执行分析。

远程工具始终返回 `REMOTE_LIVE_BLOCKED_NO_APPROVED_HOST_OR_BUDGET`。包中只有无出站行为的接口与命令参数构造/响应解析；测试使用独立本地模拟调度器。没有真实 SSH/Slurm 验证，也没有领域计算依赖或自动执行下载脚本。

不要用于真实临床/组学数据。安装、卸载和实际测试路径见项目 `docs/PHASE45_GETTING_STARTED.md`。卸载仅移除 bundle；记录仍在该隔离 `DSH_HOME/science-domain-state`，不会自动删除。
