import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, writeFileSync, existsSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { Readable } from 'node:stream';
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
  getPlottieStudioState,
  ensurePlottieShinyStudio,
  recordPlottieStudioChoice,
} from '../../packages/dsh-science-workbench/src/plottie-templates.mjs';
import { workspaceHandler } from '../../packages/dsh-science-workbench/src/workspace/http.mjs';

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

test('Plottie Shiny Studio launcher creates persistent reopen artifacts, serves /studio/<skill>/, and supports /science/workspace/plottie-studio popup flow', async () => {
  const workOutDir = resolve(process.cwd(), '.test_plottie_shiny_out');
  try {
    const out = renderPlottieTemplate({
      skill: 'plot-volcano',
      template: 'volcano_104632',
      outputPrefix: join(workOutDir, 'volcano_104632'),
      engine: 'python',
      askShiny: false,
    });
    assert.equal(out.status, 'COMPLETED');
    assert.ok(out.shinyStudio, 'shinyStudio metadata should be returned for non-tmp workspace renders');
    assert.match(out.shinyStudio.studio_url, /\/studio\/plot-volcano\/\?tpl=volcano_104632/);
    assert.ok(existsSync(join(workOutDir, 'open_shiny_studio.command')));
    assert.ok(existsSync(join(workOutDir, 'open_shiny_studio.html')));
    assert.ok(existsSync(join(workOutDir, 'shiny_studio_entry.json')));

    const ensured = ensurePlottieShinyStudio({
      skill: 'plot-volcano',
      templateId: 'volcano_104632',
      openBrowser: false,
    });
    assert.match(ensured.studio_url, /http:\/\/127\.0\.0\.1:\d+\/studio\/plot-volcano\//);

    // Verify Unified Studio Hub serves both the 72-template Hub and interactive Shiny Studio
    const studioRes = await fetch(ensured.studio_url);
    assert.equal(studioRes.status, 200);
    const studioHtml = await studioRes.text();
    assert.match(studioHtml, /Plottie Shiny Studio/);

    // Verify /science/workspace/plottie-studio GET & POST (dismiss / open)
    const handler = workspaceHandler(
      { connection: { authorizeIndex: () => true }, sessions: new Map() },
      { scope: () => ({ root: process.cwd() }) },
      null,
      new Map(),
      null,
      null,
    );
    const callWorkspace = async (method, body) => {
      const req = Readable.from(body ? [Buffer.from(JSON.stringify(body))] : []);
      Object.assign(req, {
        url: '/science/workspace/plottie-studio',
        method,
        headers: { host: 'localhost:8000', origin: 'http://localhost:8000' },
      });
      const res = {
        status: 200,
        setHeader() {},
        writeHead(s) {
          this.status = s;
          return this;
        },
        end(b) {
          this.body = b;
        },
      };
      await handler(req, res);
      return { status: res.status, data: JSON.parse(res.body) };
    };

    const getRes = await callWorkspace('GET');
    assert.equal(getRes.status, 200);
    assert.ok(getRes.data.csrf);
    assert.equal(getRes.data.render?.template_id, 'volcano_104632');

    const dismissRes = await callWorkspace('POST', { action: 'dismiss', csrf: getRes.data.csrf });
    assert.equal(dismissRes.status, 200);
    assert.equal(dismissRes.data.status, 'DEFERRED');
    assert.equal(dismissRes.data.render?.user_choice, 'deferred');

    const reopenRes = await callWorkspace('POST', {
      action: 'open',
      skill: 'plot-volcano',
      templateId: 'volcano_104632',
      openBrowser: false,
      csrf: getRes.data.csrf,
    });
    assert.equal(reopenRes.status, 200);
    assert.equal(reopenRes.data.status, 'OPENED');
    assert.equal(reopenRes.data.render?.user_choice, 'opened');
  } finally {
    rmSync(workOutDir, { recursive: true, force: true });
    rmSync(resolve(process.cwd(), '.plottie_studio_state.json'), { force: true });
  }
});


