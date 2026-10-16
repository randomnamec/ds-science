import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, writeFileSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import {
  listPlottieSkills,
  listPlottieTemplates,
  getPlottieSkillSpec,
  getPlottiePresets32,
  verifyPlottieSuite,
  renderPlottieTemplate,
  analyzePlottieFigure,
  ingestPlottieFigure,
  removePlottieTemplate,
} from '../../packages/dsh-science-workbench/src/plottie-templates.mjs';

test('Plottie Spec v2.0.0 suite exposes all 7 skills (72 templates) and 32-category archive catalog', () => {
  const skills = listPlottieSkills();
  assert.equal(skills.length, 7);
  const allTemplates = listPlottieTemplates();
  assert.equal(allTemplates.length, 72);
  const volcanoSpec = getPlottieSkillSpec('plot-volcano');
  assert.equal(volcanoSpec.templatesSpec.spec_version, '2.0.0');
  assert.equal(volcanoSpec.templatesSpec.templates.length, 12);
  const presets32 = getPlottiePresets32();
  assert.equal(presets32.total_categories, 32);
  assert.equal(presets32.total_templates, 477);
});

test('Plottie verify suite passes and renderPlottieTemplate renders PDF/PNG/SVG and enforces DataContractError', () => {
  const report = verifyPlottieSuite();
  assert.equal(report.status, 'PASS');
  assert.equal(report.total_skills, 7);
  assert.equal(report.total_templates, 72);

  const dir = mkdtempSync(join(tmpdir(), 'science-plottie-test-'));
  const out = renderPlottieTemplate({
    skill: 'plot-volcano',
    template: 'volcano_104632',
    outputPrefix: join(dir, 'v104632'),
    exportScript: join(dir, 'v104632.R'),
    engine: 'python',
  });
  assert.equal(out.status, 'COMPLETED');
  assert.ok(existsSync(join(dir, 'v104632.png')));
  assert.ok(existsSync(join(dir, 'v104632.pdf')));
  assert.ok(existsSync(join(dir, 'v104632.svg')));
  assert.ok(existsSync(join(dir, 'v104632.R')));

  const badCsv = join(dir, 'bad.csv');
  writeFileSync(badCsv, 'colA,colB\n1,2\n');
  assert.throws(
    () =>
      renderPlottieTemplate({
        skill: 'plot-volcano',
        template: 'volcano_104632',
        inputPath: badCsv,
        outputPrefix: join(dir, 'bad_out'),
      }),
    /SCIENCE_PLOTTIE_RENDER_FAILED/,
  );

  // Test automatic figure analysis, 1:1 reproduction, and library ingestion
  const analysis = analyzePlottieFigure({
    imagePath: join(dir, 'v104632.png'),
    skill: 'plot-volcano',
  });
  assert.equal(analysis.status, 'ANALYZED');
  assert.equal(analysis.inferred_skill, 'plot-volcano');
  assert.ok(Array.isArray(analysis.palette_hex) && analysis.palette_hex.length >= 2);

  const tempId = 'volcano_unit_test_ingest';
  try {
    const ingested = ingestPlottieFigure({
      imagePath: join(dir, 'v104632.png'),
      skill: 'plot-volcano',
      templateId: tempId,
      name: 'Unit Test Ingested Volcano',
      overwrite: true,
    });
    assert.equal(ingested.status, 'INGESTED');
    assert.equal(ingested.template_id, tempId);
    assert.equal(ingested.python_verified, true);
    assert.equal(ingested.catalog_total_templates, 73);
    assert.ok(existsSync(ingested.compare_preview));

    // Render using the newly ingested template from the library
    const customOut = renderPlottieTemplate({
      skill: 'plot-volcano',
      template: tempId,
      outputPrefix: join(dir, 'from_ingested'),
      engine: 'python',
    });
    assert.equal(customOut.status, 'COMPLETED');
    assert.ok(existsSync(join(dir, 'from_ingested.png')));
  } finally {
    const removed = removePlottieTemplate({
      skill: 'plot-volcano',
      templateId: tempId,
      force: true,
    });
    assert.equal(removed.status, 'REMOVED');
    assert.equal(removed.catalog_total_templates, 72);
  }
});

