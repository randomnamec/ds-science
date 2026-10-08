# 0.10.0-dev.6 独立安全审查

结论：**REQUEST_CHANGES**。确认 2 项 P1、1 项 P2 静态实现问题；本机安全合同通过不能替代这些遗漏路径，也不能证明真实远端安全验收。

审查者：独立 AI 子上下文，与实现者分开判定；不是独立人类审查或第三方安全认证。审查记录时间：2026-10-08 08:52:28 UTC。

仓库：`/home/crafy/media/sdb/dsh/ds-science`；base/HEAD `65d40823d697e32f50caf2e98327a0cf962d95a4`；分支 `codex/remote-compute-dev.6`；未提交候选 `0.10.0-dev.6`。审查源码快照以 [source-sha256.txt](source-sha256.txt) 为准；后续修复需要另行复核。本报告没有修改或覆盖实现者的报告。

依据为用户附件《DS_Science_Remote_Compute_Implementation_Prompt.md》、实际代码、独立运行的现有合同测试与受控本机证据。没有采用实现者的 PASS 作为审查结论依据。

## 确认问题

### [P1] RC-SEC-001：SSH/Slurm 撤销未同步到远端可信策略，排队任务仍可按旧授权启动

位置：[service.mjs:65](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/src/compute/service.mjs:65)；[service.mjs:192](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/src/compute/service.mjs:192)；[runner.py:354](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/workers/compute/runner.py:354)。

问题：revokeGrant 创建本地撤销记录，仅 local backend 更新 policy.revoked_grants；SSH/Slurm adapter 没有固定 revoke 操作。远端 dispatch 只检查本地远端 policy 的 revoked_grants。撤销路径依靠 cancel RPC，失败由 Promise.allSettled 接收；监控连续失败 5 次后停止自动查询。

影响：传输暂时不可达或 Slurm 尚在排队时，用户撤销并不形成远端持久禁止启动的状态。恢复连接前或人工恢复前，已准入作业可能继续启动/消耗资源；本地停止新提交不补足此边界。未连接真实 SSH/Slurm，影响依据代码路径确认，未声称实际第三方事件。

建议：增加固定、签名、backend/project/grant 绑定的撤销 RPC，原子持久化远端撤销账本，dispatch 与监督器共用它；撤销送达失败保存明确待同步/待清理状态，恢复连接先同步撤销再允许其他操作，只有停止证据齐备才宣称已停止。保留有界退避与用户恢复流程，避免无限提交/取消循环。

依据：附件 §5 撤销语义；附件 §7.1 撤销与最小清理权限；附件 §7.2 远端启动前再次检查 permit。证据类型：静态确认，未生成利用代码或实际外传/入侵复现。

### [P1] RC-SEC-002：远端上传门只覆盖 input_ids，未覆盖 code 与 fixed_files

位置：[policy.mjs:49](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/src/compute/policy.mjs:49)；[service.mjs:99](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/src/compute/service.mjs:99)；[service.mjs:127](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/src/compute/service.mjs:127)；[service.mjs:148](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/src/compute/service.mjs:148)；[service.mjs:68](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/src/compute/service.mjs:68)。

问题：JobSpec.data_labels 只由显式 input_ids 的工件标签产生；upload 操作只在 input_ids 非空时强制。实际 wire 始终包含 code，并可包含 request.json/fixed-results.json 等 fixed_files。代码安全审查仅登记 SECURITY_REVIEWED 与任务类型，不登记数据标签或出站字节的上传授权。

影响：只有 execute/probe、没有 upload 的 SSH/Slurm 授权仍能发送没有显式 input_ids 的代码。嵌入代码或固定文件的 UNKNOWN/PRIVATE 内容没有可信 PUBLIC/SYNTHETIC 标签门；人工安全审查不等于独立数据传输授权。文档要求审查来源，但无法补足执行门中的字段与检查。Colab 当前强制拒绝执行，故该路径对当前 Colab submit 不可达。未运行实际外传。

建议：远端 submit 始终要求 upload；将 code、固定输入/结果与必要元数据纳入完整出站内容或逐项不可变工件的可信分类和范围授权，绑定哈希、目标后端与来源，变更或撤销后在最终发送前再验证。内置 renderer 的公共代码可预分类，但用户数据和衍生结果不能因此获得公共标签。

依据：附件 §7.1 按操作分离传输权限；附件 §7.2 数据外传与代码/输入绑定；附件 §7.3 云端数据默认 PUBLIC/SYNTHETIC。证据类型：静态确认，未生成利用代码或实际外传/入侵复现。

### [P2] RC-SEC-003：远端 dispatch 未重验签名环境包身份与落盘 fixed_files

位置：[service.mjs:123](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/src/compute/service.mjs:123)；[runner.py:239](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/workers/compute/runner.py:239)；[runner.py:359](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/workers/compute/runner.py:359)；[runner.py:362](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/workers/compute/runner.py:362)。

问题：Workbench 提交前重探测完整 lockedEnvironment；runner 启动时仅重验 request spec、代码、解释器文件与显式 inputs。spec.environment.locked.packages 的 importFileSHA256/metadataMD5/identity 等证据未在 dispatch 再探测，fixed_files 写入 /inputs 后也未按已签名内容重新验字节。

影响：排队/延迟启动期间软件包或固定 recipe 输入发生变化，作业仍可沿用旧版本 READY 和旧计划身份执行，结果环境记录与实际执行可能不一致。fixed_files 已包含在 wire HMAC 中，问题是使用落盘副本前缺少对应检查；不宣称存在无签名 permit 接受。

建议：在计算副作用前使用与计划一致的固定探针对实际环境做结构化身份核验，并验证所有 fixed_files/recipe 落盘字节；不一致时停止并要求新计划与审查。控制 fingerprint 的稳定字段与 JS/Python 序列化协议，避免把 probe 时间等易变字段加入身份摘要。

依据：附件 §7.2 远端启动前再次检查环境与输入；附件 §8 最终发送/启动前核实 JobSpec；附件 §9 真实环境和复现证据。证据类型：静态确认，未生成利用代码或实际外传/入侵复现。

## 独立验证

| 验证 | 结果 | 范围 |
|---|---|---|
| `node --test tests/workbench/compute.test.mjs tests/workbench/compute-local.test.mjs` | PASS，22/22，0 skipped | [独立日志](compute-contract-tests.log)；3 个 LIVE_LOCAL 测试验证真实本机隔离、子进程终止、OOM。版本 gate 在 fixture 中替代，不能记为真实版本集成通过。 |
| `PYTHONDONTWRITEBYTECODE=1 python3 tests/workbench/compute_runner_test.py` | PASS，6/6 | [独立日志](runner-contract-tests.log)；自行创建的临时策略/合成 permit，未使用账户或真实调度器。 |
| 2 个良性 JS/Python canonical 摘要一致性样本 | PASS，2/2 | [独立日志](canonical-consistency.log)；覆盖整数/null/布尔/Unicode 与控制字符，不证明任意 JSON 序列化。 |
| `git diff --check` | PASS | 格式检查；不是安全认证。 |

运行环境：Node v24.13.0，Python 3.12.10。已有测试没有覆盖远端撤销同步、无 input_ids 的代码上传门或排队后完整环境/fixed_files 身份再验证；测试全部通过不推翻上述静态发现。

## 已核查的执行边界

- 用户授权、分类与审查没有模型签发工具；认证 Science 页面使用 connection 认证、Origin 和 CSRF，授权存储位于项目外。
- code/plan/grant/review/labels 是项目范围的不可变记录；提交前重新审查，单宿主 Store 事务保留原子资源准入与幂等性。
- `science_run`、PlotManager、Shiny Apply 和 Figure Intelligence 的科学计算进入 ComputeService；旧 kernel execute 明确拒绝。固定元数据探针与 Shiny UI 进程仍属于宿主执行边界。
- SSH 传输固定入口、shell quote、严格主机校验、禁 agent forwarding；没有裸命令执行工具。Slurm 用结构化参数/固定模板与 comment/user/提交时间归属核验。真实部署仍未运行。
- 本机测试证实只读输入、独立输出、网络/挂载/环境、CPU affinity/seccomp、cgroup 取消/超时/OOM 路径。不能推广为所有系统和所有传递依赖均安全。
- Reviewer/配置模型 endpoint 对完整请求摘要要求可信 PUBLIC/SYNTHETIC 分类与限定目标授权；科学审查不签发 compute permit。
- 结果收集要求真实停止、退出 0、声明工件、大小与 SHA-256；科学审查保留 NOT_RUN。
- Colab 当前执行强制拒绝，动态 MCP 工具不直接注册给模型，能力布尔值不能启用执行。该拒绝符合真实能力尚未验证的限制，未把它记作可用的完整 Colab 计算实现。

## 实现限制与 NOT_RUN

以下是明确的实现限制，不作为已证实安全绕过：磁盘硬配额、GPU 设备隔离、费用计量、通用 checkpoint/resume、受管 Nextflow controller、远端公共 Shiny 与跨设备 Colab 桥接尚不可用；要求无法落实的硬约束应继续拒绝。宿主通用 shell/MCP 与用户显式 CLI/replay 属于插件外边界，整个 Agent 不可绕过安全承诺不成立。

真实 SSH、Slurm、个人 Colab 的账户、节点、队列、长运行、中断、回收、重启、R 与桥接均 **NOT_RUN**。真实模型调用、费用、私有/患者数据传输、独立人类或第三方认证、独立候选包安装核验亦 **NOT_RUN**。这些未运行项目与确认的可见代码缺陷分开记录。

仅进行静态检查、现有受控本机测试和良性序列化交叉检查；没有连接第三方目标、读取真实凭证、上传本地代码、安装远端组件、修改产品源码/版本/包、push 或发布。写入内容仅限本审计目录。

修复 RC-SEC-001/002/003 后需审查新版差异并补充相应防御性合同验证，再决定是否可改为 APPROVE_WITH_LIMITS。
