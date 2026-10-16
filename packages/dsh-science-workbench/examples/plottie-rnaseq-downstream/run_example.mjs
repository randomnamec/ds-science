#!/usr/bin/env node
/**
 * End-to-end runnable example demonstrating ds-science's Plottie Spec v2.0.0
 * template system across Python & R engines, column auto-mapping, and guardrails.
 */
import { mkdtempSync, writeFileSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import {
  listPlottieSkills,
  listPlottieTemplates,
  getPlottiePresets32,
  verifyPlottieSuite,
  renderPlottieTemplate,
  analyzePlottieFigure,
  ingestPlottieFigure,
  removePlottieTemplate,
} from '../../src/plottie-templates.mjs';

const outDir = mkdtempSync(join(tmpdir(), 'ds-science-plottie-demo-'));
console.log('=== 1. DS-Science Plottie 顶刊模板系统完整性校验 ===');
const audit = verifyPlottieSuite();
console.log(`校验状态: ${audit.status} | 核心技能数: ${audit.total_skills} | Spec v2.0.0 顶刊模板数: ${audit.total_templates}`);

const skills = listPlottieSkills();
for (const s of skills) {
  console.log(`  - ${s.skill_id.padEnd(20)} : ${s.label} (${s.template_count} 套模板)`);
}

const presets32 = getPlottiePresets32();
console.log(`扩展 32 类组学归档图库总分类数: ${presets32.total_categories} | 总预设数: ${presets32.total_templates}`);

console.log('\n=== 2. 构造上游 nf-core/rnaseq (DESeq2) 差异表达表并自动映射列名 ===');
const deseq2Tsv = join(outDir, 'custom_deseq2_results.tsv');
writeFileSync(
  deseq2Tsv,
  [
    'gene_symbol\tlog2FoldChange\tpadj',
    'ISG15\t4.25\t1.2e-18',
    'IFIT1\t3.80\t4.5e-15',
    'MX1\t3.10\t2.1e-11',
    'OAS1\t2.65\t8.4e-09',
    'STAT1\t1.95\t3.2e-06',
    'MYC\t-2.85\t1.5e-12',
    'CCND1\t-2.10\t6.3e-08',
    'E2F1\t-1.75\t1.9e-05',
    'ACTB\t0.12\t0.84',
    'GAPDH\t-0.08\t0.91',
    'TUBB\t0.25\t0.62',
  ].join('\n') + '\n',
);

console.log('\n=== 3. 调用 Python 引擎 + R 引擎 1:1 渲染火山图 (Nature Genetics 2025 Fig 2c 模板) ===');
const pyVolcano = renderPlottieTemplate({
  skill: 'plot-volcano',
  template: 'volcano_104632',
  inputPath: deseq2Tsv,
  outputPrefix: join(outDir, 'volcano_104632_py'),
  engine: 'python',
  exportScript: join(outDir, 'volcano_104632_standalone.R'),
  design: { n_group1: 3, n_group2: 3 },
});
console.log('[Python Engine] 输出文件:', pyVolcano.files);
console.log('[Python Engine] 诊断信息:', pyVolcano.stdout);

if (existsSync('/Users/aya/miniconda3/bin/Rscript')) {
  const rVolcano = renderPlottieTemplate({
    skill: 'plot-volcano',
    template: 'volcano_104632',
    inputPath: deseq2Tsv,
    outputPrefix: join(outDir, 'volcano_104632_r'),
    engine: 'r',
    design: { n_group1: 3, n_group2: 3 },
  });
  console.log('[R Engine]      输出文件:', rVolcano.files);
  console.log('[R Engine]      诊断信息:', rVolcano.stdout);
}

console.log('\n=== 4. 跨技能一键渲染：PCA (Cell 2023) + 富集条形图 (Nat Genet 2025) + GSEA (Nat Commun 2025) ===');
for (const [skill, template] of [
  ['plot-pca', 'pca_17028'],
  ['plot-enrichment-bar', 'enrichment_bar_105687'],
  ['plot-gsea', 'gsea_44807'],
]) {
  const res = renderPlottieTemplate({
    skill,
    template,
    outputPrefix: join(outDir, `${template}_demo`),
    engine: 'python',
  });
  console.log(`  [${skill} -> ${template}] 生成成功: ${res.files.map((f) => f.split('/').pop()).join(', ')}`);
}

console.log('\n=== 5. 验证无匹配列名时严格报错 (DataContractError，拒绝按列序号盲猜) ===');
const badCsv = join(outDir, 'bad_table.csv');
writeFileSync(badCsv, 'sample_name,foo_metric,bar_metric\nS1,10,20\n');
try {
  renderPlottieTemplate({
    skill: 'plot-volcano',
    template: 'volcano_104632',
    inputPath: badCsv,
    outputPrefix: join(outDir, 'should_fail'),
  });
} catch (err) {
  console.log('  成功拦截非法表头:', err.message.split('\n')[0]);
}

console.log('\n=== 6. 新图自动分析 → 1:1 双引擎复刻 → 自动注册入库演示 ===');
const sampleNewImage = join(outDir, 'volcano_104632_py.png');
const analysis = analyzePlottieFigure({ imagePath: sampleNewImage, skill: 'plot-volcano' });
console.log(
  `  [视觉特征提取] 尺寸: ${analysis.width}x${analysis.height} | 边框: ${analysis.frame} | 网格: ${analysis.grid} | 提取主色板: ${analysis.palette_hex.join(', ')}`,
);
const customId = 'volcano_custom_demo';
try {
  const ingested = ingestPlottieFigure({
    imagePath: sampleNewImage,
    skill: 'plot-volcano',
    templateId: customId,
    name: 'User Custom Ingested Volcano Style',
    dataPath: deseq2Tsv,
    sourceRef: 'Custom Figure Demo',
    overwrite: true,
  });
  console.log(
    `  [自动入库完成] 新增模板 ID: ${ingested.template_id} | Python & R 双引擎验证: ${ingested.python_verified} / ${ingested.r_verified} | 當前总模板数: ${ingested.catalog_total_templates}`,
  );
  console.log(`  [三联对比图]   ${ingested.compare_preview}`);
  const customRender = renderPlottieTemplate({
    skill: 'plot-volcano',
    template: customId,
    inputPath: deseq2Tsv,
    outputPrefix: join(outDir, 'rendered_from_custom_ingested_template'),
    engine: 'python',
  });
  console.log(`  [调用新入库模板渲染] 生成文件: ${customRender.files.map((f) => f.split('/').pop()).join(', ')}`);
} finally {
  removePlottieTemplate({ skill: 'plot-volcano', templateId: customId, force: true });
}

console.log(`\n示例运行完成！所有生成的 PDF/PNG/SVG 与独立 R 脚本保存在: ${outDir}`);

