#!/usr/bin/env python3
"""Close Phase 2 documentation from existing evidence; never starts a host."""
import datetime
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read(name):
    return json.loads((ROOT / name).read_text())


def write(name, value):
    (ROOT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def append(name, marker, text):
    path = ROOT / name
    before = path.read_text()
    if marker not in before:
        path.write_text(before.rstrip() + "\n\n" + text.strip() + "\n")


now = datetime.datetime.now(datetime.timezone.utc).isoformat()
results = read("docs/PHASE2_TEST_RESULTS.json")
inspection = read("audit/phase2/final-inspection.json")
package = read("audit/phase2/latest-package.json")
assert results["status"] == inspection["status"] == "PASS"
assert len(results["checks"]) == 24
assert all(x["result"] == "PASS" for x in results["checks"])
assert len(results["original_parent_results"]) == 34
parents = {x["id"]: x["result"] for x in results["original_parent_results"]}
passed = [k for k, v in parents.items() if v == "PASS"]
assert len(passed) == 11
assert all(x["stopped"] for x in inspection["owned_processes"])
assert all(x["closed"] for x in inspection["ports"])
sha = hashlib.sha256((ROOT / package["file"]).read_bytes()).hexdigest()
assert sha == package["sha256"] == inspection["package"]["sha256"]

path = ROOT / "docs/ADR-020-PERSISTENT-RECEIPTS.md"
text = path.read_text().replace("状态：Phase 2 IMPLEMENTING。", "状态：Phase 2 IMPLEMENTED / VERIFIED（2.0，限定合成开发范围）。")
if "## 实施与兼容证据" not in text:
    text += """
## 实施与兼容证据

本决定由根 PHASE2_AUTHORIZATION.md 第 7 节明确授权，原 v1 文件和 Phase 0/1 回执没有迁移写入。新 schema 为 2.0；worker/compat.py 仅提供只读降级视图，不为旧记录填充不存在的内核消息或退出码。schema 本身不能证明执行真实，需结合真实宿主事件、broker 回执和登记成果。

最终包 0.2.0-phase2.14 的真实请求以及历史回执、显式非法样本已做兼容验证，见 [schema 结果](../audit/phase2/runs/schema-1790440289609656000/results.json)。匹配 reply/idle 的存活请求退出码为 null；Python raise、R stop 和打印伪造成功均不成功；实际进程退出、取消、超时与 unknown 分别保留。子进程分支为 schema 约束兼容测试，本阶段没有向用户开放该后端。原有两份 schema 与验收文件的字节不变由 [最终检查](../audit/phase2/final-inspection.json) 记录。
"""
path.write_text(text)

append("docs/DECISION_LOG.md", "## 2026-09-27 Phase 2 完成追加", """
## 2026-09-27 Phase 2 完成追加（Asia/Shanghai）

前述阶段的“未授权”是当时的历史状态；本次根 PHASE2_AUTHORIZATION.md 与用户请求明确授权 Phase 2。Phase 0/1 原结论、失败和产物保留。当前结果为 PASS — SYNTHETIC_DEV_ONLY；不代表完整科研 agent 或 Claude Science 对标完成。

| ID | 决定与状态 | 实际依据与限制 |
|---|---|---|
| ADR-020 | 持久内核请求与 OS 退出码分开；IMPLEMENTED / VERIFIED | [ADR-020](ADR-020-PERSISTENT-RECEIPTS.md)、schema 2.0 与真实双语言/旧记录兼容；v1 不改写，存活内核 exit=null，不伪造 0 |
| ADR-021 | 根清单保留，修正声明读取权限；IMPLEMENTED / VERIFIED | [ADR-021](ADR-021-MODULE-RESOLUTION.md)；同宿主旧策略 139 导入失败、新策略 0；仓库外两 profile、两种 CWD 通过。替代 ADR-018 临时规避，不改上游/兼容检查 |
| ADR-022 | 显式 launcher + 私有 broker + 真 Python/R Jupyter 内核；IMPLEMENTED / VERIFIED | macOS 不支持嵌套 sandbox，可信 broker 独立启动，各内核单独 OS 策略；scope 含项目/agent/环境/语言；拒绝任意代码；不是完整同 UID 恶意代码沙盒 |
| ADR-023 | 冻结字节与 SQLite/WAL 事实链、staging/seal/DB 分步提交；IMPLEMENTED / VERIFIED | 本地 APFS；descriptor-relative 校验、单写事务/revision、独立成果副本与 hash；故障点对账与篡改检测；不保证任意并发多文件原子快照 |
| ADR-024 | 真实环境规范与安装实例分离；IMPLEMENTED / VERIFIED | 193 个锁定包；env2 由已安装包 bootstrap 重建；同项目切换实际 prefix，新环境/配方/运行身份，旧记录不变；两语言均空内核复跑；像素/字节相等未声明 |
| ADR-025 | 只接受 SYNTHETIC_DEV_ONLY 的 Phase 2 PASS；CONFIRMED_BOUNDARY | 24 类必需断言通过；硬内存不强制，OOM NOT_RUN；scripted provider 不等于 DeepSeek；原 34 项仅 11 项 PASS，其余独立保留未测与局部覆盖 |
| ADR-026 | 完成并停止本阶段资源；COMPLETED_SCOPE | 最终 .14 原生卸载/重装/回放、两实例停机，239 个拥有身份无存活内核，端口关闭、连接文件清零；保留数据/失败；Phase 3、push、发布均未授权 |

实施、源码、测试和局限见 [Phase 2 总结](PHASE2_SUMMARY.md)、[结果](PHASE2_TEST_RESULTS.json)、[失败与复测](../audit/phase2/FAILURES_AND_RETESTS.md) 和 [证据清单](../audit/phase2/EVIDENCE_MANIFEST.json)。NEXT_PHASE_AUTHORIZED: NO。
""")

append("docs/IMPLEMENTATION_BACKLOG.md", "## 2026-09-27 Phase 2 完成与剩余待办", """
## 2026-09-27 Phase 2 完成与剩余待办

上文保留 Phase 0/1 时点计划；本次 Phase 2 已由用户单独授权并完成。最新范围以 [Phase 2 总结](PHASE2_SUMMARY.md) 和 [24 类结果及 34 项映射](PHASE2_TEST_RESULTS.json) 为准。当前停止，Phase 3 未授权。

| 工作 | 当前结果与证据 | 剩余边界 |
|---|---|---|
| P2-PRE-01 安装/根清单解析 | DONE；固定 591 包宿主闭包、原生插件仓库外双 profile 安装与双 CWD；ADR-021 | 其他平台、其他 Node/DSH/npm 包等同性未测 |
| P2-PRE-02 / P2-01 科学事实 | DONE；描述符校验、冻结输入/代码、SQLite revision/幂等、真实回执、分步提交/崩溃对账 | 单个合成输入；没有 NAS、多用户原子事务或任意同 UID 防篡改保证 |
| P2-PRE-03 / P2-02 两种内核 | DONE；真实 Python/R 持久状态、scope/队列/取消/错误/限额/恢复；schema 2.0 | 硬内存配额与 OOM NOT_RUN；任意生成代码未开放 |
| P2-03 成果与复现 | DONE；双语言表/图、不可覆盖版本、篡改发现、脏状态负例、干净内核、第二 prefix 重建 | 数值/图像结构检查，不作逐像素相等或科学方法正确性声明 |
| Phase 1 当前回归 | DONE；最终 .14 的 A01/A02/A04、原三工具及普通 preset 范围检查 | 原 Phase 1 历史不覆盖；其他 23 父项仍 NOT_RUN |

后续仅为未授权候选，不开始执行：

- P3-00：先决定受审代码目录的扩展流程、强进程/内存边界与资源限额；若开放任意模型代码或真实数据，必须另立威胁模型及验收，不能沿用本次开发 PASS。
- P3-01～03：最小连接器、证据/主张/审查链、真实 DeepSeek tool calling/取消/usage 与端到端科研任务。网络范围、许可、模型预算须另行明确；本次预算为 0。
- C05：安全硬内存限额后才做真实 OOM；C07：本地恢复已测，远程任务对账仍需未来授权。E01/E02/E05/E06 完整安全矩阵未覆盖。
- F01/F02：独立研究者干净安装评测、独立科学审查；D06：同模型/预算/任务对照。不得用 24 类合成测试或总计数代替这些验收。
- 跟踪系统 Python 的一次只读 SQLite 辅助检查瞬时失败，根因 UNKNOWN；固定产品 SQLite 和同一辅助命令复试通过，原失败保留。跨平台/升级时复查。

本阶段没有进入 Phase 3，没有 publish/push。生产 DSH 0.1.1-rc.2 不变且兼容性仍 NOT_RUN。
""")

path = ROOT / "docs/COMPATIBILITY.md"
text = path.read_text()
if "以下 Phase 1 内容为历史" not in text:
    text = text.replace("# Phase 1 兼容矩阵", "# 兼容矩阵与历史\n\n以下 Phase 1 内容为历史，当前 Phase 2 结果见文末追加；不把旧工作规避或旧能力缺失当作当前结论。\n\n## Phase 1 历史", 1)
path.write_text(text)
append("docs/COMPATIBILITY.md", "## Phase 2 当前构建", """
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
""")

baseline_lock = read("audit/phase2/baseline/UPSTREAM_LOCK.json")
lock = read("docs/UPSTREAM_LOCK.json")
area = Path("/Volumes/d/dsh-science-phase2-jk64pmrh")
lock.update({
    "schema_version": "1.1",
    "phase1_history": baseline_lock,
    "actual_cli": str(area / "host/.packages/d5208b8b70885425/lib/bin.js"),
    "method": "Exact Phase1 pinned source-build bytes in independent declared dependency closure; no floating resolution, no upstream modifications",
    "source_dirty": inspection["source_dirty"],
    "verified_at": inspection["at"],
    "test_homes": [str(area / "dsh-home"), str(area / "second/dsh-home")],
    "test_ports": [18981, 18982],
    "phase2": {
        "status": "PASS", "scope": "macOS arm64 Node 26.5.0; SYNTHETIC_DEV_ONLY",
        "portable_entry": str(area / "host/cli/lib/bin.js"),
        "host_archive": "dist/dsh-host-0.1.7-rc.2-477b4f4-osx-arm64.tgz",
        "host_archive_sha256": hashlib.sha256((ROOT / "dist/dsh-host-0.1.7-rc.2-477b4f4-osx-arm64.tgz").read_bytes()).hexdigest(),
        "closure_manifest": "audit/phase2/host-closure.json",
        "closure_packages": len(read("audit/phase2/host-closure.json")["packages"]),
        "module_resolution": "docs/ADR-021-MODULE-RESOLUTION.md",
        "root_manifest_retained": True, "compatibility_exemptions_used": False,
        "final_inspection": "audit/phase2/final-inspection.json",
        "instances_stopped": True,
    },
})
write("docs/UPSTREAM_LOCK.json", lock)

state = read("PROJECT_STATE.json")
state.update({
    "implementation_status": "PHASE2_COMPLETE_SYNTHETIC_DEV_ONLY",
    "authorized_phase": 2, "completed_phases": [0, 1, 2],
    "next_action": "STOP: Phase 2 complete; Phase 3, publication and push are not authorized",
    "MODEL_LIVE_TEST": "NOT_RUN", "NEXT_PHASE_AUTHORIZED": False,
    "phase2_environment_verified": True,
    "environment_verification_scope": "BOUNDED_PARTIAL: Phase2 fixed isolated Python/R environments and native host tested with synthetic data only; production and credentials not inspected beyond selected non-sensitive metadata",
    "missing_or_unknown": [
        "Production DSH 0.1.1-rc.2 source/dependency mapping and compatibility remain unverified; production not changed",
        "Actual external model/provider configuration, credential validity and future authorized model budget; MODEL_LIVE_TEST NOT_RUN",
        "Claude Science restricted internals/version/license remain UNKNOWN; no restricted reverse engineering or proprietary code reuse",
        "Complete installed/enabled scientific plugin inventory outside bounded metadata/current session catalog",
        "Community plugin compatibility and all third-party histories/licenses beyond reviewed dependencies",
        "Public connector live behavior, literature/content licensing, independent scientific review and controlled comparison",
        "Strong isolation for arbitrary or same-UID malicious code, real/sensitive data and remote/multiuser execution unsupported",
        "Hard-memory enforcement absent; safe OOM test NOT_RUN; C05 and full E06 not passed",
        "Remote reconciliation not implemented; C07 local portion only",
        "Other DSH/Node/OS versions, npm artifact equivalence, new-user independent evaluation and environment upgrades NOT_RUN",
        "System-Python read-only SQLite helper transient failure root cause UNKNOWN; pinned product SQLite and identical retry passed; original failure preserved",
    ],
})
state["phase2"] = {
    "status": "PASS", "scope": results["scope"], "completed_at": now,
    "authorization": "PHASE2_AUTHORIZATION.md",
    "source_commit": lock["commit"], "host_version": lock["version"],
    "plugin_version": "0.2.0-phase2.14", "package": package["file"], "package_sha256": sha,
    "test_results": "docs/PHASE2_TEST_RESULTS.json", "summary": "docs/PHASE2_SUMMARY.md",
    "evidence_manifest": "audit/phase2/EVIDENCE_MANIFEST.json",
    "passed_subtest_categories": [x["id"] for x in results["checks"]],
    "count_policy": results["count_policy"],
    "original_parent_results": parents, "full_parent_pass_count": len(passed),
    "test_mode": "REAL_HOST_SCRIPTED_PROVIDER_REAL_PYTHON_R",
    "python_kernel": "PASS", "r_kernel": "PASS", "clean_kernel_reproduction": "PASS_BOTH_LANGUAGES",
    "environment_rebuild": "PASS_SECOND_INDEPENDENT_PREFIX_BOTH_LANGUAGES",
    "receipt_schema": "2.0; original v1 bytes and records preserved",
    "isolation_mode": "SYNTHETIC_DEV_ONLY", "hard_memory_limit": "NOT_ENFORCED", "OOM_TEST": "NOT_RUN",
    "model_budget": 0, "MODEL_LIVE_TEST": "NOT_RUN", "SCIENTIFIC_REVIEW": results["SCIENTIFIC_REVIEW"],
    "real_research_data_used": False, "production_dsh_changed": False,
    "production_verification_scope": inspection["production_limit"],
    "test_instances_stopped": True, "test_plugins_uninstalled": True,
    "NEXT_PHASE_TECHNICALLY_READY": True,
    "technical_readiness_scope": "Completed Phase2 prerequisites allow planning a separately authorized Phase3; not production readiness or authority to start",
    "NEXT_PHASE_AUTHORIZED": False,
}
write("PROJECT_STATE.json", state)

(ROOT / "README.md").write_text("""# dsh-lab-science

Phase 2 已完成：原生 DSH 插件通过真实 Python/R 持久内核、成果版本、确定性核查、干净复跑和第二独立环境重建的限定验收。状态 **PASS — SYNTHETIC_DEV_ONLY**；不代表完整科研工作台、科学发现效果或 Claude Science 对标通过。

- [Phase 2 完成报告](docs/PHASE2_SUMMARY.md) · [测试结果](docs/PHASE2_TEST_RESULTS.json) · [证据清单](audit/phase2/EVIDENCE_MANIFEST.json)
- [本地安装与复核](docs/PHASE2_GETTING_STARTED.md) · [运行与契约](docs/PHASE2_RUNTIME_AND_CONTRACTS.md) · [兼容表](docs/COMPATIBILITY.md)
- [实际源码](packages/dsh-lab-science/README.md) · [可安装包 0.2.0-phase2.14](dist/dsh-lab-science-0.2.0-phase2.14.tgz)
- [合成示例与成果索引](audit/phase2/example-artifacts/index.json) · [Python 中文报告](audit/phase2/example-artifacts/python-report.md) · [R 中文报告](audit/phase2/example-artifacts/r-report.md)
- [Phase 1 历史](docs/PHASE1_SUMMARY.md) · [Phase 0 历史](docs/PHASE0_SUMMARY.md)

固定 DSH 0.1.7-rc.2 / 477b4f420553e8a52c2fbccc464d7561b239c443；生产 0.1.1-rc.2 未修改。根开发清单解析已修复并在仓库外安装验证。原 34 项当前仅 11 项 PASS，局部覆盖另记。硬内存/OOM、外部模型、独立科学审查和真实数据仍未验证。

本阶段两实例已停止、测试插件已卸载，合成数据、成果和历史失败保留。MODEL_LIVE_TEST: NOT_RUN。NEXT_PHASE_AUTHORIZED: NO。未发布、未 push。
""")
print(json.dumps({"status": "PASS", "at": now, "updated": ["PROJECT_STATE.json", "docs/UPSTREAM_LOCK.json", "README.md", "docs/ADR-020-PERSISTENT-RECEIPTS.md", "docs/DECISION_LOG.md", "docs/IMPLEMENTATION_BACKLOG.md", "docs/COMPATIBILITY.md"], "parent_passes": passed}))
