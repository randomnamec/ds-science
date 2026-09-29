/** Remove only Phase1 science overrides from our private profile; keep safety controls and history. */
import {loadOverlayPatches} from '../.phase1/upstream/packages/boot/app-boot/lib/index.js';
import {readFile,writeFile} from 'node:fs/promises';import {resolve,join} from 'node:path';
const root=resolve(import.meta.dirname,'..'),home=process.argv.includes('--clean')?'clean-dsh-home':'dsh-home',path=join(root,'.phase1',home,'profiles/science/cordis.patch.yml');
const patch=loadOverlayPatches('phase1',path).filter(x=>x.id!=='lab-science-projects' && !(x.id==='agent-default-model' && x.config?.provider==='phase1-scripted'));
for(const x of patch)if(x.id==='agent-preset-registry')x.config={default:'standard'};
await writeFile(path,JSON.stringify(patch,null,2)+'\n');console.log('Removed science-only overrides; preserved isolated safety settings.');
