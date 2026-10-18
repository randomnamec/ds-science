import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { catalog } from '../../packages/dsh-science-workbench/mcp/catalog.mjs';
import { skillDefinitions, skillCatalog } from '../../packages/dsh-science-workbench/src/skills.mjs';

const packageRoot = new URL('../../packages/dsh-science-workbench/', import.meta.url);
const read = name => JSON.parse(readFileSync(new URL(name, packageRoot), 'utf8'));
const capabilities = read('docs/capabilities.json');
const requirements = new Map(read('skills/coverage.json').map(skill => [skill.skill, skill.requirements]));
const skills = skillDefinitions();
const total = skillCatalog().length;
const groups = catalog();
const cell = value => String(value).replaceAll('|', '\\|').replaceAll('\n', ' ');
const row = values => '|' + values.map(cell).join('|') + '|\n';

let markdown = '# 功能清单\n\nScience Workbench 的工作区功能、技能入口和公开数据连接器。具体分析依赖、参考数据、模型权重和远程账号按任务准备。\n\n';
markdown += '## 工作区功能\n\n|模块|功能|入口|使用方法|\n|---|---|---|---|\n';
for (const item of capabilities) markdown += row([item.module, item.feature, item.entry, item.usage]);
markdown += `\n## 科研技能\n\n当前可发现 ${total} 项技能：${skills.length} 项工作台方法，以及 ${total - skills.length} 项 K-Dense 技能。使用 \`science-workbench skills search\` 检索，使用 \`skills info\` 查看方法及资源位置。\n\n`;
markdown += '|工作台技能|用途|运行前提|\n|---|---|---|\n';
for (const skill of skills) markdown += row([
  `[${skill.name}](../skills/${skill.name}/SKILL.md)`,
  skill.description,
  requirements.get(skill.name) ?? '按技能说明检查运行环境、输入和所需软件。',
]);
markdown += '\nK-Dense 技能使用 `kdense-*` 名称；脚本、资源和依赖说明见 [K-Dense 使用说明](KDENSE.zh-CN.md)。技能文件随插件提供，具体分析包、权重和外部服务在使用环境中检查。\n\n';
markdown += `## 公开数据连接器\n\n共 ${groups.length} 类、${groups.reduce((sum, group) => sum + group.operations.length, 0)} 项操作。\`science_connector_catalog\` 返回操作名与参数，\`science-workbench mcp-config\` 输出 DSH 原生 MCP client 配置。\n\n`;
markdown += '|类别|操作|接口文档|\n|---|---|---|\n';
for (const group of groups) markdown += row([
  `${group.title} (${group.group})`,
  group.operations.map(operation => '`' + operation.name + '`').join('、'),
  `[文档](${group.docs})`,
]);
markdown += '\n公开服务的可用性和数据范围按实际响应核对。`cancer_models` 查询 cBioPortal 队列与分子特征；`cellguide` 查询 CELLxGENE 公共集合元数据。\n\n';
markdown += '## 常用操作\n\n- [使用指南](USAGE_HELP.zh-CN.md)与[分析教程](CLASSROOM.zh-CN.md)\n- [环境、模型与权限配置](CONFIGURATION.md)\n- [文件与终端](WORKSPACE_TERMINAL.zh-CN.md)\n- [本地与远程计算](REMOTE_COMPUTE.zh-CN.md)\n- [nf-core](NFCORE.zh-CN.md)与[Docker 方式](NFCORE_DOCKER.zh-CN.md)\n- [参考图复现](FIGURE_RECONSTRUCTION.zh-CN.md)与[图形编辑](PLOT_EDITOR.zh-CN.md)\n- [科学证据与报告](SCIENCE_EVIDENCE.zh-CN.md)\n';
const target = new URL('docs/COVERAGE.md', packageRoot);
if (process.argv.includes('--check')) {
  if (readFileSync(target, 'utf8') !== markdown) throw new Error('FUNCTION_DOCUMENTATION_OUT_OF_DATE');
} else {
  writeFileSync(target, markdown);
}
console.log(JSON.stringify({file: fileURLToPath(target), modules: capabilities.length, skills: total, connectorGroups: groups.length}));
