import { spawnSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, mkdtempSync } from 'node:fs';
import { dirname, resolve, join } from 'node:path';
import { fileURLToPath,pathToFileURL } from 'node:url';

// Keep publication checks independent of the user's npm cache permissions.
const npmEnv={...process.env,npm_config_cache:mkdtempSync(join(tmpdir(),'science-npm-cache-'))};
const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const repository = JSON.parse(readFileSync(resolve(root, 'package.json'), 'utf8'));
const productRoot = resolve(root, 'packages/dsh-science-workbench');
const product = JSON.parse(readFileSync(resolve(productRoot, 'package.json'), 'utf8'));

test('repository root is an installable DSH bundle for the current product', () => {
  assert.equal(repository.name, product.name);
  assert.equal(repository.version, product.version);
  assert.equal(repository.description, product.description);
  assert.deepEqual(repository.peerDependencies, product.peerDependencies);
  assert.equal(
    repository.dsh?.bundle?.patch,
    './packages/dsh-science-workbench/cordis.patch.yml',
  );
  assert.ok(existsSync(resolve(root, repository.dsh.bundle.patch)));
  assert.ok(repository.files.includes('packages/dsh-science-workbench'));
  assert.deepEqual(repository.dsh.client, product.dsh.client);
});

test('repository bundle exposes the same runtime entrypoints as the release package', () => {
  assert.ok(repository.exports, 'repository exports are required');
  assert.ok(repository.bin, 'repository bins are required');
  for (const [name, target] of Object.entries(product.exports)) {
    const expected = name === './package.json'
      ? './package.json'
      : `./packages/dsh-science-workbench/${target.slice(2)}`;
    assert.equal(repository.exports[name], expected, `export ${name}`);
    assert.ok(existsSync(resolve(root, repository.exports[name])), `export target ${name}`);
  }
  for (const [name, target] of Object.entries(product.bin)) {
    const expected = `./packages/dsh-science-workbench/${target.slice(2)}`;
    assert.equal(repository.bin[name], expected, `bin ${name}`);
    assert.ok(existsSync(resolve(root, repository.bin[name])), `bin target ${name}`);
  }
});

test('both npm publication sets include schemas and executable scientific prompts after extraction',()=>{
  // npm pack dry-run uses the actual publication rules of each package, never the source tree alone.
  for(const cwd of [root,productRoot]) {
    const packed=spawnSync('npm',['pack','--dry-run','--json','--ignore-scripts'],{cwd,env:npmEnv,encoding:'utf8',timeout:30000});assert.equal(packed.status,0,packed.stderr);
    const files=JSON.parse(packed.stdout)[0].files.map(f=>f.path);const prefix=cwd===root?'packages/dsh-science-workbench/':'';
    for(const id of ['rnaseq','single-cell','spatial','epigenetics','plotting','reconstruction','report'])
      assert.ok(files.includes(prefix+'src/workspace/help-covers/'+id+'.png'),'bundled help cover '+id);
    assert.ok(files.includes(prefix+'src/workspace/help.css'),'bundled help gallery CSS');
    for(const resource of ['src/compute/ssh-setup.mjs','workers/ssh_setup.py','examples/remote-compute/ssh-demo.mjs'])assert.ok(files.includes(prefix+resource),'bundled SSH setup resource '+resource);
    for(const resource of ['src/runtime/index.mjs','src/runtime/service.mjs','src/runtime/lineage.mjs','src/reproduction.mjs','docs/P1_RUN_CHAIN.zh-CN.md'])assert.ok(files.includes(prefix+resource),'bundled runtime resource '+resource);
    for(const resource of ['src/classroom/catalog.mjs','src/classroom/service.mjs','src/classroom/view.mjs','src/classroom/classroom.js','src/classroom/classroom.css','workers/classroom.py','src/updates/service.mjs','docs/PLUGIN_UPDATES.zh-CN.md'])
      assert.ok(files.includes(prefix+resource),'bundled classroom resource '+resource);
    assert.ok(files.includes(prefix+'src/workspace/help-covers/prompts.json'),'cover generation prompts');
    const vendors=JSON.parse(readFileSync(join(productRoot,'src/workspace/vendor/manifest.json'),'utf8'));
    for(const vendor of vendors)for(const resource of Object.keys(vendor.files))assert.ok(files.includes(prefix+'src/workspace/vendor/'+resource),'bundled vendor resource '+resource);
    for(const resource of ['src/workspace/dsh-client.js','src/workspace/client.js','src/workspace/science-forms.js','src/workspace/service.mjs','src/workspace/http.mjs','src/workspace/vendor/xterm.js','src/workspace/vendor/addon-fit.js','src/workspace/vendor/xterm.LICENSE','src/workspace/vendor/pdf.mjs','src/workspace/vendor/pdf.worker.mjs','src/workspace/vendor/pdfjs.LICENSE','workers/workspace_bridge.py'])assert.ok(files.includes(prefix+resource),resource);
    for(const resource of ['schemas/evidence.schema.json','schemas/claim.schema.json','schemas/source.schema.json','schemas/synthesis.schema.json','schemas/review-v2.schema.json','src/prompts/scientific-contract.mjs','src/prompts/scientific-review.mjs','src/prompts/unified-workbench.mjs','src/review-budget.mjs','schemas/software-check.schema.json','schemas/version-decision.schema.json','schemas/plot-spec.schema.json','schemas/parameter.schema.json','schemas/analysis-recipe.schema.json','schemas/workflow.schema.json','shiny/app.R','renderers/r/recipe.R','renderers/python/recipe.py','workers/software_probe.py','workers/software_probe.R','skills/science-nfcore/scripts/version_policy.py','docs/PARAMETER_COVERAGE.csv'])assert.ok(files.includes(prefix+resource),resource);
  }
  const directory=mkdtempSync(join(tmpdir(),'science-unpacked-'));
  const packed=spawnSync('npm',['pack','--json','--ignore-scripts','--pack-destination',directory],{cwd:productRoot,env:npmEnv,encoding:'utf8',timeout:30000});assert.equal(packed.status,0,packed.stderr);
  const filename=JSON.parse(packed.stdout)[0].filename;const unpack=spawnSync('tar',['-xzf',join(directory,filename),'-C',directory],{encoding:'utf8'});assert.equal(unpack.status,0,unpack.stderr);
  const test=spawnSync(process.execPath,['--input-type=module','-e',`const {schemas}=await import(${JSON.stringify(pathToFileURL(join(directory,'package/src/contracts.mjs')).href)}); const {textWindow}=await import(${JSON.stringify(pathToFileURL(join(directory,'package/src/evidence.mjs')).href)}); const {RuntimeTrace,RunLineage}=await import(${JSON.stringify(pathToFileURL(join(directory,'package/src/runtime/index.mjs')).href)}); const {reproductionBundle}=await import(${JSON.stringify(pathToFileURL(join(directory,'package/src/reproduction.mjs')).href)}); if(!schemas.claim||textWindow('late',{offset:2}).preview!=='te'||!RuntimeTrace||!RunLineage||!reproductionBundle)throw Error('unpacked runtime failed');`],{cwd:directory,encoding:'utf8'});assert.equal(test.status,0,test.stderr);
});
