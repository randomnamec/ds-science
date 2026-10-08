# 0.10.0-dev.8 独立安全复核

最终结论：**APPROVE_WITH_LIMITS**。先前确认的 RC-SEC-001/002/003/004/005 已在冻结 dev.8 的受管执行范围内修复；本轮没有遗留确认的 P0–P3 发现。该结论限定于本报告的源码路径、实际测试与冻结包身份，**不等于真实 SSH/Slurm/Colab 验收、整个宿主不可绕过保证或第三方认证**。

审查者为独立 AI 子上下文，与实现者分开核查；不是独立人类或第三方安全认证。审查 base 为 `65d40823d697e32f50caf2e98327a0cf962d95a4`，候选 `0.10.0-dev.8`，协议 `compute-runner/3`。dev.6 [初审](security-review.md)、dev.7 [REQUEST_CHANGES 冻结复核](security-rereview.md)及各阶段/失败证据均保留，不被本报告覆盖。

## RC-SEC-005 的独立关闭依据

[ComputeService](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/src/compute/service.mjs:200)登记正在提交的作业；[reconcile](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/src/compute/service.mjs:205)不会对本进程尚在飞行的请求释放预留，准入响应成功明确保持 HELD。取消请求通过 [user_cancel_pending](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/src/compute/service.mjs:231)持久保存，接受之后和后台 tick 继续执行拥有作业的取消，不因 in-flight 保护丢失用户意图。

未知结果或重启后的核实发送签名 CLOSE_ADMISSION 请求，绑定 action/backend/project/job/spec。运行器 [admission_lock](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/workers/compute/runner.py:149)位于受保护、未挂载的 state_root，等待最多 10 秒；[submit](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/workers/compute/runner.py:294)与 [reconcile](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/workers/compute/runner.py:424)共用同一每作业锁。只有锁内确认没有作业目录时才持久关闭墓碑，迟到提交在同锁内被拒绝。已存在目录但 owner 或 request 尚未持久化的模糊情况保留 UNKNOWN/HELD；普通 NOT_FOUND 不再释放。Workbench 只接受 job/spec/project 绑定的 admission_closed+verified_absence 证明或真正终止证据。旧协议不能出具新的可释放证明。

独立防御合同验证：延迟的合成提交期间预留保持、额外准入被拒绝、取消衔接、普通缺失不能释放、签名关闭可持久化、迟到提交被拒绝且没有计算命令、缺 owner/request 的目录继续保持未知。仅运行已有良性测试，没有生成利用代码或实际超额攻击复现。真实共享 Slurm scratch 的文件锁与持久化语义仍是 NOT_RUN。

RC-SEC-001 的远端撤销账本/监督重读、RC-SEC-002 的完整出站代码/固定数据/metadata 上传授权、RC-SEC-003 的实际环境/固定字节启动复验、RC-SEC-004 的统一 exact environment RPC 门在 dev.8 保持有效。前轮安全代码、数据外传与科学审查范围没有混为同一种批准。

## 独立执行与包核对

- [完整 Node 合同](dev8-node-final-all-independent.log)：**130/130 PASS，0 skipped**。其中 [计算合同](dev8-compute-contract-tests.log) **26/26 PASS**，是完整套件的子集。
- [runner 合同](dev8-runner-contract-tests-final.log)：**11/11 PASS**；diff-check PASS。
- [冻结包核对](dev8-package-verification.json)：全部普通文件与 manifest、当前冻结源码逐字节一致；声明发布集合、产品/根包成员对应一致，无危险路径、重复/链接/非普通成员或特殊/组及其他用户可写权限。审查 [源码 SHA 清单](dev8-source-sha256.txt)没有漂移。仅使用只读 tarfile 检查，不运行归档代码。

| 冻结包 | SHA-256 | 字节 / 文件 |
|---|---|---|
| `dist/dsh-science-workbench-0.10.0-dev.8.tgz` | `f44ee0a264395979b660b11c46893980400c950a5c069d22226c5d5d57838232` | 8,050,693 / 2,113 |
| `dist/dsh-science-workbench-0.10.0-dev.8-root.tgz` | `8a060eae5d7a2872ced8fc1a2e00a4f3164f02e095e337b0cabfef2d200ac6c7` | 8,124,709 / 2,115 |

另外独立检查了实现者保存的 [两语言受控作业证据](dev8-managed-evidence-inspection.json)：10 个作业完成、终止确认、退出 0、工件 VERIFIED，未再出现原“确认不存在后仍准入”记录，scientific_review 仍为 NOT_RUN。原生候选报告记录 3 项本机检查通过、0 付费模型调用与 realRemote=NOT_RUN；这些资料是实现者执行、审查者核对，不冒充独立重跑或远端验收。

## 必须保留的边界

真实 SSH/Slurm/个人 Colab 的账户、节点、队列、长运行、终止、回收、运行时重启、R、跨设备桥接，以及 Slurm 共享文件系统锁语义均 **NOT_RUN**。真实模型/费用/私有或患者数据外传、独立人类/第三方认证与整个宿主普通 shell/原始 MCP 的不可绕过保证亦 **NOT_RUN**。候选包独立安装未由本子上下文重新执行；本机安装证据仅被检查。

磁盘硬配额、GPU 设备隔离、费用计量、通用 checkpoint/resume、受管 Nextflow controller 等仍不可用；要求这些硬约束应继续拒绝。Colab 作业仍强制拒绝。运行库挂载仍需可信管理员审核为专用、无凭证环境；已声明直接身份检查不证明完整传递依赖供应链或科学有效性。资源准入仍依据单宿主 Store 的声明边界，不能扩大为多宿主/全部 Agent 的安全承诺。

后续只有在具体环境获得明确授权并完成实际验收后，才可增加 LIVE_REMOTE_PASS 或相应能力保证。当前限范围批准允许将冻结候选提交审查，不替代发布/合并授权。未连接第三方目标、访问真实凭证、上传代码、修改产品源码/版本/包或 push。
