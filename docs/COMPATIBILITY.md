# 兼容矩阵与历史

以下 Phase 1 内容为历史，当前 Phase 2 结果见文末追加；不把旧工作规避或旧能力缺失当作当前结论。

## Phase 1 历史

|对象|结果|允许的声明|
|---|---|---|
|DSH 源码 commit 477b4f420553e8a52c2fbccc464d7561b239c443，源码/构建 CLI 0.1.7-rc.2|PASS（本地源码构建）|真实安装、调度、事件、Web、取消、重启、卸载；精确 peers，无豁免|
|Node v26.5.0 / pnpm 11.7.0 / macOS arm64 15.6.1|PASS（本次环境）|其他 Node、OS、浏览器版本未声明验证；engines>=24 是加载下限，非完整测试矩阵|
|本机生产 DSH 0.1.1-rc.2|NOT_RUN|未升级，未声明兼容；Phase0 版本证据与有限元数据保留|
|npm 同版本发布包、其他 commit、master/latest|NOT_RUN|未证明与本次构建相同，不静默替换|
|DeepSeek 模型完整调用|NOT_RUN|只有 scripted provider；不得称 DeepSeek/Claude Science 科研能力已验证|
|Codex/Claude/OpenAI/Rosalind 登录|运行代码未依赖|本机开发由 Codex 完成；产品 provider 由宿主配置；真实 DeepSeek-only E2E 仍未运行|
|Python/R、连接器、Reviewer、远程计算|UNSUPPORTED|后续阶段，尚未授权|
|敏感/真实科研数据、恶意同权限写入者|NOT_SUPPORTED|仅合成数据开发配置，不是多用户安全隔离产品|

已观察的宿主限制：在本次 Node 26.5.0 + 源码构建布局中，新增项目根 `package.json`（位于隔离 profile 的祖先路径）会触发 139 个原生插件 ERR_MODULE_NOT_FOUND。移走本次新增的开发清单后相同宿主启动恢复；产品自身 package.json 保留。未修改上游 resolver，未猜测其他版本是否受影响。证据：`audit/phase1/development-package-resolution-trigger.json` 和 13:28:55 启动失败日志。本项目用独立 scripts 作为开发入口；不要在此布局随意新增根 package.json。此限制须在未来分发/跨平台验收中复查。

## Phase 2 当前构建：0.2.0-phase2.14

| 对象 | 当前结果 | 验证范围 |
|---|---|---|
| 固定 DSH 0.1.7-rc.2 / 477b4f420553e8a52c2fbccc464d7561b239c443 | PASS | 与 Phase 1 同 CLI SHA；源码 clean；仓库外 591 包闭包，原生安装/卸载/工具/浏览器 |
| 根 package.json 与不同 CWD | PASS / 原限制已修复 | 同策略 A/B 定位到清单内容权限；保留清单、显式 literal 读取；开发/无关 CWD 真实执行，无 NODE_PATH、peer 豁免 |
| macOS arm64 15.6.1 / Node 26.5.0 | PASS | 本机两个独立 profile/端口；其他 OS/Node NOT_RUN |
| Python 3.12.14 / ipykernel 6.29.5 / jupyter_client 8.6.3 | PASS | 实际持久内核、双环境分析/图表/干净复跑/错误/取消/崩溃 |
| R 4.4.3 / IRkernel 1.3.2 | PASS | 实际 R 计算与同上链路；不依赖全局 R 库或 RData |
| 第二 prefix 环境重建 | PASS | 193 包精确锁，从已安装包显式 bootstrap；不同实例、同规范；两语言真实复跑 |
| 新 schema 2.0 / 原 v1 | PASS | 新记录请求语义；旧字节保留/只读投影；非法成功负例拒绝；无破坏性迁移 |
| 原生通用卡片/只读成果视图 | PASS | 两语言成功/失败/取消、图、复跑、移走旧 work 后重启回放/卸载后历史 |
| OOM/硬内存限制 | NOT_RUN / NOT_ENFORCED | 进程崩溃不是 OOM；C05 父项不升级 |
| DeepSeek/LLM Reviewer/科学有效性 | NOT_RUN | scripted provider 驱动真实工具；只有确定性核查与模板报告 |
| 生产 DSH 0.1.1-rc.2、其他 commit/npm 发布包 | NOT_RUN | 未升级或修改，不能外推兼容 |
| 任意代码、敏感数据、远程/多用户/完整强隔离 | NOT_SUPPORTED | SYNTHETIC_DEV_ONLY，可信 broker 与审核 fixture；不是恶意同 UID 边界 |

[完整结果](PHASE2_TEST_RESULTS.json) · [最终检查](../audit/phase2/final-inspection.json) · [运行边界](PHASE2_RUNTIME_AND_CONTRACTS.md)。

## Phase 3A 当前构建：0.3.0-phase3.13

| 对象 | 实际结果 | 边界 |
|---|---|---|
| 固定DSH0.1.7-rc.2/477b4f4 + Node26.5.0/macOS arm64 | PASS | 仓库外原生安装、保留根manifest、不同CWD、22工具、事件/浏览器/卸载重装；上游未改 |
| Python/R与schema2.0 | PASS当前回归 | 真双语言持久/复跑；193包旧prefix只读沿用；本轮没有再次第二prefix重建 |
| PubMed/PMC/UniProt | LIVE_PASS限定范围 | 精确端点/许可/额度；PMC当前OAI合法文本；原文覆盖与语义分别标记 |
| 新研究schema3.0 | PASS增量迁移 | 旧执行记录不改写；新外键、版本、定位、任务配额，旧无task片段保留 |
| DeepSeek原生Messages与Reviewer | OFFLINE_PROTOCOL_PASS / LIVE NOT_RUN | 实际host adapter+网络double，产品外部模型硬关闭；不是实时DeepSeek完整验证 |
| SQLite辅助历史错误 | UNKNOWN | 系统3.43.2只读WAL/no-sidecar失败仍保留，产品3.53.4真实持久化通过 |
| 生产0.1.1、其他平台/版本、强隔离、真实数据、OOM、远程 | NOT_RUN或NOT_SUPPORTED | 未升级生产，不外推范围 |

当前[总结](PHASE3_SUMMARY.md)、[结果](PHASE3_TEST_RESULTS.json)和[原始失败](../audit/phase3/FAILURES_AND_RETESTS.md)。Phase0—2章节均为历史，不以旧“未授权”描述否定后续明确授权。


## Phase3B 当前包 0.3.1-phase3b.2

固定DSH/Node/macOS范围不变；独立安装、不同CWD、原工具契约、Python/R、研究记录、浏览器和卸载恢复必要回归PASS。新增费用/投影组件离线PASS，真实模型与Reviewer BLOCKED/NOT_RUN。主路径获USD0.60累计授权但仍关闭；缺少凭证引用与完整输入token上界。未重测公共LIVE链，历史B02来源证据仍标Phase3A版本。强隔离/OOM/跨平台/生产兼容范围未扩大。

## Phase3B 补充执行：当前包 0.3.1-phase3b.9

上节为 .2 历史。明确 env 引用、官方容量上界、已安装固定 native DeepSeek adapter 到真实本地 HTTP 接收端的持久预算门均已实现并通过测试；本地服务替身不证明官方模型能力。当前安装/真实内核/浏览器/卸载重装/回放回归通过，唯一启动阻断为本地 key 未配置。官方 DeepSeek、真实 Reviewer 与六类模型工作流仍 NOT_RUN。生产兼容、强隔离、OOM、跨平台和SQLite历史根因UNKNOWN均不升级。详见 [当前总结](PHASE3B_SUMMARY.md)。
