import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { join, resolve, dirname } from 'node:path';

export const plottieRoot = fileURLToPath(
  new URL('../skills/science-figure-style/plottie/', import.meta.url),
);

export const globalStudioStatePath = '/tmp/ds_science_plottie_studio_state.json';

export function getPlottieCatalog() {
  return JSON.parse(readFileSync(join(plottieRoot, 'catalog_v2.json'), 'utf8'));
}

export function getPlottiePresets32() {
  return JSON.parse(
    readFileSync(join(plottieRoot, 'ds_science_template_presets.json'), 'utf8'),
  );
}

export function listPlottieSkills() {
  const cat = getPlottieCatalog();
  return cat.skills.map(({ skill_id, category, label, template_count, selection_rule, guardrails }) => ({
    skill_id,
    category,
    label,
    template_count,
    selection_rule,
    guardrails,
  }));
}

export function listPlottieTemplates(skillOrCategory) {
  const cat = getPlottieCatalog();
  if (!skillOrCategory) return cat.skills.flatMap((s) => s.templates.map((t) => ({ ...t, skill_id: s.skill_id, category: s.category })));
  const found = cat.skills.find(
    (s) => s.skill_id === skillOrCategory || s.category === skillOrCategory,
  );
  if (!found) throw new Error(`SCIENCE_PLOTTIE_SKILL_NOT_FOUND:${skillOrCategory}`);
  return found.templates;
}

export function getPlottieSkillSpec(skillOrCategory) {
  const cat = getPlottieCatalog();
  const found = cat.skills.find(
    (s) => s.skill_id === skillOrCategory || s.category === skillOrCategory,
  );
  if (!found) throw new Error(`SCIENCE_PLOTTIE_SKILL_NOT_FOUND:${skillOrCategory}`);
  const sdir = join(plottieRoot, found.skill_id);
  return {
    skill_id: found.skill_id,
    category: found.category,
    templatesSpec: JSON.parse(readFileSync(join(sdir, 'spec/templates.json'), 'utf8')),
    columnAliases: JSON.parse(readFileSync(join(sdir, 'spec/column_aliases.json'), 'utf8')),
  };
}

function readRawPlottieStudioState(cwd = process.cwd()) {
  const candidates = [
    globalStudioStatePath,
    join(resolve(cwd), '.plottie_studio_state.json'),
  ];
  let best = null;
  for (const p of candidates) {
    try {
      if (existsSync(p)) {
        const parsed = JSON.parse(readFileSync(p, 'utf8'));
        if (parsed && parsed.timestamp && (!best || parsed.timestamp > best.timestamp)) {
          best = parsed;
        }
      }
    } catch {}
  }
  return best;
}

export function getPlottieStudioState({ cwd = process.cwd() } = {}) {
  const best = readRawPlottieStudioState(cwd);
  return {
    status: best ? 'READY' : 'IDLE',
    render: best,
    studioUrl: best?.studio_url ?? null,
    hubUrl: best?.hub_url ?? null,
    ...(best ?? {}),
  };
}

export function recordPlottieStudioChoice(arg1 = 'deferred', arg2 = {}) {
  const opts = typeof arg1 === 'string' ? { choice: arg1, ...arg2 } : (arg1 ?? {});
  const { choice = 'deferred', renderId = null, cwd = process.cwd() } = opts;
  const current = readRawPlottieStudioState(cwd);
  if (!current) {
    return { status: 'IDLE', render: null, studioUrl: null, hubUrl: null };
  }
  if (renderId && current.render_id !== renderId) {
    return {
      status: 'READY',
      render: current,
      studioUrl: current.studio_url ?? null,
      hubUrl: current.hub_url ?? null,
      ...current,
    };
  }
  current.user_choice = choice;
  current.choice_timestamp = Date.now();
  const targets = [
    globalStudioStatePath,
    join(resolve(cwd), '.plottie_studio_state.json'),
  ];
  if (current.out_dir && existsSync(current.out_dir)) {
    targets.push(join(current.out_dir, 'shiny_studio_entry.json'));
  }
  for (const t of targets) {
    try {
      writeFileSync(t, JSON.stringify(current, null, 2), 'utf8');
    } catch {}
  }
  return {
    status: choice === 'opened' ? 'OPENED' : 'DEFERRED',
    render: current,
    studioUrl: current.studio_url ?? null,
    hubUrl: current.hub_url ?? null,
    ...current,
  };
}

export function ensurePlottieShinyStudio({
  skill = 'plot-volcano',
  template = '',
  templateId = '',
  port = 8780,
  openBrowser = false,
  python,
  cwd = process.cwd(),
} = {}) {
  const pyExe = python ?? (existsSync('/opt/homebrew/bin/python3') ? '/opt/homebrew/bin/python3' : 'python3');
  const launcher = join(plottieRoot, 'shiny_launcher.py');
  const tpl = template || templateId || '';
  const argv = [
    launcher,
    openBrowser ? '--open-now' : '--ensure-server',
    '--skill',
    skill || 'plot-volcano',
    '--port',
    String(port || 8780),
  ];
  if (tpl) argv.push('--template', tpl);
  const res = spawnSync(pyExe, argv, {
    cwd,
    encoding: 'utf8',
    timeout: 15000,
  });
  if (res.status !== 0) {
    throw new Error(`SCIENCE_PLOTTIE_STUDIO_FAILED:${(res.stderr || res.stdout || '').trim()}`);
  }
  const parsed = JSON.parse(res.stdout.trim());
  return {
    ...parsed,
    studioUrl: parsed.studio_url ?? null,
    hubUrl: parsed.hub_url ?? null,
  };
}

export function verifyPlottieSuite({ python } = {}) {
  const pyExe = python ?? (existsSync('/opt/homebrew/bin/python3') ? '/opt/homebrew/bin/python3' : 'python3');
  const hub = join(plottieRoot, 'studio_hub.py');
  const res = spawnSync(pyExe, [hub, 'verify', '--json'], {
    encoding: 'utf8',
    timeout: 30000,
  });
  if (res.status !== 0) {
    throw new Error(`SCIENCE_PLOTTIE_VERIFY_FAILED:${res.stderr || res.stdout}`);
  }
  return JSON.parse(res.stdout);
}

export function renderPlottieTemplate({
  skill,
  template,
  inputPath,
  outputPrefix = 'plottie_out',
  engine = 'python',
  python,
  rscript,
  exportScript,
  params,
  design,
  askShiny = true,
  openShiny = false,
  cwd = process.cwd(),
}) {
  if (!skill || !template) throw new Error('SCIENCE_PLOTTIE_SKILL_AND_TEMPLATE_REQUIRED');
  if (!['python', 'r'].includes(engine)) throw new Error('SCIENCE_PLOTTIE_ENGINE_INVALID');
  const pyExe = python ?? (existsSync('/opt/homebrew/bin/python3') ? '/opt/homebrew/bin/python3' : 'python3');
  const hub = join(plottieRoot, 'studio_hub.py');
  const resolvedOut = resolve(cwd, outputPrefix);
  const argv = [
    hub,
    'render',
    '--skill',
    skill,
    '--template',
    template,
    '--engine',
    engine,
    '--output-prefix',
    resolvedOut,
  ];
  if (inputPath) argv.push('--input', resolve(cwd, inputPath));
  if (rscript) argv.push('--rscript', rscript);
  if (exportScript) argv.push('--export-script', resolve(cwd, exportScript));
  if (params) argv.push('--params', typeof params === 'string' ? params : JSON.stringify(params));
  if (design) argv.push('--design', typeof design === 'string' ? design : JSON.stringify(design));
  if (!askShiny) argv.push('--no-ask-shiny');
  if (openShiny) argv.push('--open-shiny');

  const res = spawnSync(pyExe, argv, {
    cwd,
    encoding: 'utf8',
    timeout: 120000,
  });
  if (res.status !== 0) {
    throw new Error(`SCIENCE_PLOTTIE_RENDER_FAILED:${(res.stderr || res.stdout || '').trim()}`);
  }
  const files = ['pdf', 'png', 'svg']
    .map((ext) => `${resolvedOut}.${ext}`)
    .filter((f) => existsSync(f));
  if (exportScript && existsSync(resolve(cwd, exportScript))) {
    files.push(resolve(cwd, exportScript));
  }
  const outDir = dirname(resolvedOut);
  const entryJsonPath = join(outDir, 'shiny_studio_entry.json');
  let shinyStudio = null;
  if (existsSync(entryJsonPath)) {
    try {
      shinyStudio = JSON.parse(readFileSync(entryJsonPath, 'utf8'));
    } catch {}
  } else {
    shinyStudio = getPlottieStudioState({ cwd });
  }
  return {
    status: 'COMPLETED',
    skill,
    template,
    engine,
    outputPrefix: resolvedOut,
    files,
    shinyStudio,
    stdout: res.stdout.trim(),
    stderr: res.stderr.trim(),
  };
}

export function analyzePlottieFigure({
  imagePath,
  skill,
  python,
  cwd = process.cwd(),
}) {
  if (!imagePath) throw new Error('SCIENCE_PLOTTIE_IMAGE_PATH_REQUIRED');
  const pyExe = python ?? (existsSync('/opt/homebrew/bin/python3') ? '/opt/homebrew/bin/python3' : 'python3');
  const hub = join(plottieRoot, 'studio_hub.py');
  const argv = [hub, 'analyze', '--image', resolve(cwd, imagePath), '--json'];
  if (skill) argv.push('--skill', skill);
  const res = spawnSync(pyExe, argv, {
    cwd,
    encoding: 'utf8',
    timeout: 60000,
  });
  if (res.status !== 0) {
    throw new Error(`SCIENCE_PLOTTIE_ANALYZE_FAILED:${(res.stderr || res.stdout || '').trim()}`);
  }
  return JSON.parse(res.stdout);
}

export function ingestPlottieFigure({
  imagePath,
  skill,
  baseTemplateId,
  templateId,
  name,
  dataPath,
  sourceRef,
  params,
  verifyDualEngines = true,
  overwrite = false,
  python,
  rscript,
  cwd = process.cwd(),
}) {
  if (!imagePath) throw new Error('SCIENCE_PLOTTIE_IMAGE_PATH_REQUIRED');
  const pyExe = python ?? (existsSync('/opt/homebrew/bin/python3') ? '/opt/homebrew/bin/python3' : 'python3');
  const hub = join(plottieRoot, 'studio_hub.py');
  const argv = [hub, 'ingest', '--image', resolve(cwd, imagePath), '--json'];
  if (skill) argv.push('--skill', skill);
  if (baseTemplateId) argv.push('--base-template', baseTemplateId);
  if (templateId) argv.push('--template-id', templateId);
  if (name) argv.push('--name', name);
  if (dataPath) argv.push('--data', resolve(cwd, dataPath));
  if (sourceRef) argv.push('--source-ref', sourceRef);
  if (params) argv.push('--params', typeof params === 'string' ? params : JSON.stringify(params));
  if (!verifyDualEngines) argv.push('--no-verify');
  if (overwrite) argv.push('--overwrite');
  if (rscript) argv.push('--rscript', rscript);

  const res = spawnSync(pyExe, argv, {
    cwd,
    encoding: 'utf8',
    timeout: 180000,
  });
  if (res.status !== 0) {
    throw new Error(`SCIENCE_PLOTTIE_INGEST_FAILED:${(res.stderr || res.stdout || '').trim()}`);
  }
  return JSON.parse(res.stdout);
}

export function removePlottieTemplate({
  skill,
  templateId,
  force = false,
  python,
  cwd = process.cwd(),
}) {
  if (!skill || !templateId) throw new Error('SCIENCE_PLOTTIE_SKILL_AND_TEMPLATE_ID_REQUIRED');
  const pyExe = python ?? (existsSync('/opt/homebrew/bin/python3') ? '/opt/homebrew/bin/python3' : 'python3');
  const hub = join(plottieRoot, 'studio_hub.py');
  const argv = [hub, 'remove', '--skill', skill, '--template-id', templateId, '--json'];
  if (force) argv.push('--force');
  const res = spawnSync(pyExe, argv, {
    cwd,
    encoding: 'utf8',
    timeout: 30000,
  });
  if (res.status !== 0) {
    throw new Error(`SCIENCE_PLOTTIE_REMOVE_FAILED:${(res.stderr || res.stdout || '').trim()}`);
  }
  return JSON.parse(res.stdout);
}
