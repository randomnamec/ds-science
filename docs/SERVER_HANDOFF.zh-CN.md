# Science Workbench：服务器迁移与继续测试交接

原交接日期：2026-09-30；服务器续接更新：2026-10-05。本文最初是服务器端接手上下文，原 0.9.2 状态作为历史基线保留；当前服务器候选、命令和哈希已更新为 0.9.4。DSH 0.2.0-rc.2 兼容性与发布证据见 [0.9.4 记录](../audit/workbench-history/0.9.4/dsh-0.2-compatibility-20261005.json)。服务器科研历史验收仍见 [0.9.3 记录](../audit/workbench-history/0.9.3/verification.json)，后续元数据证据等级以 [v2 追加记录](../audit/workbench-history/0.9.3/metadata-evidence-addendum-v2-20261004.json) 为准；用户随后确认的设计表、模型、复核人与合并范围见 [用户决定追加记录](../audit/workbench-history/0.9.3/user-decisions-20261004.json)，用户授权的高级模型复核见 [AI 科学复核追加记录](../audit/workbench-history/0.9.3/ai-scientific-review-addendum-20261005.json)。

## 1. 项目目标与当前基线

用户希望在资源更充足的自有服务器上继续开发、测试一个面向科研人员的 **DeepSeek Harness 原生科研插件**。项目名称为 Science Workbench，借鉴 Claude Science 0.1.53 的设计思想，独立实现科研成果、计算、技能、MCP 与复核流程。原应用的静态观察不等于运行验证，也不代表实现了完整等价产品。

- 私有仓库：<https://github.com/randomnamec/ds-science>，默认分支 `main`。
- 已同步的实现基线：`3b0d36306a56a1340c25f9cc98985d08a90e57a2`。后续交接文档提交可位于其后；服务器应记录自己实际检出的完整 commit。
- 当前产品：`packages/dsh-science-workbench/`，服务器修复候选版本 **0.9.4**。
- 当前安装包：`dist/dsh-science-workbench-0.9.4.tgz`，7,294,503 字节，1,962 个发布文件。
- 当前安装包 SHA-256：`e03ee20ed76e010486f8b745b01f724ffd4e7e376252cd4d3c7b9f0c5ffb5120`。不可变的 0.9.3、0.9.2 包及其原哈希继续保留。
- 当前已验证的 DSH：`0.2.0-rc.2`，官方 tag commit `639ed015397290b3745d163aafe02ffee4aa3f84`，来源 <https://github.com/deepseek-ai/deepseek-harness>。版本矩阵为 0.9.4 ↔ DSH 0.2.0-rc.2、0.9.3 ↔ DSH 0.1.7-rc.2；不得用风险豁免混装。
- Node.js 要求 ≥24，原开发机实际使用 `26.5.0`；原宿主构建使用 `pnpm@11.7.0`。这些是基线，服务器版本需实际记录。
- K-Dense 来源：<https://github.com/K-Dense-AI/scientific-agent-skills>，固定 commit `065b734670d7d990627dbc06a05b5a99be33f1f1`。

根目录 `package.json` 的旧 Phase 版本不是当前插件版本；不要把 `packages/dsh-lab-science/`、`packages/dsh-lab-science-domains/` 或旧 Phase3B 启动器当作当前工作台的入口。README 和历史总结中保留了旧时点内容，包括“未 push”“待输入 key”等，不能据此覆盖新的交付状态。

## 2. 保留的六项设计原则

1. 成果是中心：图、表、报告按版本保存，关联输入、实际代码、环境和审查记录；可以从成果继续研究。
2. 计算状态持续存在：Python/R 在会话内保留变量，用户可以检查和接管；任务调度与科学计算分离。
3. 流程随复杂度展开：小任务直接完成，多阶段或昂贵任务才形成计划和必要的授权。
4. 专业能力按需组合：共享技能与运行时，通过专家 preset 限定工具范围；不要求每个问题都走多代理流程。
5. 审查有生命周期：作者声称修好只进入 `CLAIMED_FIXED`，后续独立上下文复核才可确认 `RESOLVED`。
6. 控制绑定具体对象：批注绑定版本，授权限定对象与次数，计算可中断，会话可分支，任务账本支持恢复。

持久记录不意味着重启后仍保留 Python/R 内存。新宿主、新会话分支或内核重启后可能是 `COLD`，不得伪称热恢复。

## 3. 已完成什么，以及证据的适用范围

| 范围 | 已有证据 | 不能由此推出 |
|---|---|---|
| 原生工作台 | 成果版本、输入关联、SQLite 账本、Python/R、权限、用户接管、分支、复核状态和复跑已做工程检查 | 真实模型能稳定完成所有研究任务 |
| 技能 | 33 项原生方法 + 162 项 K-Dense，共 195 项；支持中文检索、按需加载和资源定位 | 195 套科学环境、账号、权重或 MCP 服务都已经部署 |
| K-Dense 来源与安装 | 1,887 个原始资源文件核对固定 Git tree；1,962 个安装文件核对哈希；保留 43 个上游可执行文件权限 | 上游全部方法经过科学有效性验证 |
| 0.9.2 历史工程验收 | 23 项单元检查 + 17 项技能原生集成 + 31 项核心宿主回归，共 71 项通过 | 71 项真实课题验收通过 |
| 0.9.4 DSH 0.2 兼容版 | 30 项 Node、107 项 Python/迁移/安装检查；正式包安装核对；31/31 核心原生回归及 17/17 技能回归 | 重新运行了 nf-core 或真实 DeepSeek 科研流程 |
| 0.9.3 服务器科研历史验收 | 26 项 JavaScript 基线、技能完整性、17 项 nf-core helper、9 项 Docker 合同、27 项迁移检查及四组原生宿主检查通过 | 真实 DeepSeek 已通过，或已有独立科研人员签字 |
| 0.9.2 历史上游脚本小任务 | `exploratory-data-analysis/scripts/tabular_profile.py` 分析 6 行、2 列合成 CSV，均值 3.5，输出进入成果库 | 已处理真实研究数据，或其余上游脚本都已执行 |
| 数据连接 | 24 类公开数据库适配器、52 项操作；2026-09-28 代表性探测中 23 类 HTTP/格式通过，ZINC 失败 | 全部操作、分页、实体映射、科学含义或当前可用性均已验证 |
| nf-core Docker 与完整流程 | 历史真实 Docker 小任务、参数拒绝和缓存恢复通过；0.9.3 服务器用 12 个本地真实 FASTQ 跑通 6 样本 nf-core/rnaseq，215 个任务中 77 cached、138 completed、0 failed | 生物学分组、重复独立性或结论已经确认，或其他流程/数据集也已验证 |
| Git 交付 | 从 Git 暂存区导出干净副本，23 项单元检查、技能校验和确定性打包通过，包哈希一致 | 克隆仓库自动安装了 DSH 或恢复了旧运行环境 |

这里的计数存在复用，不要把不同版本的 71、91、23 简单相加作为独立覆盖数。`fixture` 表示模拟模型或可执行程序；其中 Python/R 或 Docker 可能真实运行，但不能把模拟模型算作 DeepSeek 验收。

当前总判定为 `ENGINEERING_PASS_CONDITIONAL_COMPUTATION_PASS_AI_EVIDENCE_REVIEW_APPROVED_CONFIRMATORY_BIOLOGY_BLOCKED_MODEL_LIVE_NOT_RUN`。服务器测试宿主已经停止；完整计算链与干净复跑通过，用户授权的独立上下文 `gpt-6-astra` 高强度复核批准其作为严格限定的条件性计算基准，Critical/Important/Minor 均为 0。但按文件名前缀形成的分组仍只允许作为条件性探索；真实条件、剂量单位、化合物、重复独立性和批次缺少一手记录，确认性生物学、独立人类领域验证及科研人员独立稳定使用均未验收。

原设计覆盖矩阵有 44 项：20 项实现、17 项通过宿主适配、6 项部分完成、1 项有意不纳入。部分项包括自动返工调度、子任务技能钩子、R 保留变量的软中断、远端任务自动回收、委派覆盖偏差报告和专用科学对象查看器；后台书签有意未纳入。首轮服务器验收不必把这些全部扩展完。

## 4. 接手时先阅读这些文件

- [当前交付索引](DELIVERY_INDEX.md) 和 [K-Dense 交付](KDENSE_SKILLS_DELIVERY.zh-CN.md)。
- [当前插件 README](../packages/dsh-science-workbench/README.md)、[配置](../packages/dsh-science-workbench/docs/CONFIGURATION.md)、[六项原则](../packages/dsh-science-workbench/docs/SIX_PRINCIPLES.zh-CN.md)。
- [Docker 使用说明](../packages/dsh-science-workbench/docs/NFCORE_DOCKER.zh-CN.md) 和 [nf-core helper 合同](../packages/dsh-science-workbench/skills/science-nfcore/references/commands.md)。
- [0.9.4 DSH 0.2 兼容性验收](../audit/workbench-history/0.9.4/dsh-0.2-compatibility-20261005.json)、[发布清单](../audit/workbench-history/0.9.4/package.json)、[安装核对](../audit/workbench-history/0.9.4/release-install.json)。
- [0.9.3 服务器科研验收摘要](../audit/workbench-history/0.9.3/verification.json)、[发布清单](../audit/workbench-history/0.9.3/package.json)、[安装核对](../audit/workbench-history/0.9.3/release-install.json)。
- [0.9.2 历史验证摘要](../audit/kdense/verification.json)、[技能原生集成](../audit/kdense/native-host.json)、[核心原生回归](../audit/kdense/core-native-host.json)、[安装核对](../audit/kdense/release-install.json)。
- [Docker 历史验收](../audit/nfcore-docker/verification.json)、[真实容器小任务](../audit/nfcore-docker/smoke-final.json)、[Git 干净副本验证](../audit/git-sync/verification.json)。
- [固定宿主信息](UPSTREAM_LOCK.json)、[Git 收录范围](GIT_SYNC.zh-CN.md)、[设计覆盖矩阵](../packages/dsh-science-workbench/docs/COVERAGE.md)。

源码入口：`src/index.mjs` 为服务，`src/tools.mjs` 为工具，`src/store.mjs` 为成果与账本，`src/kernel.mjs` 为计算内核，`src/reviewer.mjs` 为复核，`src/kdense.mjs` 为上游技能适配，`src/ui.mjs` 为成果界面，`mcp/` 为公开数据库接口，`cordis.patch.yml` 为原生 bundle/preset 配置。以上路径均相对当前插件目录。

## 5. Git 克隆不会带走什么

原工作目录是 macOS 上的 `/Volumes/d/codex/ds_science`，不能在服务器照抄其中的绝对路径。

仓库已经排除了密钥、本地 DSH profile、`.phase*` 运行目录、`.science-workbench-test.json`、大部分原始日志、历史测试结果大文件、Claude DMG 和提取资源。不要把这些全部重新加入 Git。主产品自有代码当前仍为私有开发包；K-Dense 文件保留上游许可，`docx/pdf/pptx/xlsx` 四项受独立分发限制的技能未纳入。

服务器需要重新准备 DSH、独立的 `DSH_HOME`/profile、`stateRoot`、Python/R 环境、Docker daemon 和镜像。`locks/science-osx-arm64*` 是旧 Mac 的环境记录，不是 Linux 安装锁。Docker 的旧 image ID、daemon ID 和绝对挂载路径也不能原样当成服务器身份。

本次首先迁移开发与测试上下文。如果另需搬迁既有科研项目和成果库，应单独盘点并一致性备份 SQLite 数据库、成果 blobs、实际输入文件与必要运行缓存；不要只复制正在写入的数据库主文件。跨机器路径、daemon 或镜像改变后，旧 nf-core 冻结计划不能直接冒充新环境中的有效计划。服务器上的原地精确恢复，应在同一运行包和保留缓存的基础上验证。

## 6. 第一阶段：服务器盘点与离线基线

先从服务器实际环境确认系统/架构、CPU、可用内存、磁盘和 inode、用户权限、Docker 可用性、出网/代理/证书、已有 DSH 与 Node/Python/R。不要要求用户重复填写工具可直接探测的内容。仓库私有，使用用户已有 GitHub 认证；缺认证时由用户完成登录，不收集或输出密钥。

新目录克隆方式：

```sh
git clone https://github.com/randomnamec/ds-science.git
cd ds-science
git status --short
git rev-parse HEAD
git merge-base --is-ancestor 3b0d36306a56a1340c25f9cc98985d08a90e57a2 HEAD
```

如果目录已经存在，先检查其分支和未提交修改，再决定如何更新；不要用强制重置覆盖工作。后续服务器适配在独立开发分支进行，并记录起始 commit。

在 Node.js ≥24、Python 3.9+ 可用后，下面的基线检查不需要 DSH 宿主、真实 DeepSeek、科学软件全集或 Docker daemon：

```sh
python3 - <<'PY'
from pathlib import Path
import hashlib
p = Path('dist/dsh-science-workbench-0.9.4.tgz')
actual = hashlib.sha256(p.read_bytes()).hexdigest()
assert actual == 'e03ee20ed76e010486f8b745b01f724ffd4e7e376252cd4d3c7b9f0c5ffb5120', actual
print('PASS release SHA-256:', actual)
PY
npm run test:workbench
node packages/dsh-science-workbench/bin/science.mjs skills verify
python3 tests/workbench/nfcore_test.py
python3 tests/workbench/nfcore_docker_test.py
```

当前预期基线分别是 30 项 JavaScript 检查、技能资源完整性检查、17 项 nf-core helper 合同检查、9 项 Docker 适配器合同检查。后两项使用模拟程序/适配器，不代表真实 Nextflow/Docker 运行。服务器执行结果应另行记录，不能直接抄旧 `PASS`。

随后运行只读环境探测，并逐项检查输出；不要只看进程退出码：

```sh
node packages/dsh-science-workbench/bin/science.mjs doctor
node packages/dsh-science-workbench/bin/science.mjs nfcore docker doctor
```

`doctor` 可能输出 `UNAVAILABLE` 或 `NOT_PROBED`，这应保留为真实状态。Python/R 科学依赖按首个用例准备，R 基础通信需 `jsonlite`。不要一次性安装 162 项技能涉及的所有依赖或下载模型权重。

## 7. 第二阶段：先修复宿主测试的可迁移性

这是服务器接手最容易卡住的地方：`scripts/workbench/native_host.py` 在导入时就读取未入库的 `.phase4/layout.json`，临时目录硬编码在 `/Volumes/d`，并引用旧宿主、Node、Python/R、pnpm 路径和旧离线缓存。直接运行会失败。不要通过伪造旧 Mac 布局来宣称迁移完成。

应把宿主启动/安装脚本改为接受显式的服务器路径和配置，检查其存在性，创建隔离测试 profile；网络依赖准备与离线运行分开。优先按锁定的 DSH 版本建立基线，并核对实际版本和 peer 依赖。如果使用其他 DSH 版本，应记录差异并另做兼容回归，不通过关闭版本检查来掩盖不匹配。

原 DSH 是固定上游源码构建，不是已验证的通用 npm 一键安装方案。参考 `docs/UPSTREAM_LOCK.json` 的来源、锁和构建方式，在目标系统重新构建或验证同版正式产物；不要复制 macOS 宿主二进制、原生依赖或科学环境到 Linux。

另外三个依赖也需要处理：

1. `tests/workbench/*.mjs` 的宿主测试依赖 `.science-workbench-test.json`，其值必须由服务器真实配置生成。
2. `nfcore-native.mjs` 依赖未入库的 `audit/nfcore/rnaseq-inspection/`；Docker 宿主测试还读取未入库的 `docker-readiness.json` 和 `image-build-final.json`。服务器应重新从官方固定版本取得元数据，并由真实探测/构建生成记录。
3. 测试当前会写回若干旧 `audit/.../native-host.json`。应先支持新的输出目录，例如 `audit/server/<UTC时间>/`，保留 Mac 证据；不要让重跑覆盖历史结果。

`tests/workbench/driver/` 是测试专用 bundle，其 `/science-test` 接口用于驱动模拟模型与工具。它只能进入隔离测试 profile，宿主绑定 loopback；正常科研使用的 profile 不安装该 driver，不能将此测试接口开放给其他用户。远程浏览器访问可使用用户认可的 SSH 转发。

在真实隔离 DSH 中验证：插件从 tgz 安装、195 项技能发现、全部 K-Dense 正文加载、MCP stdio 往返、Python/R 输出、成果绑定、范围授权、取消、重启后状态、复跑和浏览器页面。原 `native.mjs` 31 项与 `kdense-native.mjs` 17 项可作为起点，但必须在服务器实跑。模拟 Reviewer 通过仍是协议验证。

**阶段完成标准：** 服务器能够安装固定包、启动隔离宿主、执行上述基线并留下可定位证据；没有付费模型调用，缺项明确标记。

## 8. 第三阶段：真实 Docker 与一条 nf-core 流程

目标机器确定后，在其本机 Docker daemon 上构建运行镜像。控制容器与流程任务容器使用同一 daemon，项目目录在容器内外使用相同绝对路径。若用户选择在服务器执行，就在服务器项目目录运行 helper；不要给远端 daemon 传仅存在于 Mac 的路径。

以下命令是后续执行入口，不表示本文已经运行了构建或批准了无限下载/计算；先确定项目目录、可用资源及当前任务允许的执行范围：

```sh
node packages/dsh-science-workbench/bin/science.mjs nfcore docker build --execute
mkdir -p "$PWD/server-nfcore-smoke"
node packages/dsh-science-workbench/bin/science.mjs nfcore docker smoke --project "$PWD/server-nfcore-smoke" --execute
```

小任务需检查真实容器输出和缓存命中。控制镜像和流程步骤镜像是两类不同镜像，前者能启动不代表所有分析工具可运行。原开发机使用 ARM64；目标服务器可能是 AMD64，必须按实际架构验证并保存最终镜像 ID/digest。

已知历史问题：一次 `nf-core/rnaseq` 启动遇到 `nf-schema` 下载的 `SSLHandshakeException`。应核对证书、代理和真实插件下载，不通过禁用 TLS 校验处理。另一个已修复的陷阱是 nf-core/tools 4.1.0 某些参数错误仍返回退出码 0；helper 已加入独立 JSON Schema 校验，不要移除该检查。

本轮按用户后续指示选择 Media 盘中的本地真实测序数据，共 6 个供应商样本标签（`0-1`、`0-2`、`0-3`、`60-1`、`60-2`、`60-3`）、12 个 paired-end FASTQ，并按 bulk RNA-seq 处理。SKOV3、0/60 分组及每组三个生物学重复来自文件名和历史下游材料的候选解释，未被原始实验设计表确认；只能称为每个候选标签集 3 个重复样标签，生物学独立性未知。完整流程固定在 rnaseq commit `a1fcdddd3b826fe46eb46f0479f2ff8a7815af05`，215 个任务中 77 个缓存恢复、138 个新完成、0 个失败，退出码 0。原结果判定因只查找顶层 MultiQC 报告而假阴性；原失败保留，0.9.3 已修复为接受 `multiqc/**/multiqc_report.html`。0.9.3 历史验证 JSON 不覆盖，当前元数据证据等级见 `audit/workbench-history/0.9.3/metadata-evidence-addendum-v2-20261004.json`。

下游 tximport/DESeq2、留一法、探索性 GO、输入哈希、谱系扫描和干净复跑均已完成，但其分组依赖未确认的文件名前缀。当前只能处置为“技术与条件性计算基准通过，确认性生物学阻断”。追加修正包在全新目录重建 5/5 派生产物，23/23 来源和 15/15 核心输出核对通过；两轮被替代尝试及复审失败均保留。当前入口为 `/home/crafy/media/sdb/dsh/runtime/local-czc-20260930T061138Z/scientific-validation/20261001T234120+0800/metadata-correction/20261004T213639+0800/`。2026-10-05 的 AI 复核另核对 215 项任务、差异表和 GO 计数及多组清单，批准上述冻结处置；精确化合物身份、对照载体、处理时长、批次、重复独立性和独立人类领域专家签字仍缺失。

执行保持现有顺序：`inspect → 样本/参数检查 → prepare → 固定计划哈希 → launch --execute → status → 必要时精确 resume`。记录输入校验和、参考资源、流程 commit、配置、镜像、日志、trace/report/timeline、结果清单及实际资源消耗。恢复要求明确的前一次运行身份和保留的 `.nextflow/cache` 与 `work`；失联、取消请求发出和所有任务实际停止是不同状态。

**阶段完成标准：** 一条选定 nf-core 流程使用有效数据完成，预期结果和日志齐全，错误/取消/恢复行为有证据。之后的差异分析与研究结论另行检查，不能只凭 Nextflow 退出码判断科学正确性。

## 9. 第四阶段：真实 DeepSeek 与科研结果验收

0.9.4 尚无真实 DeepSeek 完整科研流程通过记录，Reviewer 默认关闭。先使用普通科研 profile 和用户已有原生 provider 配置；启用 Reviewer 时明确 provider/model，分别记录作者和 Reviewer 的调用与费用。凭证仅在服务器本地安全配置，不写入文档、仓库、终端输出或对话。

2026-10-04 已在独立 loopback profile 中通过固定 DSH 主机的 `deepseek-official/deepseek-v4-pro` 路由完成一次本地 mock 闭环：作者请求带 47 个工具，独立复核请求不带工具，成果和复核状态写入 SQLite，两个本地服务随后停止。该验证外部请求、真实模型 token 和费用均为 0，只证明官方适配器路由、作者/复核隔离及成果持久化，不能算真实 DeepSeek 或科学结果验收。完整证据为 `/home/crafy/media/sdb/dsh/runtime/deepseek-loopback-20261004/evidence/loopback-integration.json`。

同轮发现严格安装校验器把 profile 中合法的 pnpm 包入口链接与 `.pnpm` 真实路径直接比较，因而误报两个自有 shim。新增真实布局回归测试后，校验器改为先解析包根；15/15 fail-closed 测试及两套正式安装的 1,962 文件复验均通过，旧失败报告未覆盖。勘误见 `audit/workbench-history/0.9.3/install-verifier-addendum-20261004.json`。复制后重定位的 loopback 目录不作为新安装验收对象。

旧 `dsh-lab-science` Phase3B 曾发生真实模型工作流失败；`.16` 是本地工程修复候选，未完成官方复测。旧预算、冻结样例和授权属于旧任务，不能自动挪作 0.9.4 服务器验收。也不要重跑旧 `launch_live.py` 来测试新工作台。

数据集和本地计算流程已经明确并完成。用户在 2026-10-04 确认 DeepSeek 尚未上线，因此真实模型流程保持 `NOT_RUN_MODEL_NOT_ONLINE`，外部 DeepSeek 调用、数据外发和费用均为 0；不要在上线、provider/model、预算和外发范围明确前发起调用。用户随后授权高级模型协助科研复核；当前工具没有用户所称的 `gpt-6.1-sol`，实际由独立上下文的 `gpt-6-astra`、`ultra` 推理强度完成证据复核，判定为 `APPROVE_CONDITIONAL_COMPUTATIONAL_BENCHMARK`，三档发现均为 0。该判定完成了委托的 AI 证据复核，但不是独立人类领域验证，也不能补写确认性生物学通过。费用估算使用届时的官方模型/价格，旧估价不当作当前费率；Codex 平台使用费用未在项目内计量。

选定一个小而完整的真实任务，验证模型能够实际选用技能和工具，读取输入，执行分析，保存图表/代码/方法，提交证据复核，按发现修订，并生成可追溯的中文报告。失败原样保留，不由测试脚本补答案后算模型完成。

科学验收另用已知结果或人工参考分析核对关键数值、统计设计和结论；记录差异与容差。2026-10-05 的 AI Reviewer 采用独立上下文，只读核对材料、哈希和表格计数，没有重跑分析或把未知设计补成事实；其 PASS 只能认证证据分级和冻结处置，不能作为实验事实认证。后续仍需独立科研人员试用，观察安装、输入准备、结果理解与复跑能否独立完成。

## 10. 产品边界与暂后事项

- 单个成果上限 32 MiB，原始 FASTQ/BAM 等应作为受管理的外部文件，登记路径、大小、校验和与必要摘要；不能直接把整批原始数据塞入成果 blob 或模型上下文。
- 输入依赖目前是显式声明，环境快照不等于完整依赖锁；字节复跑一致也不等于科学有效。
- Python/R 内存和进程不会随 Git 迁移；R 暂无保留变量的软中断。
- 远端任务账本不代替 Slurm/SSH/Modal 调度器，不保证自动重连和自动回收。
- Docker socket 提供宿主 daemon 控制能力；当前方式适用于自有测试环境中的受信任流程，不是多租户不可信代码隔离方案。
- 大规模部署还需安装体验、运行环境锁定、长任务资源限制、备份恢复、升级回退、持续集成及必要的用户隔离。优先证明一条研究路线可用，再扩大范围。

## 11. 必要时向用户补齐的最少信息

1. DeepSeek 上线后使用的 provider/model、本轮模型与计算费用/资源上限，以及允许外发的数据、摘要或结果范围；当前已确认模型尚未上线。
2. 首批 3–5 位非开发者试用者、试用范围和发布范围；委托的 AI 科学证据复核已经完成，但不能替代独立用户试用或人类领域专家签字。
3. 若未来能从其他一手来源取得：精确化合物英文名/货号、对照载体、处理时长、实验批次和重复独立性。用户已确认不存在主实验设计表，因此当前结果维持条件性基准，不继续猜测补全。

这些待定项不应阻止仓库阅读、只读盘点、无需外部模型的本地检查和迁移问题分析；有依赖的付费调用或实际研究数据处理等待相应信息。

## 12. 每轮收尾与跨对话续接格式

新的服务器证据放在独立时间戳目录，保存命令、退出码、必要日志、版本、输入/输出哈希、检查结果、模型调用/费用及仍运行的任务身份。`.gitignore` 默认排除未列入白名单的 `audit/` 内容；同步时只添加审核后的非秘密汇总和必要源码，不放开整个目录。

若修改发布文件，递增插件版本并创建新 tgz，不覆盖已有 0.9.2、0.9.3 或 0.9.4 的不可变发布包。仅改测试/交接文档无需再次递增产品版本。服务器适配和修复完成后，提交修改、核对远端，保留失败记录；不强制推送覆盖其他机器的修改。

接手助手在每轮结束留下以下简短记录，以便下一轮继续：

```text
代码：分支、commit、插件版本、包 SHA-256
环境：服务器 OS/架构、DSH、Node、Python/R、Docker 镜像
已完成：检查名称、实际状态、证据路径
未完成：具体缺项；区分缺实现、缺配置、执行失败、尚未运行
运行中：任务/容器/进程身份、日志、下一次如何查询与停止
模型与费用：使用的 provider/model、调用次数、已用/剩余额度或 UNKNOWN
下一步：一个明确动作、前置条件、通过标准
需要用户：仅列尚未获得且确实阻塞的最少信息
```

状态分别使用 `PASS`、`PARTIAL`、`BLOCKED`、`MOCK_PASS`、`LIVE_PASS`、`NOT_RUN`、`UNVERIFIED`、`UNKNOWN`，并写清适用范围。先把新服务器上的真实证据补齐，再升级项目的可用性结论。

## 13. 2026-10-05 DSH 0.2.0-rc.2 兼容性修复轮次

- 代码：`main` 从 `7e2f1a9205da027a565c411ae11721b90b068c79` 继续；0.9.4 兼容性发布提交为 `1f7f8e8d1fba242bc377285457924b9c0df342ef`。安装包 SHA-256 为 `e03ee20ed76e010486f8b745b01f724ffd4e7e376252cd4d3c7b9f0c5ffb5120`；0.9.3 包仍为 `bf65385d54bb4c2c5a78e48a85686b04a8a486971767650889f16c57602a24bc`，字节未改。
- 环境：Linux `6.8.0-138-generic` x86_64；官方 DSH `0.2.0-rc.2` npm 产物及 tag commit `639ed015397290b3745d163aafe02ffee4aa3f84`；Node 24.13.0、pnpm 11.7.0、Python 3.12.10、R 4.5.1、Docker 25.0.3。
- 根因：DSH 0.2 会把插件所有 `@deepseek-ai/dsh-*` peer 与宿主版本比较；0.9.3 精确声明 0.1.7，因此原拒绝是安全预检，不应豁免。官方 0.1.7→0.2.0 中 Workbench 相关的四个运行时入口源码字节一致，故发布独立的 0.9.4 精确兼容版。
- 已完成：正式包无豁免安装；1,962 个文件一致；Node 30/30、Python/迁移/安装 107/107、原生核心 31/31、技能 17/17；确定性重打包哈希一致；GitHub `main` 的 `119c7eeabde0f799ec8b5a11568d039309741112` 已在新 DSH 0.2 profile 远端安装并组合配置。证据入口为 [兼容性记录](../audit/workbench-history/0.9.4/dsh-0.2-compatibility-20261005.json)。
- 历史失败：保留最初不兼容拒绝、TDD RED 0/2、打包前因 0.9.4 tgz 尚不存在而出现的 106/107，以及私有 GitHub 安装因隔离 HOME 无凭证/SSH key 的三次失败；前述检查均已转绿，远端安装使用服务器现有 Git 凭证环境成功，没有复制或记录凭证，也没有覆盖 0.9.3 验收。
- 未完成：0.9.4 未重新执行真实 Docker/nf-core 大流程；真实 DeepSeek 仍未上线；独立非开发者试用仍未完成。科研结论继续引用 0.9.3 的限定证据，不由兼容性回归升级。
- 运行中：无；隔离宿主 PID `3551351` 已停止，状态 `NOT_RUNNING`。隔离目录保留在 `/home/crafy/media/sdb/dsh/runtime/workbench-dsh-0.2.0-rc.2` 供复查。
- 模型与费用：外部模型 `NOT_RUN_MODEL_NOT_ONLINE`，调用 0，数据外发 0，费用 0。
- 下一步：提交并推送 `main`，核对本地与 GitHub 远端哈希一致；用户在 DSH 0.2.0-rc.2 profile 安装 0.9.4，不使用兼容性豁免。
