import { readFileSync,writeFileSync,mkdirSync } from 'node:fs';
import { catalog } from '../../packages/dsh-science-workbench/mcp/catalog.mjs';
import { skillDefinitions } from '../../packages/dsh-science-workbench/src/skills.mjs';
const pkg='packages/dsh-science-workbench';
const evidence=JSON.parse(readFileSync('audit/claude-science-0.1.53-design/evidence.json'));
const skills=JSON.parse(readFileSync(pkg+'/skills/coverage.json'));
const publicTest=JSON.parse(readFileSync('audit/workbench/public-connectors.json'));
const mapping={
 E01:['IMPLEMENTED','science_route + science_plan','简单任务直接执行；复杂任务记录计划，只有明确要求批准时进入批准流程'],
 E02:['IMPLEMENTED','science_artifact / science_run','面向用户的输出文件自动或显式登记'],
 E03:['IMPLEMENTED','store.artifact / run','版本、父版本、代码、环境和来源持久保存'],
 E04:['IMPLEMENTED','artifact.inputs','依赖绑定具体成果 ID；不自动将引用升级到 latest'],
 E05:['IMPLEMENTED','run ledger','精确提交代码、stdout、stderr、错误和终止状态'],
 E06:['ADAPTED','reproduction bundle','直接导出实际单元，不另外生成可能失真的重建代码'],
 E07:['ADAPTED','Science view / replay CLI','实际代码与复跑结果分别呈现；未跑复现始终标记 NOT_RUN'],
 E08:['ADAPTED','dependencyCapture','标记 DECLARED_INPUTS_ONLY；没有把静态推断当作完整依赖'],
 E09:['IMPLEMENTED','reviewer.mjs','独立上下文，无工具；仅指定成果及运行证据'],
 E10:['ADAPTED','review question + evidence','持久成果可单独审查；没有强制每次普通对话都审查'],
 E11:['IMPLEMENTED','review / finding','四类 verdict 与 OPEN / CLAIMED_FIXED / RESOLVED 状态'],
 E12:['PARTIAL','review round limit','每个主成果版本最多两轮；自动作者返工调度未实现'],
 E13:['ADAPTED','native skills + science_discover','按名称/描述/正文关键词排名；主体按需加载。没有复制原嵌入检索器'],
 E14:['PARTIAL','native skill and subagent tools','主会话和原生委派可发现技能；自动子任务钩子未逐项复现'],
 E15:['IMPLEMENTED','science_discover','默认返回 4 项，最大 8 项'],
 E16:['ADAPTED','host control + Python/R workers','宿主工具控制与分析内核分离；通过文件及成果记录交换资料'],
 E17:['IMPLEMENTED','Kernels','每会话 Python 命名空间跨单元保留'],
 E18:['ADAPTED','kernel ownership + Science view','变量快照、用户接管和代码执行面板；沿用 DSH 内核控制，不实现 Jupyter 协议'],
 E19:['PARTIAL','science_kernel_interrupt','Python 软中断保留变量已实测；R 只支持终止重启'],
 E20:['PARTIAL','native jobs / remote ledger','本地后台任务自动回收；远端调度由终端/MCP 与技能指导操作'],
 E21:['ADAPTED','science_recover + durable ledger','持久任务账本提供具体下一步；重启内核为 COLD，远端 ID 保留但不虚构重连'],
 E22:['PARTIAL','native subagent + persona','复用宿主委派能力；未新增覆盖偏差专用报告器'],
 E23:['ADAPTED','native sessions + branch records','父子会话由宿主维护，成果依赖及研究分支由本插件记录'],
 E24:['ADAPTED','science_continue + sessionController.fork','成果卡建立真实会话分支并固定成果起点；历史切点使用宿主已完成回合边界'],
 E25:['IMPLEMENTED','annotations','目标成果 ID、内容 SHA-256 与位置锚点绑定'],
 E26:['IMPLEMENTED','Science view','旧版本批注显示已有更新版本，保留原绑定'],
 E27:['ADAPTED','scoped authorization + native sandbox','授权绑定会话、资源、输入输出、次数、时限、有效期与端点参数哈希；宿主控制系统权限'],
 E28:['ADAPTED','three scoped expert presets','证据检索、数据分析和方法审查共用运行时与按需技能库，限制实际注册的工具'],
 E29:['ADAPTED','global service, session-keyed kernels','内核以会话和语言定位；具体宿主切换专家流程需单独验证'],
 E30:['IMPLEMENTED','memoryEnabled + user view','关闭模型侧记忆使用后，用户仍可编辑与归档已有条目'],
 E31:['IMPLEMENTED','status onboarding + empty view','三个具体科研任务入口'],
 E32:['ADAPTED','skills runtime prerequisites','根据任务发现所需环境，不要求先配置全部模型'],
 E33:['PARTIAL','artifact preview/download','PNG、文本和可编辑源文件可用；分子、显微、单细胞等专用查看器未重做'],
 E34:['ADAPTED','Science view CSS','低饱和绿/米白，内容与元数据分层；并非视觉克隆'],
 E35:['IMPLEMENTED','reviewerEnabled + round limit','按需启用，限定每版本两轮；费用由宿主 provider 正常处理'],
 E36:['NOT_INCLUDED','no background bookmarker','参考功能本就默认关闭；未加入自动后台书签任务'],
 E37:['IMPLEMENTED','SQLite records/events','项目作用域、记录 ID 与事件日志'],
 E38:['IMPLEMENTED','Python namespace / R environment','真实持久命名空间，两种语言均实测'],
 E39:['IMPLEMENTED','claimRepair','作者只能推进到 CLAIMED_FIXED'],
 E40:['IMPLEMENTED','explicit resolvedFindingIds','后续独立复核必须明确确认对应发现才会解决'],
 E41:['IMPLEMENTED','memory.basis','stated / observed / inferred；模型提议需用户确认'],
 E42:['IMPLEMENTED','artifact.runId','成果生成单元和原始运行直接关联'],
 E43:['ADAPTED','explicit review tool','此版采用请求式复核，不复制后台告警中断策略'],
 E44:['ADAPTED','SQLite WAL + owner lock','WAL 持久存储及单宿主写锁；未另起数据库 worker'],
};
const rows=evidence.map(e=>({id:e.id,reference:e.title,...Object.fromEntries(['status','implementation','note'].map((k,i)=>[k,mapping[e.id][i]]))}));
mkdirSync(pkg+'/docs',{recursive:true});writeFileSync(pkg+'/docs/design-coverage.json',JSON.stringify(rows,null,2)+'\n');
let md='# 逐项覆盖矩阵\n\n“对应”表示设计思想或能力类别被纳入，不表示复制原实现或全部工具函数等价。IMPLEMENTED 为已实现；ADAPTED 为使用 DSH 的不同实现；PARTIAL 为明确存在缺项；NOT_INCLUDED 为未纳入。科学正确性不由这张表证明。\n\n## 44 项设计证据\n\n|证据|参考设计|状态|DSH 对应|差异与说明|\n|---|---|---|---|---|\n';
for(const r of rows)md+=`|${r.id}|${r.reference}|${r.status}|${r.implementation}|${r.note}|\n`;
md+='\n## 29 项技能\n\n所有条目都有可加载的 SKILL.md，内容为独立改写的方法与交付约定。模型运行时、GPU、权重和外部账号并未随包安装；这些技能不是 29 个已经部署的推理服务。\n\n|原能力名称|原生技能|运行前提|\n|---|---|---|\n';
for(const s of skills)md+=`|${s.original}|[${s.skill}](../skills/${s.skill}/SKILL.md)|${s.requirements}|\n`;
const added=skillDefinitions().filter(s=>!skills.some(original=>original.skill===s.name));
md+='\n## 新增 nf-core 能力\n\n在上述 29 项参考能力之外，新增 '+added.length+' 个原生 skills，原生方法共 '+skillDefinitions().length+' 个。自 0.9.3 起另接入 162 项 K-Dense 技能，全部可发现技能共 195 个，见 [集成说明](KDENSE.zh-CN.md)。Nextflow、nf-core/tools、Java、执行器和参考数据由运行环境提供。辅助脚本能生成与调用固定版本命令；包内不包含完整生信运行时。\n\n|新增技能|用途|\n|---|---|\n';
for(const s of added)md+=`|[${s.name}](../skills/${s.name}/SKILL.md)|${s.description}|\n`;
md+='\n## 24 类 MCP / 科研数据连接\n\n独立适配公开接口，共 '+catalog().reduce((n,g)=>n+g.operations.length,0)+' 项操作。每类只进行一次代表性只读在线检查；其它操作只做了 URL 构造与合同测试，不宣称所有数据库内容、分页、实体映射都已经验证。\n\n|参考服务类别|本版连接器与操作|代表性在线探测|官方接口|\n|---|---|---|---|\n';
for(const g of catalog()){const live=publicTest.results.find(r=>r.group===g.group);md+=`|mcp_${g.group}|${g.title}：${g.operations.map(o=>'`'+o.name+'`').join('、')}|${live?.status??'NOT_RUN'}|[文档](${g.docs})|\n`;}
md+='\n这些类别的覆盖深度不同：cancer_models 使用 cBioPortal 队列/分子特征，尚未实现原包所有细胞系筛选数据库；cellguide 使用 CELLxGENE 公共集合元数据，未内置 Cell Guide 图形界面；expression、human_genetics 等只包含表内列出的服务。ZINC 代表性请求失败，保留 UNAVAILABLE，不用其他数据库冒名替代。\n\n额外参考项 Ketcher 化学结构编辑器：本版提供 PubChem 化学身份查询及原生 MCP 扩展接口，未内置 Ketcher 前端。因此这是一套可安装、可扩展的科研工作区基础版，并非 Claude Science 全部闭源行为的等价克隆。\n';
writeFileSync(pkg+'/docs/COVERAGE.md',md);
console.log(JSON.stringify({design:rows.length,skills:skillDefinitions().length,referenceSkills:skills.length,addedSkills:added.length,connectorGroups:catalog().length,operations:catalog().reduce((n,g)=>n+g.operations.length,0),statuses:rows.reduce((n,r)=>(n[r.status]=(n[r.status]??0)+1,n),{})}));
