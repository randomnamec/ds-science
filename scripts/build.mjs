/** Dependency-free ESM product: syntax check and emit the exact implemented wire schemas. */
import {execFileSync} from 'node:child_process';
import {mkdir,writeFile,readFile} from 'node:fs/promises';
import {resolve,join} from 'node:path';
import assert from 'node:assert/strict';
import {CONTRACTS,VERSION,HOST_VERSION} from '../packages/dsh-lab-science/src/contracts.mjs';
const root=resolve(import.meta.dirname,'..');
for(const file of ['index','tools','contracts'])execFileSync(process.execPath,['--check',join(root,'packages/dsh-lab-science/src',file+'.mjs')]);
const manifest=JSON.parse(await readFile(join(root,'packages/dsh-lab-science/package.json')));
assert.equal(manifest.version,VERSION);assert.equal(manifest.engines.dsh,HOST_VERSION);
assert.equal(manifest.dependencies,undefined);assert.equal(manifest.scripts,undefined);
await mkdir(join(root,'contracts'),{recursive:true});
await writeFile(join(root,'contracts/phase1-v1.json'),JSON.stringify({schema_version:'1.0',plugin_version:VERSION,host_version:HOST_VERSION,tools:CONTRACTS},null,2)+'\n');
console.log('ESM syntax and manifest versions checked; contracts/phase1-v1.json emitted. No transpilation or runtime dependencies bundled.');
