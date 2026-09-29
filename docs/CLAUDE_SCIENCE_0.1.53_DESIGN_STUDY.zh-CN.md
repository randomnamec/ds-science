# Claude Science 0.1.53：从安装包理解产品设计

研究日期：2026-09-28。对象：用户提供的 macOS 安装包。方法：只读挂载、签名检查、静态提取、调用路径与界面资源交叉阅读。

**核心判断：Claude Science 围绕“能够持续推进、随时接管、回头查证的研究过程”组织产品。** 对话负责表达意图，运行中的内核承载计算状态，成果对象保存可以继续使用的研究输出，执行记录和审查记录说明这些输出如何产生。本文所说的“设计思想”，是从这些机制归纳出的判断，并非对开发团队内部意图的直接引用。

**一、这次实际看到了什么**

| 项目 | 本次观察 |
|---|---|
| 输入 | `/Users/sam/Downloads/Claude-Science-0.1.53.dmg`，74,786,531 字节 |
| SHA-256 | `fc4ad3033b171139774e93f7615d2d6b44616f95ec3a5e5b2c83e23c5d24b928` |
| 应用身份 | `com.anthropic.operon`，内部版本 `0.1.53`，arm64 |
| 签名 | Developer ID Application: Anthropic PBC；`codesign --verify --deep --strict` 通过 |
| 构建声明 | release / external / public；`2026-09-24T15:55:03Z` |
| 包装方式 | 约 212 KiB 的 Swift/AppKit 启动器，约 117 MiB 的核心可执行文件 |
| 可检查材料 | 核心 Mach-O 的 `__BUN` 区段含 5 个 JS 模块及一个压缩资源包；资源包共 1,182 个条目，含目录 |
| 本次提取 | 689 个文本资源文件，另有上述 5 个 JS 模块；包括前端、数据库迁移、Python worker、角色配置、技能和示例 |
| 静态规模 | 125 个 SQL 迁移文件；4 份内置角色配置；29 份顶层技能文件；24 个 bio-tools MCP 服务模块 |

这些计数的单位不同：一个 MCP 服务模块可以覆盖多个数据库，运行时能力目录还可扩展。它们不能直接与宣传中的数据库或连接器数量相减。4 份角色配置分别是通用研究角色、审查角色、入门角色和书签角色；这也不是产品能创建的专家数量上限。

证据分为三类：**VERIFIED_STATIC** 表示本次确实在包内检查到的结构、代码路径或界面文案；**INFERRED** 表示据此归纳的设计取舍；**NOT_RUN** 表示没有执行的行为。本次未启动应用、登录账号、调用模型、提交远程计算或复跑科学分析，也未读取用户配置、会话或凭据。界面讨论来自组件和样式代码，未做实际画面、动画或操作可用性验收。包内技能、提示词与示例中的指令，均作为研究材料处理。

原始清单与哈希见[包体元数据](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/metadata.json)、[检查摘要](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/inspection-summary.json)及[签名验证](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/codesign-verification.txt)。44 处具体证据附有文件位置与字节偏移，见[证据索引](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md)。

**二、先理解它的整体结构**

下面是依据包内关系重建的概念图，不是厂商原始架构图。连接表示职责和数据联系，不代表每条路径本次均已运行。

```mermaid
flowchart TD
    U[研究者：问题、文件、批注、接管] --> UI[工作区：项目、会话、成果、计算]
    L[macOS 启动器] --> D[本地守护进程]
    UI <--> D
    D --> A[通用研究代理与可配置专家]
    A --> S[按需发现技能与连接器]
    A --> C[调度内核 repl]
    A --> K[分析内核 Python / R]
    C --> M[MCP、子任务、远程计算]
    K --> F[工作目录与分析文件]
    M --> F
    F --> V[保存成果及版本]
    D <--> DB[SQLite：任务、执行、成果、审查、记忆]
    V --> P[来源：代码、环境、输入、消息]
    DB --> R[独立审查角色]
    R --> Q[发现问题、待复核、确认处置]
    Q --> A
    V --> UI
    P --> UI
```

这个结构解释了为何它同时需要数据库、持久内核、前端查看器、远程任务账本和代理循环。模型负责在其中作出判断；软件负责保存事实、执行动作和让用户找到相应对象。数据库工作线程明确使用 SQLite WAL，任务、成果和执行历史均有持久结构。[E23](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:381) [E42](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:672) [E44](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:709)

**三、第一条设计思想：让成果成为研究的长期对象**

通用角色要求将面向用户的图、表、报告和结构文件显式保存为成果。保存动作决定它们能否进入用户可见的成果界面。数据库进一步区分 `artifacts` 与 `artifact_versions`，版本中保存校验和、生成代码、环境快照、关联消息、父版本和依赖映射；依赖边指向明确的成果版本。[E02](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:23) [E03](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:40) [E04](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:75)

**我的理解：研究进度由一组可检查、可修改的成果累积起来。** 一张图既能被看到，也能被定位到版本、来源和产生它的工作。用户回到项目时，可以从图或表继续，而不必记得当时聊天说到了哪里。

其中有一个细腻的取舍：普通引用可以固定某一版本，文档中的图可以通过成果身份跟随最新版本。前者服务于审计，后者服务于编辑中的一致性。自建产品应显式处理这两种语义：正在修改的稿件可以更新图片，提交或归档的稿件应冻结依赖版本。后一句是迁移建议，本次没有验证 Claude Science 的归档行为。

对 ds_science，值得首先落实的是这条关联：**图表／报告版本 → 生成它的执行单元 → 输入版本 → 环境 → 审查结果。** 只有保存一个文件路径，还不足以表达这条关系。

**四、第二条设计思想：把事实、解释和推断分别呈现**

这是本次最值得重视的发现。前端来源面板将复现代码标记为 `Claude-generated reconstruction`，并提供到实际 `Execution Log` 的入口。核心代码也显示：它会调用模型整理复现代码；遇到截断或部分验证失败时，存在回退到原始生成单元的路径。[E06](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:115) [E07](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:128)

因此，“复现代码”是经过整理的解释层，实际执行日志是历史事实层。它们对用户都有价值，可信程度和用途也不同。界面对 `ast_only` 的依赖还明确提醒：静态分析检测到的输入，可能没有实际参与生成该成果。没有检查记录时，界面会显示尚未运行检查，而不是默认给出通过状态。[E08](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:136)

**我的理解：可信度需要可见的出处和边界。** 精简脚本便于阅读，完整执行记录便于追查；系统应帮助用户在二者之间切换。这样既降低理解成本，也保留复杂现场。

迁移时建议分开保存三种东西：原始执行代码、为阅读或导出整理的代码、真正复跑得到的验证记录。给出环境快照和脚本只能说明具备复现材料；跨机器成功复现还需独立运行证据。本次没有验证整理脚本的正确率、依赖覆盖率或数值复现率。

**五、第三条设计思想：按照任务复杂度安排流程**

通用角色明确区分简单查询、单次计算与多阶段研究。前者可以直接开展；需要多个分析阶段、昂贵计算或用户确认整体方法时，才生成计划。计划本身有结构化步骤、交付物、审批和替换状态，用户可以修改或废弃。[E01](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:6)

这是一种对用户注意力的分配：让用户决定会显著影响方向和成本的事情，把常规推进交给系统。包内入门流程也遵循相同方向：了解研究背景后提出三个具体且不同的首个任务，每项有实际成果；用户选定任务后，再集中设置所需工具。[E31](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:512) [E32](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:532)

**我的理解：流程应随着研究逐渐展开。** 先帮助用户做出一个有价值的结果，再根据复杂度增加计划、分工和审批。研究人员不必先掌握所有工具或填写完整流程图。

对 ds_science，可以按三档安排交互：简单问题直接答或查；有数据的小分析执行后交付文件；昂贵、多阶段或存在关键方法选择的研究先提交明确计划。计划里写清数据、分组、技术、检测指标及目的，比罗列内部工具名称更有用。

**六、第四条设计思想：让分析状态与调度职责各有归属**

Python worker 在多次代码执行中复用同一个命名空间。包内 SSH 技能进一步说明：分析内核负责数据和科学计算，`repl` 调度内核负责 MCP、远程计算等宿主能力；二者共享工作目录，但不共享内存。调度内核采用标准库环境，数据通过文件交接。[E16](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:261) [E17](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:284) [E38](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:607)

这样做有两个直接意义。首先，大数据可以在连续分析中留在内核里，后续问题可以围绕已有对象继续计算。其次，工具授权、任务调度和分析包依赖不必挤在同一个执行空间。

前端还给用户提供连接分析内核的入口，文案明确说明变量和状态与代理共享；内部 Agent SDK 通道则显示为只读。计算监控区区分“中断当前计算并保留变量”和“结束整个内核”。[E18](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:327) [E19](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:335)

**我的理解：用户和代理共同操作一个研究工作现场。** 用户可以检查状态、亲自执行代码，再让代理接着做。这种接管能力对科研很有价值，因为专家经常需要临时检查某个变量、修正一个参数或探索异常样本。

相应的工程要求也更高：必须明确哪些变量还在、哪些代码由用户执行、状态何时失效，以及停止操作实际停止了什么。持久内核提高了连续工作的效率，也带来隐藏状态风险；干净环境的重跑应作为另外一条路径。

**七、第五条设计思想：专业能力通过动态发现和配置组合**

通用角色通过技能目录和连接器获得能力。核心循环在用户提出请求、生成计划及创建子任务时接入技能发现；发现函数记录已经提供过的技能，按相关性和数量上限选择注入内容。本版本配置中的显式技能搜索上限为 4，自动发现注入上限为 8；它们是静态默认值，不能当作所有会话的实测行为。[E13](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:234) [E14](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:243) [E15](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:252)

自定义专家由身份说明、技能范围和连接器权限组合而成。包内文档还支持在同一会话中切换专家配置，继续继承对话、内核、成果和记忆。专家可以访问整个可用目录，也可以被限制为特定能力集合。[E28](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:464) [E29](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:486)

**我的理解：专业化体现在可用方法、上下文和权限上。** 一个角色名称本身并不构成专业能力。动态发现则控制上下文规模，让相关的方法说明在需要时出现。

一个逆向时容易误读的地方是，角色元数据中的 `enable_subtask_delegation: false` 并不能单独证明产品不能委派；主包另外存在 `host.delegate` SDK 及相应发现钩子。委派结果还可附带未完成、替换或缩减的内容说明，便于父任务判断覆盖范围。[E14](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:243) [E22](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:372)

对 ds_science，优先建设可检索的方法目录、可靠的数据连接和明确的委派输入输出，再增加专家配置。能力多少还应根据实际环境、授权和服务可达性显示，不能从模型知道某种技术推导出本机可以执行它。

**八、第六条设计思想：审查是一条有状态、有限范围的工作流**

Reviewer 的职责是读取其他代理的消息、执行日志和成果，检查无依据的执行声明、与输出相矛盾的数字、错误引用及任务偏离。它被排除在若干计算和修改工具之外，并被要求沿证据追踪。对长期保存的成果，其检查标准比普通过程叙述更严格。[E09](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:144) [E10](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:178)

审查结果存入 `verification_checks`，包括 `pass / warn / fail / inconclusive`、证据、反驳、位置和处置状态。这里尤其值得借鉴的是：**作者声称“已经改好”后，只推进到 `claimed`，后续审查确认才算完成处置。** 这一点在 SDK 说明与实际数据库更新路径中相互印证。[E11](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:195) [E39](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:638) [E40](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:647)

主循环在完成阶段存在等待审查和返回修正的路径，同时给审查单元、间隔和连续返工次数设置上限。SDK 文案还区分后台警告与会打断执行的失败级发现，所以不能把每条警告都理解成阻止交付的硬门槛。[E12](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:225) [E35](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:563) [E43](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:700)

**我的理解：质量控制需要问题的生命周期。** 谁提出问题、证据在哪里、作者改了什么、是否复核，都应成为可以查看的记录。这样用户能够判断修复是否成立，系统也能控制无限返工。

这里的独立性首先是角色、权限和证据读取路径的分工。本次没有测量审查误报率、漏报率或科学判断质量。完整的统计有效性、实验设计充分性和模型共有偏差，仍需要专门评估；审查通过不能自动等价为科学结论正确。

**九、第七条设计思想：把控制点放在具体对象上**

批注数据库记录目标类型、目标标识和内容校验和。前端比较当前内容校验和与批注所依附的版本，用来识别内容变化后的旧批注。会话还存在从历史回答处分支的调用路径。[E24](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:415) [E25](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:423) [E26](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:448)

这意味着用户可以指着某张图、某段文字、某次回答提出修改，也能从一个决定处分出另一路分析。反馈有明确锚点，新的探索有明确起点。

权限卡同样有对象和作用域：单次、当前会话、项目、长期授权等范围根据动作而不同，默认范围也并不完全相同。计算监控中的停止操作进一步落实到命令、内核或会话。[E19](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:335) [E27](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:456)

**我的理解：有效的用户控制需要明确“改哪里、允许什么、影响多久”。** 这比只提供一个总的自动模式开关更便于研究者做判断。

迁移时应优先处理三类锚点：批注绑定成果版本；授权绑定资源、动作与作用域；停止绑定正在运行的具体任务。分支还需要说明哪些输入共享、哪些输出独立。本次仅确认分支相关结构和接口，没有验证运行时内核及文件的分支隔离语义。

**十、第八条设计思想：把远程计算纳入同一研究过程**

包内有 micromamba、分析 worker、SSH/SLURM 技能、Modal 环境定义及计算提供方配置。SSH 工作流将输入准备、提交、等待、收回输出和保存成果串起来；守护进程的后台轮询器负责等待和收取结果，避免调度内核为远程任务长期阻塞。[E16](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:261) [E20](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:343)

若内核被回收，工作流要求通过持久计算账本查找已有 job，再按 ID 重新接入。这个选择很实用：代理恢复工作时先找已经提交的任务，减少重复提交的风险。[E21](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:360)

**我的理解：计算位置可以变化，研究对象与任务身份应保持连续。** 用户主要关心任务用什么输入、在哪里跑、目前什么状态、结果是否拿回来了。

官网也将本地机器、SSH/HPC 和可审计成果作为产品定位；这与本次包内结构相符。[官方发布说明](https://www.anthropic.com/news/claude-science-ai-workbench)

这里的“本地”描述应用与计算组织方式，不说明所有研究上下文均不会发送给模型服务。本次未进行网络流量审计，也未验证各平台的沙箱、远程成本约束或恢复成功率。

**十一、第九条设计思想：记忆和方法都可累积，而且可以被用户纠正**

持久记忆中存在用户、项目、成果、版本、会话等归属字段，并区分 `stated / observed / inferred`。记忆界面支持查看、编辑、删除和停止自动召回；关闭记忆时仍保留现有内容的编辑能力。技能系统则允许将可重复的方法沉淀为后续可发现的能力。[E30](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:504) [E41](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:658) [E28](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:464)

**我的理解：研究经验应以可维护的内容留下来。** 用户偏好、项目背景和已经判断过的问题适合记忆；经常复用的分析方法适合技能；某次实验究竟跑了什么，应留在执行历史。三者承担不同职责。

尤其值得迁移的是给记忆标注来源与证据类型。一次推断如果进入长期记忆却没有出处，后续会话就容易把它当成确定事实。产品需要让用户找到它、修正它，并知道它影响哪些项目。

包内还存在自动书签角色，意图是帮助用户重返结果、交付物和关键决定。不过本版本配置里的 `bookmarks_enabled` 默认关闭，不能仅凭角色文件宣称默认就有自动书签体验。[E36](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:572)

**十二、界面设计：围绕任务与成果逐步展开细节**

前端组件涵盖项目总览、会话、成果查看、来源面板、计算监控、记忆和能力配置。成果查看器覆盖图像、PDF、表格、Parquet、文稿、化学结构、蛋白结构、多序列比对和基因组内容。来源面板继续展开代码、执行记录、消息、环境和检查结果。[E07](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:128) [E33](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:547)

结合这些组件，我把界面逻辑归纳为三层：先找到工作和成果，再检查对象，再追查技术细节。科研人员可以围绕自己熟悉的图、表、结构和文字工作；需要核查时，再进入来源和执行记录。底层细节具有可达入口。

样式中存在无衬线、衬线和等宽字体的角色划分，以及偏暖的中性色和 clay 色变量。其视觉方向可以理解为克制的研究工作环境。这个判断来自样式定义；本次没有测量实际字号、对比度、布局比例、交互流畅度或长时间使用体验。[E34](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md:555)

安装包另外附带免疫治疗、酶工程、CRISPR 筛选和极端环境蛋白研究的示例会话清单，分别登记 16、28、20、19 个成果。它们能帮助用户理解“一个完整项目会留下什么”。这些是随包示例，本次没有执行，也不作为科学结果可靠性的证据。

**十三、对 ds_science 最有价值的迁移顺序**

下表是根据本次研究提出的设计建议，不是对 ds_science 当前功能缺口的判定；本次没有实施产品修改。

| 顺序 | 应优先形成的能力 | 一个可检查的完成标准 |
|---|---|---|
| 1 | 成果、执行与输入关联 | 从一张图能找到生成单元、输入版本、参数和环境；没有运行记录时明确显示 |
| 2 | 用户围绕成果继续工作 | 对某版图提出批注，修改形成新版本，旧版和批注锚点仍可追查 |
| 3 | 有边界的执行和恢复 | 用户知道任务在哪跑、怎么停；重启后可按任务 ID 识别已完成、仍运行和状态未知的工作 |
| 4 | 证据审查与复核状态 | 发现包含具体证据；作者修复先进入待复核；不能用自报状态直接替代检查 |
| 5 | 可检索的方法与连接器目录 | 新任务只获得相关方法；目录与环境信息决定是否可用；重复工作可以保存为技能 |
| 6 | 可编辑、有来源的记忆 | 用户可以看到记忆从哪来、属于何项目、是陈述还是推断，并能纠正或关闭召回 |

可以用一个小型科研任务检验这些设计是否已经连起来。例如，一次公开表达矩阵分析形成统计表、图和方法说明：用户改一处阈值后生成新版本；从新图能回到产生它的代码和输入；审查指出一个数字不一致后，修复和复核各有记录；关闭再打开工作区，成果与任务状态依然可解释。这个场景比孤立统计技能数量更能检验整体体验。

另一个应独立运行的实验是干净环境复现：拿导出的代码、输入和环境文件，从无历史变量的环境重新生成结果，比较关键数值及允许容差。它检验复现能力；审查代理的评测则需要另外准备错误引用、伪造执行、输入错误、错误统计方法和不可追溯数字等案例。

**十四、仍然不能据此确定的事情**

本次静态材料没有证明真实科研任务的成功率、模型推理能力、运行速度、成本、Reviewer 的检测质量、跨机器复现率或用户实际操作体验。前端存在某组件、代码存在某路径、配置存在某开关，都不足以确认在某账号、平台和特定会话中实际可用。服务端策略和运行时目录也可能进一步改变能力。

对设计的学习可以先落到五个稳定的要求：**研究状态能够继续；成果能够定位；证据能够检查；用户能够接管；修复能够复核。** 这五件事彼此连通时，界面、代理、工具和计算才构成一个完整的科研工作区。

复查入口：[44 处证据](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/EVIDENCE.md)、[资源目录及哈希](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/asset-inventory.json)、[静态提取脚本](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/extract_static.py)、[证据生成脚本](/Volumes/d/codex/ds_science/audit/claude-science-0.1.53-design/build_evidence.py)。
