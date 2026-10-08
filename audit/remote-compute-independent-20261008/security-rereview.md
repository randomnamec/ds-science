# 0.10.0-dev.7 独立复核（冻结候选）

最终结论：**REQUEST_CHANGES**。RC-SEC-001/002/003/004 已修复，但最终真实受控作业证据核对发现新的 **P1 RC-SEC-005**。归档完整性通过不代表该竞态已消除。

审查者：独立 AI 子上下文，与实现者分开判定；不是独立人类审查或第三方安全认证。保留 dev.6 [初审](security-review.md)、dev.7 [首次阶段记录](security-rereview-source-stage.json)及 [包冻结前源码结论](security-rereview-source-complete.json)。此前源码范围的限范围批准，在追加最终运行证据后修订为本报告的 REQUEST_CHANGES。

## [P1] RC-SEC-005：提交尚在飞行时，核实“未找到”提前释放资源预留

位置：[冻结 service.mjs:194](frozen-dev7/src/compute/service.mjs#L194)、200、203、249/252 行。对应产品绝对路径为 `/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/src/compute/service.mjs`；行号以 SHA256 已核对的 dev.7 冻结副本为准，后续源码可能进入新版本。

`submit` 建立 SUBMITTING/HELD 记录后等待后端调用。此时后台 tick 或显式 reconcile 会把没有 remote_id 的 SUBMITTING 记录送去核实。原请求尚未创建运行器目录时返回 NOT_FOUND，`reconcile` 接受 verified_absence=true 并将预留置为 RELEASED。原请求随后仍可能实际准入，`submit` 再置 SUBMITTED，却没有恢复预留。因此新任务可以使用已提前释放的额度；单宿主数据库事务不能保护跨 await 的这段时间。

[既有良性执行证据](dev7-inflight-reconciliation-evidence.json)中，Python 作业 `compute-job-cb1fa903-eac0-4e92-afdc-d54c061737b9` 于 09:54:30.549Z 创建，在 09:54:30.789Z 才登记 submitted，同时保留 `{status:NOT_FOUND,verified_absence:true}`。另一作业 `compute-job-e7f7f2f2-12ab-42ad-98fb-56870b20838f` 也有相同记录。它们最终完成，不证明较早的资源释放正确。本审查没有执行实际超额准入测试或攻击复现，也不声称已发生超额事件。

建议：活跃本进程提交不能被 reconcile 当作确定不存在；跨重启/未知结果则需要签名绑定 backend/project/job/spec 的关闭准入证明。受保护的每作业锁应同时覆盖 submit 与关闭/核实，先确认没有 request/owner/已被调度器接受的可能，再持久关闭墓碑；后来的提交必须锁内拒绝。存在目录但缺 owner 的模糊调度结果仍保留 UNKNOWN/HELD；只有绑定的不可逆关闭/缺失证明或可信终止证据才能释放额度。修复应进入新候选/协议，dev.7 包保持不可变。该范围由主代理接受并安排下一版本，不在本报告中假定已修复。

## 已关闭的初审问题

| 发现 | 独立源码复核 |
|---|---|
| RC-SEC-001 P1，远端撤销未同步 | 已修：签名撤销 RPC、项目持久账本、dispatch/heartbeat 重读、有界持久重试及待清理阻断准入。 |
| RC-SEC-002 P1，代码/固定内容上传遗漏 | 已修：无 input_ids 仍需 upload，预检/完整 wire 真实用户分类和范围授权，permit 绑定完整摘要/标签/upload grant，上传授权撤销关联所属作业。 |
| RC-SEC-003 P2，启动环境/固定输入未复验 | 已修：启动前重验 signature/spec/code/input/fixed_files/真实包与解释器身份，不把 admission TTL 当作排队后作业时限。 |
| RC-SEC-004 P2，实际环境 RPC 依赖列表未进门 | 已修：remoteEnvironment 对实际 action/language/packages 请求在 RPC 前后授权，VersionPolicy/plot/direct probe 按实际后端类型汇入同门。 |

## 冻结包独立核对

| 包 | SHA-256 | 字节 / 文件数 |
|---|---|---|
| `dist/dsh-science-workbench-0.10.0-dev.7.tgz` | `0184c7c30a067392125b52ad72186e6adfa77ffcd368e306e21b67254665d33e` | 8,048,911 / 2,113 |
| `dist/dsh-science-workbench-0.10.0-dev.7-root.tgz` | `70fb0872df38c4f4dac3bf55f18842020b4db6967d661e9a8079497083c49ecb` | 8,122,397 / 2,115 |

两包全部普通文件与各自 manifest 及 dev.7 源码逐字节一致；发布集合与 package.json 声明一致，产品/根包成员对应一致。没有危险路径、重复成员、链接/非普通成员或特殊/组及其他用户可写权限。使用独立 Python tarfile 只读核对，不执行归档代码。详细证据：[dev7-package-verification.json](dev7-package-verification.json)。审查功能源码的 [SHA 清单](dev7-source-sha256.txt)在包核对时没有漂移。

独立最新回归：[完整 Node 合同](dev7-node-final-all-independent.log) **129/129 PASS，0 skipped**；其中 [计算合同](dev7-compute-contract-tests-metadata-final.log) **25/25 PASS**；[runner 合同](dev7-runner-contract-tests-metadata.log) **9/9 PASS**；diff-check PASS。新增 metadata 测试的早先 fixture 失败 [原日志](dev7-compute-contract-tests-metadata.log)保留，未被改写。现有全部通过的测试未覆盖 RC-SEC-005，不能据它们批准该准入路径。

真实 SSH、Slurm、个人 Colab 的账户/节点/队列/长运行/终止/回收/重启/R/桥接，真实模型/费用/私有数据外传，独立人类或第三方认证，整个宿主普通 shell/MCP 的不可绕过保证仍 **NOT_RUN**。磁盘硬配额、GPU 设备隔离、费用计量、通用恢复等尚不可用；Colab 计算继续强制拒绝。完整运行依赖供应链和新包独立安装认证不在本审查证据内。

未连接第三方目标、访问真实凭证、上传代码、修改产品源码/版本/包或 push；仅写本独立审计目录、执行已有良性本地合同并读归档与既有受控证据。
