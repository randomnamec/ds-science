# Phase 2 完成报告

完成日期：2026-09-27（Asia/Shanghai；原始运行时间以日志 UTC 为准）。依据根 [PHASE2_AUTHORIZATION.md](../PHASE2_AUTHORIZATION.md) 和本次用户明确授权执行。Phase 0/1 原始交付、失败、包与验收历史保留，未用原设计覆盖。

**STATUS: PASS — SYNTHETIC_DEV_ONLY。** 已安装的原生 DSH 插件实际驱动 Python 与 R 持久内核，完成合成 CSV → 真实计算 → 表/图 → 执行器回执及成果版本 → 确定性核查 → 干净内核复跑。第二个独立 prefix 从锁重建并实际运行两种语言。此结果只覆盖本阶段经过审查的合成代码，不是完整科研产品、真实 DeepSeek 链路或 Claude Science 对标能力验收。

## 按授权要求汇报

| 字段 | 结果与实际范围 |
|---|---|
| STATUS | PASS，限定 SYNTHETIC_DEV_ONLY |
| PHASE | 2 — 科学执行与复现闭环 |
| SCOPE_OF_PASS | 固定本机环境、审核合成代码、真实宿主/内核/存储/浏览器；没有任意恶意代码或真实数据安全承诺 |
| UPSTREAM | 0.1.7-rc.2 / `477b4f420553e8a52c2fbccc464d7561b239c443`；实际 CLI `/Volumes/d/dsh-science-phase2-jk64pmrh/host/.packages/d5208b8b70885425/lib/bin.js` |
| MODULE_RESOLUTION | 已修复；根 package.json 保留，同宿主权限 A/B 与仓库外安装、开发/无关 CWD 均验证 |
| PYTHON_KERNEL | PASS；Python 3.12.14 / ipykernel 6.29.5，真实持久命名空间和执行 |
| R_KERNEL | PASS；R 4.4.3 / IRkernel 1.3.2，真实 R 持久内核及计算 |
| RECEIPT_SEMANTICS | ADR-020 / schema 2.0；请求状态与进程退出分开，存活内核退出码 null；原 v1 不覆盖 |
| SNAPSHOT_AND_ARTIFACT_INTEGRITY | 实际字节快照、事务登记、独立封存副本/版本/hash，篡改被发现；只保证产品 API 不覆盖，不保证管理员不可篡改或任意并发多文件原子性 |
| CLEAN_KERNEL_REPRODUCTION | Python/R 均 PASS；新 kernel/generation/workdir/new run，原事实不回写；两语言隐藏变量负例均识别 |
| ENVIRONMENT_REBUILD | PASS；第二独立 prefix 经安装包 bootstrap 从 193 包锁重建，双语言表/图及空内核复跑均真实执行 |
| FAILURE_CANCEL_RECOVERY | 双语言错误、取消、超时、输出限额、进程崩溃；本地宿主/worker 故障后 unknown、无自动重跑；远程恢复未实现，OOM 未测 |
| ISOLATION_MODE | SYNTHETIC_DEV_ONLY；macOS 单独宿主/内核策略、私有 Unix socket、白名单环境、审核代码；可信 broker 非一般同 UID 恶意代码沙盒 |
| TESTED | 24 类必需断言 PASS；最终宿主套件 19 个 case group；真实宿主 + scripted provider + 真实 Python/R，详见测试结果；24 不是测试用例总数 |
| PARENT_ACCEPTANCE_UPDATES | 原 34 项保留；当前 11 PASS、23 NOT_RUN，局部覆盖独立记录；当前 A01/A02/A04 重新回归 |
| MODEL_LIVE_TEST | NOT_RUN；外部模型预算 0，scripted provider 没有模型推理 |
| SCIENTIFIC_REVIEW | 仅确定性数值/文件/图像结构检查；LLM Reviewer、方法学及生物学有效性 NOT_RUN |
| REAL_RESEARCH_DATA_USED | NO |
| PRODUCTION_DSH_CHANGED | NO；无生产升级/写配置；选定非敏感元数据与 Phase 1 样本一致，未读取配置正文/凭证，非全局逐字节审计 |
| UNRESOLVED | 硬内存/OOM、一般恶意代码强隔离、真实模型/数据/连接器/远程/跨平台/独立用户评测；另有一次系统 Python 只读 SQLite 辅助检查瞬时错误根因 UNKNOWN，复试成功，详见下文 |
| DELIVERABLES | 源码、本地 tarball/哈希、环境锁、合成运行和图表、测试日志/截图/证据清单，见交付索引 |
| NEXT_PHASE_TECHNICALLY_READY | YES，仅表示本阶段前置闭环已完成，可供另行授权的 Phase 3 设计使用；不表示生产就绪或权限已授予 |
| NEXT_PHASE_AUTHORIZED | NO |

## 安装与运行依据

最终产品包是 [dsh-lab-science-0.2.0-phase2.14.tgz](../dist/dsh-lab-science-0.2.0-phase2.14.tgz)，SHA-256：

```text
c9cde6b4eefb7bfc8a0c2b1287139556b84cb9ca2d2275e225451b6559462978
```

59 个包成员与当前源码逐字节一致；重复打包得到相同 hash，旧包保留。包包括原生 manifest/preset、13 个工具、worker、schema、审核合成程序及显式 bootstrap/launcher。Python/R 环境由锁重建，不把测试 provider 或运行密钥打包。项目目录未初始化 Git，产品代码不虚构 commit，以文件 hash 和包 hash 标识。固定上游 Git commit 只指 DSH。证据：[包记录](../audit/phase2/latest-package.json)、[最终检查](../audit/phase2/final-inspection.json)。

宿主采用 Phase 1 固定源码构建的相同 CLI 字节，SHA-256 `935e95d05f4dc70a8a013eea59da80028946b5c139e45c6351dcaf2810ca00a1`；实际 CLI、源码和源码包版本均为 0.1.7-rc.2，上游工作区 clean。591 个已锁定依赖被整理为仓库外闭包，内部链接不指回开发仓库。没有猜测 tag、切换 master/latest、用 npm 同名版本替换，也没有修改生产 0.1.1-rc.2。详见 [UPSTREAM_LOCK](UPSTREAM_LOCK.json)、[闭包](../audit/phase2/host-closure.json)。

根清单问题定位于固定上游 resolver 对最近祖先 package.json 的 self-reference 读取：旧隔离策略允许元数据却拒绝正文读取。保留同一根清单及同一 CLI，旧策略实际产生 139 项导入失败；显式授予该清单 literal 读取后降为 0。不是删除清单、依赖 NODE_PATH 或关闭兼容检查。最终 .14 从两个仓库外 profile 原生安装，并在开发根与无关 CWD 实际执行。详见 [ADR-021](ADR-021-MODULE-RESOLUTION.md)、[A/B](../audit/phase2/module-resolution-runtime.json)、[开发 CWD](../audit/phase2/portability-release14-final-dev.json)、[无关 CWD](../audit/phase2/portability-release14-unrelated.json)。

macOS arm64 15.6.1 / Node 26.5.0 是实际支持范围。两环境为 `/Volumes/d/dsh-science-phase2-jk64pmrh/env1`、`env2`。第二环境由已安装包的 bootstrap 实际重建；早期直接安装的 env2 被移为 `env2-initial-unused`，不拿它替代包安装测试。193 个包的 URL/build/SHA/许可固定，安装前核对归档和 lifecycle。实际环境规范相同、prefix/解释器/R 库及实例 ID 不同；同项目切换真实 prefix 时产生新环境和配方，旧配方仍保留原环境引用。证据：[重建命令](../audit/phase2/logs/20260926T154355.269499Z-packaged-bootstrap-env2.json)、[锁](../locks/science-osx-arm64-lock.json)、[安装审查](../audit/phase2/environment-lifecycle-review.json)、[环境比较](../audit/phase2/environment-rebuild-comparison.json)、[环境切换](../audit/phase2/environment-transition.json)。

## 科学执行与成果

固定 CSV 有 12 个合成样本，control/treated 各 6 个。两种程序各自读 CSV 计算；control 均值 100，treated 均值 70，treated-control 为 -30，单位为任意合成单位。代码没有硬编码输出答案；独立检查器用预冻结 oracle 核对计数/样本/分组/单位/排序/有限值及 `abs(a-b) <= 1e-10 + 1e-8*abs(b)`。

| 环境 / 语言 | 首次运行 | 干净复跑 |
|---|---|---|
| env1 / Python | `run-1ecad4c3-934c-497b-a972-de50a7ae0554` | `run-d35d368f-562f-4bde-bec7-80cb7069d409` |
| env1 / R | `run-6c5758b2-ec67-4fee-8878-67d23b5da0b8` | `run-44bc7e8d-21ad-4a74-ae80-64645a6d23e7` |
| env2 / Python | `run-8c50cd5d-ba49-4a9b-b46d-666887771cec` | `run-ffe43365-0e57-42b8-ab1c-45301406fb6e` |
| env2 / R | `run-d58177d2-e665-4c19-9cbd-6f5ed95a4894` | `run-084d5abc-8715-41d0-b111-2affa6a4273a` |

这八次实际运行的输入、代码、环境/配方、receipt、checks、复跑记录与三份成果已从停止后的科学事实库导出，入口为 [成果索引](../audit/phase2/example-artifacts/index.json)。[Python 图](../audit/phase2/example-artifacts/main/python/first/plot.png) 与 [R 图](../audit/phase2/example-artifacts/main/r/first/plot.png) 均为实际计算的散点/均值图；PNG 真解码、最低 320×240、非单色，绘图底表参与数值比较。没有承诺逐像素或图像字节相等，未用生成图冒充实验结果。

回执由可信 broker 关联 host_session/tool_call_id、request/msg_id、kernel generation 产生；存活内核退出码为 null，成功必须有匹配的 execute_reply(ok)、idle、无错误和必需成果提交。打印“成功”或伪造 JSON 无权改变状态。第一次成功的 reproduction 仍 NOT_RUN；独立复跑产生新 run 和 ReproductionRecord，不改旧 receipt。两种语言的隐藏变量探索可成功，但遗漏初始化的正式配方在新内核失败；修复必须另建版本。详见 [ADR-020](ADR-020-PERSISTENT-RECEIPTS.md)、[运行契约](PHASE2_RUNTIME_AND_CONTRACTS.md)、[schema 结果](../audit/phase2/runs/schema-1790440289609656000/results.json)。

输入是描述符校验后的稳定字节；正式成果是独立副本，staging → seal/manifest → SQLite 事务登记，失败/取消残留不升级成功。改原工作文件不会改旧成果，外部改 sealed 文件会被新检查发现，原回执与原 hash 保留。接口不可变不等于管理员不可改，当前只支持停止写入的小型单输入；不宣称任意并发多文件原子快照。SQLite 位于实际核验的本地 APFS，不依盘符推测，也未实现 NAS 同步。

## 验收覆盖、失败与停止

[JSON 测试计划](PHASE2_TEST_PLAN.json) 在实现前冻结，SHA-256 `3c5b44d8d89e9af924395ddd4c49d7ba1d452b347b6d4629713b69e566bffaf9`。其 [Markdown 阅读版](PHASE2_TEST_PLAN.md) 在收尾时生成，明确记录这一差异；[补充说明](PHASE2_TEST_PLAN_ADDENDUM.md) 只记录实际适配，没有把失败必需项改为可选或扩大容差。

[测试结果](PHASE2_TEST_RESULTS.json) 包含 24 类断言、模式/真实组件/doubles、具体证据入口、原 34 项映射及 181 条带命令/时间/退出码的历史记录。这里的 24 是类别数，181 是命令记录数，都不等于独立测试用例数。最终宿主 suite 19 组、存储/协议/schema/并发/边界专项和浏览器套件分别列明。storage 故障点采用明确 test hooks；实际解释器、安装、工具、取消、计算、复跑和浏览器没有用 mock 代替。

原 34 项目前 PASS：**A01、A02、A04、C01、C02、C03、C04、C06、C08、E03、E04**。其余 23 项保持 NOT_RUN；已有局部证据用 coverage 表达。C05 的 OOM 缺口、C07 远程部分、E 类完整攻击面、B/D/F03 和独立用户/科学审查均不提前升级。

浏览器真实验证了两语言成功/错误/取消、成果图与复跑；原输入/工作文件移走后重启回放只读取持久事实，没有新增执行。卸载后历史卡片仍可读。原生停用 .14 时，真实 Python/R 与 broker 均退出，连接文件/socket 清理、工具撤销而科学事实 hash 不变；真实 CLI 卸载/重装后可显式恢复项目。证据：[调用](../audit/phase2/browser/2026-09-26T16-24-57-988Z-call/result.json)、[回放](../audit/phase2/browser/2026-09-26T16-27-54-154Z-replay/result.json)、[卸载后历史](../audit/phase2/browser/2026-09-26T16-22-46-312Z-uninstalled/result.json)、[原生 dispose](../audit/phase2/lifecycle-disable.json)。

原始失败、修复和重测全部保留，见 [失败与复测](../audit/phase2/FAILURES_AND_RETESTS.md)。包括根清单权限、嵌套 sandbox、Jupyter 端口、跨项目中断查找、缺环境服务异常及卸载 broker 生命周期；它们在最终包复测通过。一次系统 Python 的只读 SQLite 辅助检查在停机后瞬时失败，根因 UNKNOWN；固定产品 SQLite 查询和同命令重试均成功，未触发科学运行。该辅助失败没有被计为成功，也不据此声称任意系统 SQLite 兼容。

最终检查确认两宿主/broker 停止，239 个本阶段拥有身份的 kernel 无存活者，18981/18982 端口关闭，两个 profile 的产品和测试 driver 已移除，base/web 及 unrelated offline 配置保留。科学数据库、合成项目、日志、图和旧失败均保留。选定生产元数据未变；受控 496 个文本证据文件的 token/canary 扫描无暴露命中，属于有限检查，不是全面凭证审计。详见 [final-inspection](../audit/phase2/final-inspection.json)。

## 未解决项与交付索引

硬内存配额 **NOT_ENFORCED**，OOM **NOT_RUN**；真实 SIGKILL 崩溃不记为 OOM。当前仅有经过审查的 fixture/catalog 代码，可信 broker 没有一般恶意同 UID 防护保证。输出总额在提交时验证，不承诺全磁盘配额。真实模型、真实/敏感科研数据、远程计算、文献/数据库连接器、独立科学 Reviewer、跨平台/升级/新用户和同模型对照评测均未运行。后续开放范围须另行授权并重新固定验收；本轮停止。

| 交付 | 位置 |
|---|---|
| 实际原生插件源码 | [packages/dsh-lab-science](../packages/dsh-lab-science/README.md) |
| 本地可安装包及哈希 | [tarball](../dist/dsh-lab-science-0.2.0-phase2.14.tgz)、[sha256](../dist/dsh-lab-science-0.2.0-phase2.14.tgz.sha256) |
| 固定宿主本地闭包 | [host tarball](../dist/dsh-host-0.1.7-rc.2-477b4f4-osx-arm64.tgz)、[锁定记录](UPSTREAM_LOCK.json) |
| 环境锁与 bootstrap | [193 包锁](../locks/science-osx-arm64-lock.json)、[explicit](../locks/science-osx-arm64-explicit.txt)、[bootstrap](../packages/dsh-lab-science/runtime/bootstrap.py) |
| 安装/启动/卸载复核说明 | [PHASE2_GETTING_STARTED](PHASE2_GETTING_STARTED.md) |
| 合成代码、运行与图表 | [输入](../packages/dsh-lab-science/examples/data.csv)、[Python](../packages/dsh-lab-science/examples/analysis.py)、[R](../packages/dsh-lab-science/examples/analysis.R)、[八次运行索引](../audit/phase2/example-artifacts/index.json) |
| 无模型中文结果报告 | [Python](../audit/phase2/example-artifacts/python-report.md)、[R](../audit/phase2/example-artifacts/r-report.md) |
| 测试源码及命令 | [tests/phase2](../tests/phase2/host-suite.mjs)、[测试结果](PHASE2_TEST_RESULTS.json) |
| 受控事件/日志与科学库副本 | [运行日志索引](../audit/phase2/runtime-evidence/index.json)、[主科学库](../audit/phase2/snapshots/authority-main.sqlite)、[第二科学库](../audit/phase2/snapshots/authority-second.sqlite) |
| 证据总索引 | [Phase 2 manifest](../audit/phase2/EVIDENCE_MANIFEST.json) |
| 状态/待办/决策/兼容 | [PROJECT_STATE](../PROJECT_STATE.json)、[待办](IMPLEMENTATION_BACKLOG.md)、[决策](DECISION_LOG.md)、[兼容](COMPATIBILITY.md) |

MODEL_LIVE_TEST: NOT_RUN。NEXT_PHASE_AUTHORIZED: NO。没有进入 Phase 3、没有 push、没有发布。
