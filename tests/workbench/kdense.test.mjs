import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, writeFileSync, readFileSync, cpSync, rmSync, symlinkSync, chmodSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { kdenseRoot, kdenseIndex, kdenseSummaries, loadKdenseSkill, kdenseProvider, verifyKdense } from '../../packages/dsh-science-workbench/src/kdense.mjs';
import { skillCatalog, discover } from '../../packages/dsh-science-workbench/src/skills.mjs';

function fixture() {
  const root = mkdtempSync(join(tmpdir(), 'science-kdense-test-'));
  const source = kdenseIndex(), entry = source.skills.find(s => s.name === 'kdense-scanpy');
  mkdirSync(join(root, 'skills'), { recursive: true });
  cpSync(join(kdenseRoot, 'skills/scanpy'), join(root, 'skills/scanpy'), { recursive: true });
  const index = { ...source, skills: [entry], files: Object.fromEntries(Object.entries(source.files).filter(([p]) => p.startsWith('skills/scanpy/'))) };
  writeFileSync(join(root, 'index.json'), JSON.stringify(index));
  return { root, index, close: () => rmSync(root, { recursive: true, force: true }) };
}

test('196 unique names preserve all 33 original methods and 162 pinned K-Dense skills', () => {
  const all = skillCatalog();
  assert.equal(all.length, 196); assert.equal(new Set(all.map(x => x.name)).size, 196);
  assert.equal(skillCatalog('workbench').length, 34); assert.equal(skillCatalog('kdense').length, 162);
  assert.throws(() => skillCatalog('typo'), /SOURCE_INVALID/);
});

test('all imported bodies load with their real resources, provenance and workbench contract', () => {
  for (const summary of kdenseSummaries()) {
    const loaded = loadKdenseSkill(summary.name);
    assert.ok(loaded.content.length > 500);
    assert.equal(loaded.resourceBase.path, summary.resourceBase.path);
    assert.ok(loaded.content.includes(kdenseIndex().commit));
    assert.ok(loaded.content.includes('not its scientific dependencies'));
    assert.ok(loaded.content.includes('science_artifact'));
    assert.ok(loaded.content.includes('science-nfcore-run'));
  }
  assert.equal(loadKdenseSkill('kdense-does-not-exist'), undefined);
});

test('selected methods are discoverable in Chinese and by exact original or namespaced names', () => {
  assert.equal(discover('单细胞 质控 聚类', 1)[0].name, 'kdense-scanpy');
  assert.equal(discover('scanpy', 1)[0].name, 'kdense-scanpy');
  assert.equal(discover('kdense-statistical-analysis', 1)[0].name, 'kdense-statistical-analysis');
  assert.equal(discover('science-nfcore-run', 1)[0].name, 'science-nfcore-run');
  assert.ok(discover('统计分析', 4, 'kdense').every(x => x.source === 'kdense'));
  for (const entry of kdenseSummaries()) assert.equal(discover(entry.name, 1)[0].name, entry.name);
});

test('provider lists metadata lazily, then refuses a changed body when it is loaded', async () => {
  const f = fixture(); try {
    const path = join(f.root, 'skills/scanpy/SKILL.md');
    writeFileSync(path, readFileSync(path, 'utf8') + '\nchanged');
    const provider = kdenseProvider(f.root), entries = await provider.list();
    assert.equal(entries.length, 1); assert.equal(entries[0].content, undefined);
    await assert.rejects(provider.get(entries[0]), /HASH_MISMATCH/);
  } finally { f.close(); }
});

test('1887 pinned resource files verify; dependency readiness is explicitly not implied', () => {
  const report = verifyKdense();
  assert.equal(report.status, 'PASS'); assert.equal(report.files, 1887);
  assert.equal(report.dependencyReadiness, 'NOT_PROBED'); assert.equal(report.scientificExecution, 'NOT_RUN');
  assert.deepEqual(report.excluded.map(x => x.name), ['docx', 'pdf', 'pptx', 'xlsx']);
  assert.ok(!skillCatalog().some(x => ['kdense-docx', 'kdense-pdf', 'kdense-pptx', 'kdense-xlsx'].includes(x.name)));
});

test('resource corruption is reported separately from skill body availability', () => {
  const f = fixture(); try {
    const relative = Object.keys(f.index.files).find(x => x !== 'skills/scanpy/SKILL.md');
    writeFileSync(join(f.root, relative), 'changed resource');
    assert.ok(loadKdenseSkill('kdense-scanpy', f.root));
    const report = verifyKdense(f.root);
    assert.equal(report.status, 'FAIL'); assert.equal(report.failures[0].path, relative);
  } finally { f.close(); }
});

test('integrity verification detects lost executable permissions', () => {
  const f = fixture(); try {
    const relative=Object.keys(f.index.files)[0];
    f.index.modes={...f.index.modes,[relative]:'0755'};
    writeFileSync(join(f.root,'index.json'),JSON.stringify(f.index));
    chmodSync(join(f.root,relative),0o644);
    assert.ok(verifyKdense(f.root).failures.some(x=>x.path===relative&&x.error==='EXECUTABLE_MODE_MISMATCH'));
  } finally { f.close(); }
});

test('provider refuses path escape, symlink escape, duplicate aliases and cancelled loads', async () => {
  const f = fixture(); try {
    const outside = join(f.root, 'outside.md'); writeFileSync(outside, 'unrelated');
    const path = join(f.root, 'skills/scanpy/SKILL.md'); rmSync(path); symlinkSync(outside, path);
    assert.throws(() => loadKdenseSkill('kdense-scanpy', f.root), /PATH_OUTSIDE_LIBRARY/);
    f.index.skills[0].path = '../outside.md'; writeFileSync(join(f.root, 'index.json'), JSON.stringify(f.index));
    assert.throws(() => kdenseSummaries(f.root), /PATH_INVALID/);
    f.index.skills.push(f.index.skills[0]); writeFileSync(join(f.root, 'index.json'), JSON.stringify(f.index));
    assert.throws(() => kdenseIndex(f.root), /ENTRY_INVALID/);
    const controller = new AbortController(); controller.abort();
    await assert.rejects(kdenseProvider().get({ locator: 'kdense-scanpy' }, { signal: controller.signal }), /abort/i);
  } finally { f.close(); }
});
