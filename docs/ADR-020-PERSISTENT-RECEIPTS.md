# ADR-020：持久内核请求回执（2.0）

状态：Phase 2 IMPLEMENTED / VERIFIED（2.0，限定合成开发范围）。原 science-record.schema.json 与全部 Phase 0/1 记录保持不变。新科学事实采用独立 schemas/science-execution-v2.schema.json；v1 读取只投影原字段，不推断或补造新证据。工具公共 envelope 的 ok 表示请求被处理，内含运行状态可为 failed/cancelled/unknown；不等同科学成功。

持久内核执行用 request_status 与 kernel_process_exit_code 分开：活着的 kernel 退出码必须 null，execution_backend=JUPYTER_KERNEL。成功请求须收到同 msg_id 的 execute_reply(status=ok) 与 IOPub idle，没有 error，中间输出归属一致；预期成果全部经 broker 验证后 artifact_commit=committed，才可将运行标为 succeeded。进程退出观察仅在退出后登记实际 returncode。子进程后端（本阶段未开放）成功仍要求真实 exit_code=0。

执行、成果提交、确定性核查、复现分别记录。第一遍成功运行 reproduction=NOT_RUN。核查不改旧 receipt；复现是新的 run 与独立 ReproductionRecord，不以模型评价或 stdout JSON 决定状态。取消/超时为终态，kernel 被污染后关闭，generation 不再复用。迟到消息写审计，不追加到旧成果或下一 run。

SQLite broker 事务保存 project revision 和内容标识；不可变 JSON payload 配合单写事务、request key 唯一约束。文件先在 staging 持久化并构造 manifest，再原子改名 sealed，最后提交数据库。崩溃恢复将未结束 run 标 unknown，不自动补跑；孤立 seal 对账为 orphan，不把只存在文件判作科学成功。用户重新执行必须显式请求。

Jupyter 协议依据：[官方消息规范](https://jupyter-client.readthedocs.io/en/stable/messaging.html)。execute_reply 与 idle 是不同消息，后台输出可能晚于 idle。实现不支持未关闭的背景产物写入；审核示例同步完成并关闭文件，执行后内容稳定性复核，封存独立字节副本。此处不声称任意恶意同用户代码无法修改文件。

## 实施与兼容证据

本决定由根 PHASE2_AUTHORIZATION.md 第 7 节明确授权，原 v1 文件和 Phase 0/1 回执没有迁移写入。新 schema 为 2.0；worker/compat.py 仅提供只读降级视图，不为旧记录填充不存在的内核消息或退出码。schema 本身不能证明执行真实，需结合真实宿主事件、broker 回执和登记成果。

最终包 0.2.0-phase2.14 的真实请求以及历史回执、显式非法样本已做兼容验证，见 [schema 结果](../audit/phase2/runs/schema-1790440289609656000/results.json)。匹配 reply/idle 的存活请求退出码为 null；Python raise、R stop 和打印伪造成功均不成功；实际进程退出、取消、超时与 unknown 分别保留。子进程分支为 schema 约束兼容测试，本阶段没有向用户开放该后端。原有两份 schema 与验收文件的字节不变由 [最终检查](../audit/phase2/final-inspection.json) 记录。
