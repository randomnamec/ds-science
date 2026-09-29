import {loadOverlayPatches} from '../.phase1/upstream/packages/boot/app-boot/lib/index.js';
import {mkdir,readFile,writeFile,stat} from 'node:fs/promises';import {resolve,join} from 'node:path';
const root=resolve(import.meta.dirname,'..'),base=join(root,'.phase1/clean-dsh-home'),dir=join(base,'profiles/science');
try{await stat(base);throw new Error('Clean verification directory exists; do not overwrite prior evidence');}catch(e){if(e.code!=='ENOENT')throw e;}
await mkdir(dir,{recursive:true});
await writeFile(join(dir,'package.json'),JSON.stringify({name:'phase1-clean-install',private:true,dependencies:{},dsh:{profile:{bundles:['@deepseek-ai/dsh-base','@deepseek-ai/dsh-web-app']}}},null,2));
const patch=loadOverlayPatches('phase1',join(root,'audit/phase1/pre-uninstall-profile-patch.json'));
for(const x of patch)if(x.id==='lab-science-projects')x.config.stateRoot=join(base,'science-state');
await writeFile(join(dir,'cordis.patch.yml'),JSON.stringify(patch,null,2));
await writeFile(join(root,'.phase1/host-clean.sb'),(await readFile(join(root,'.phase1/host.sb'),'utf8')).replaceAll('18971','18972'));
console.log('Created never-used clean home/profile; zero dependencies and no product modules before install.');
