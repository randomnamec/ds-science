Use case: infographic-diagram
Asset type: one polished architecture overview image for a Chinese research software project.
Primary request: Make the WHOLE architecture of “DeepSeek 科研工作台” immediately understandable to a researcher. This is the architecture of Science Workbench v0.8.0, an independently implemented plugin for DeepSeek Harness. The reader should understand the main flow in 5 seconds and the component relationships in 30 seconds.

Canvas and style:
High-resolution wide landscape 16:9, ideally 3840 × 2160. White/off-white background. Professional editorial information design, crisp vector-like flat shapes, elegant restrained icons, thin clean connectors, generous whitespace. Deep navy typography, blue for orchestration, violet for knowledge/capabilities, teal for computation, amber accents for artifacts and review. Large, beautifully legible Simplified Chinese sans-serif text. Use only the exact short labels specified below, no paragraphs, invented English filler, code, logos, decorative DNA, realistic people, faux UI screenshots, or gratuitous 3D. Prioritize hierarchy and legibility over ornament.

Main composition:
Four unequal columns form a strong left-to-right reading flow. Rough widths: 12% researcher/input, 21% orchestration, 37% evidence & execution, 26% artifacts, leaving space for gutters. Align the main column headings on one horizontal line. The third column is wide enough for a clear miniature Docker architecture. The artifact column is visually prominent with warm color and a bold title. Title area on top, shared infrastructure strip along bottom. All content stays within comfortable margins.

Title, large:
“DeepSeek 科研工作台”
Subtitle, smaller:
“从研究问题到可追溯成果”

Four stage headings, clear and large:
“01 提出问题”
“02 组织研究”
“03 获取证据与计算”
“04 形成成果”

Column 1:
A simple researcher icon and a spacious input card titled “科研人员”.
Three short items with small simple icons:
“研究问题”
“文献 / 数据”
“已有成果”
A clear arrow leads into the orchestration card.

Column 2:
A blue central orchestration card, main title “DeepSeek Harness”, secondary title “Science Agent”.
Inside, two clear route rows:
“简单任务 → 直接完成”
“复杂任务 → 计划与检查”
Below these, two distinct modules inside this orchestration area:
1. “33 项 Skills”
   “检索 · 分析 · 作图 · nf-core”
2. “按需专家”
   “证据检索 · 数据分析 · 方法审查”
Skills guide the agent and experts are optional configurations, not a mandatory three-agent chain. Use subtle branching/choice graphics; don't imply every question must execute code or every expert must run.

Column 3:
The agent can select parallel capabilities, NOT a serial mandatory chain. Show a tidy vertical group of three solid capability cards and one dashed optional card, with a shared input branch from the agent at left and a shared output collector toward artifacts at right.

Top solid card in violet:
“MCP / 数据连接器”
“24 类公开数据源”
“PubMed · UniProt · PDB · ChEMBL”
Small search/database icon. This is a path for evidence retrieval.

Second solid card in teal:
“Python / R 持久内核”
“会话内保留变量”
“可检查 · 可接管”
Small terminal/variable icon. This is the interactive computation path, not the host orchestrator. Do not imply in-memory variables survive process restart.

Third solid card, taller and slightly emphasized in teal/blue:
“nf-core + Docker”
Clearly draw TWO different container stages with an intermediary host Docker node:
Left inner box: title “控制容器”, content “Java · Nextflow · nf-core/tools”.
An arrow from the control box to a small node labeled “宿主 Docker”, then an arrow to the right inner box titled “流程任务容器”.
The right inner box has 3 small sibling container icons, indicating multiple task-specific images; label below icons “各步骤独立镜像”.
Keep these arrows unambiguous: Nextflow in the control container asks the HOST Docker engine to launch separate sibling process containers. Do not draw containers nested inside the control container and do not suggest Docker-in-Docker.
A disk strip below both stages: “项目数据 · 缓存 · 结果”, connected to both.
Small concise process footer inside this card:
“选流程 → 校验与冻结 → 运行 / 恢复 → 解释结果”
Do not place a shield or call Docker a security sandbox.

Bottom dashed card:
“远程计算 / 模型端点”
“SSH · Slurm · GPU”
Small badge “按需配置”
It is an optional extension, not a fully deployed service.

Column 4:
Large warm-tinted main card titled “成果中心”.
Three attractive simple artifact icons with labels “图表”, “报告”, “数据与代码”.
A visible version sequence: “v1 → v2 → v3”.
Below, a small provenance block titled “每份成果关联证据”, with five short connected labels, split over two rows if needed for large type:
“输入”, “代码”, “环境”, “运行”, “审查”.
All evidence retrieval and computation paths can feed this artifact card.

Inside or directly beneath the artifact card, a distinct review block:
“独立复核”
Small badge “按需开启”
A clear three-step lifecycle:
“发现问题 → 待复核 → 确认解决”
Small supporting label:
“作者修复后，仍需复核确认”
This is review of an artifact version, not a code execution agent. Use a short loop from review back to a new artifact version for corrections; don't imply that an author can resolve findings without re-check.

One elegant, clearly directional return arrow runs from the artifact center back to the user's input area in a separate uncluttered lane ABOVE the column cards, BELOW the title, labeled:
“从成果继续研究”
It visually closes the research loop, with the arrowhead at the input side.

Bottom full-width shared foundation strip, calmer than the main flow:
First line title “共享底座”, followed by grouped concise labels:
“DSH 会话与权限”
“项目文件与版本库”
“任务账本与恢复”
Second line title “用户控制”, followed by five small icon-label pairs:
“内容批注”
“范围授权”
“中断计算”
“接管内核”
“分支研究”
This strip spans all four columns and shows cross-cutting capabilities, not another mandatory stage.

Very small but readable footer:
“架构示意 v0.8.0 · 完整生信流程需单独验收”

Semantic accuracy:
The six design principles must be apparent through the diagram itself: artifact-centered research; persistent interactive computation within a session; workflow expansion with complexity; on-demand skills and expert configurations; explicit review lifecycle; user controls attached to concrete objects.
Model calls, native sessions, permissions and job scheduling belong to DeepSeek Harness, not to a second proprietary gateway. No Claude branding. The image is architecture, not a claim that all scientific pipelines or remote providers have passed validation.
Keep all arrows outside text. No crisscrossing or ambiguous decorative arrows. Exact, correctly formed Chinese characters. This must feel like a carefully designed product architecture poster, not a dense specification sheet.

