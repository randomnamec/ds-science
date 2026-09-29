<!-- POST_LIVE_CLOSEOUT_START -->
当前状态更新：`.14`官方流程已实际运行但失败；`.16`候选完成定向本地工程验证，模型NOT_RUN。下列无模型示例仍使用已恢复的`.14`+alpha.3独立profile；停止所有收费续行。详见[当前交付入口](DELIVERY_INDEX.md)。
<!-- POST_LIVE_CLOSEOUT_END -->

# 本机开发交付使用说明

这是 macOS arm64 上验证的原生 DSH 科研插件开发版本。它还不是通过完整科研验收的成品。产品运行路径是 DSH + DeepSeek，不要求 Claude、Codex 或 Rosalind 登录；本轮工程测试使用明确标记的 scripted provider，未发出新模型请求。

## 文件与版本

- 核心：`dist/dsh-lab-science-0.3.1-phase3b.14.tgz`，仍是冻结的 Phase3B 修复版本。
- 可选领域扩展：`dist/dsh-lab-science-domains-0.4.0-alpha.3.tgz`。
- 宿主：`dist/dsh-host-0.1.7-rc.2-477b4f4-osx-arm64.tgz`；源码 commit `477b4f420553e8a52c2fbccc464d7561b239c443`。
- 源码：`packages/dsh-lab-science/` 与 `packages/dsh-lab-science-domains/`。
- 本机独立安装：`/Volumes/d/dsh-science-phase4-5l9p541y`，端口 19011；生产 DSH 没有修改。
- 依赖：`audit/phase5/locks/`、`audit/phase5/SBOM.cdx.json`。Python/R prefix 复用 Phase2 锁定环境，不声称本轮重建了第二个科学环境。

## 无模型本机示例

安装已经完成且停用。以下命令启动隔离的 scripted 测试宿主，不接入官方模型；在项目根目录执行：

```sh
/usr/bin/python3 scripts/phase4/host.py start
```

原生 `research-domains` preset 提供 `science_domain_catalog`、`science_design_check`、`science_method_record`、`science_domain_history`、`science_remote_job`。先通过核心 `science_project_open` 绑定已登记的合成测试项目。普通 `research` preset 保持原样。

`science_design_check` 的完整合成输入构造见 `tests/phase4/host.mjs`：最多48行，`origin=SYNTHETIC`，样本/生物单位标识以 `syn-` 开头，明确组别、批次、单位、物种、重复层级；确认性设计还须提供 alpha、效应阈值与排除规则。缺字段不由插件猜测。`CHECKED_LIMITED` 只表示列明的确定性检查通过。

`science_method_record` 使用实际 DesignCheck ID。再次登记必须给出最新 `previous_id` 和修改理由；旧记录不覆盖。它不授予执行权限、不等于科学审查或预注册。`science_domain_history` 返回最近100项索引，完整记录按 ID 读取。

远程工具会返回 `REMOTE_LIVE_BLOCKED_NO_APPROVED_HOST_OR_BUDGET`。工具参数不能启用远程主机。Slurm 参数/回执解析和本地模拟调度器仅为接口证据。

结束测试：

```sh
/usr/bin/python3 scripts/phase4/host.py stop
```

已真实运行的示例无需再次计算：`audit/phase5/examples/python/` 和 `audit/phase5/examples/r/` 包含图、表、执行回执、核查及干净复跑记录。参见 `docs/PHASE45_SYNTHETIC_REPORT.md`。不要把这些合成结果解释为肿瘤机制或治疗效果。

## 安装、复现和卸载

实际验证过的本机打包/安装入口为 `scripts/phase4/pack-install.py`，原生 CLI 从仓库外的 CWD 安装核心、扩展及仅用于测试的 driver。脚本拒绝覆盖同版本不同字节的旧包；先检查最终发行集合的 JavaScript 语法。安装会解析 npm 依赖，本轮首次确有 registry 下载；不能当作无网络安装器。

原生卸载命令由 `scripts/phase4/lifecycle.py uninstall` 执行；其前提是已停止这个测试宿主并有比较基线。它只移除独立 profile 中的三个测试安装，保留科研记录。原安装/卸载/重装日志见 `audit/phase4/`。

这些脚本是当前开发机的可复查测试入口，不是跨机器的一键安装器。新机器需要 Node、固定宿主与科学环境、明确项目根和隔离 profile；全新科研人员独立安装尚未测试。不要把 `.phase4/layout.json` 中的绝对路径直接复制到另一台机器，不要重跑 `prepare.py` 重置已有环境。

## Phase3B 当前停止状态

`.14`的真实运行已返回并留存全部结果；现有正常预算门拒绝下一请求。不要重新执行原live命令，不需要再次输入key。累计32次官方发送/33条预留，S=USD0.171392700；正常余额USD0.308607300不足下一笔USD0.316972800容量预留。USD0.60总上限不构成挪用安全余量的授权。

最新核心源码/候选包为`.16`，只在无模型模式完成针对工具身份、错误回传、Python/R执行复跑与生命周期的测试。官方profile和本机领域示例profile均恢复停用的`.14`；alpha.3与`.16`组合未验证。不要通过重写冻结配置将候选冒充已官方复测版本。

## 明确限制

只允许合成数据、已审固定 recipe 和有界参数；不开放任意 Python/R/Shell。没有 DESeq2 或单细胞分析依赖，没有真实 SSH/Slurm transport，没有强内存/OOM保障，也没有同 UID 恶意进程隔离保证。领域检查尚无独立专家审查。旧 SQLite 辅助问题根因仍 UNKNOWN。整套产品、真实模型完整工作流和三组对照尚未通过；本地测试通过不应被当成科研结论。
