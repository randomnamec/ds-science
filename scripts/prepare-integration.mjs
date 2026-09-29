/** Create only synthetic fixtures and isolated profile patches for the pinned host. */
import { mkdir, writeFile, readFile, chmod, symlink } from 'node:fs/promises';
import { resolve, join } from 'node:path';
const root = resolve(import.meta.dirname,'..');
const area = join(root,'.phase1');
const projects = ['A','B'].map(x=>({alias:x,root:join(area,'projects',x)}));
for (const p of projects) await mkdir(p.root,{recursive:true});
await writeFile(join(projects[0].root,'known.txt'),'abc');
await writeFile(join(projects[1].root,'known.txt'),'different synthetic bytes');
for (const name of ['cancel','changing','timeout']) await writeFile(join(projects[0].root,name+'.bin'),Buffer.alloc(8192,83));
await writeFile(join(projects[0].root,'oversize.bin'),Buffer.alloc(65537,79));
try { await chmod(join(projects[0].root,'no-permission.txt'),0o600); } catch(e) {if(e.code!=='ENOENT')throw e;}
await writeFile(join(projects[0].root,'no-permission.txt'),'synthetic-denied');
await chmod(join(projects[0].root,'no-permission.txt'),0o000);
await mkdir(join(projects[0].root,'directory'),{recursive:true});
for (const [name,target] of [['outside-link',join(projects[1].root,'known.txt')],['inside-link',join(projects[0].root,'known.txt')]]) {
  try { await symlink(target,join(projects[0].root,name)); } catch(e) {if(e.code!=='EEXIST')throw e;}
}
const driverDir = join(area,'test-driver'); await mkdir(driverDir,{recursive:true});
await writeFile(join(driverDir,'index.mjs'),await readFile(join(root,'tests/integration/scripted-provider.mjs')));
await writeFile(join(driverDir,'privacy-probes.mjs'),await readFile(join(root,'tests/integration/privacy-probes.mjs')));
await writeFile(join(driverDir,'package.json'),JSON.stringify({name:'phase1-test-driver',version:'0.0.6',private:true,type:'module',license:'UNLICENSED',exports:{'.':'./index.mjs'},files:['index.mjs','privacy-probes.mjs','cordis.patch.yml'],dsh:{bundle:{patch:['./cordis.patch.yml']}},peerDependencies:{'@deepseek-ai/dsh-llm':'0.1.7-rc.2'}},null,2));
await writeFile(join(driverDir,'cordis.patch.yml'),JSON.stringify([{insert:[{id:'phase1-test-driver',name:'phase1-test-driver'}]}],null,2));
const disabled = ['llm-deepseek','llm-deepseek-account','llm-pi-ai','session-log-deepseek','session-telemetry-otel','session-title-llm','plugin-package-inventory-deepseek','deepseek-account','command-feedback','message-feedback','open-in-app','directory-picker','account-controller','workspace-changes','ui-deliverables'];
const patch = disabled.map(id=>({id,disabled:true}));
patch.push({id:'agent-default-model',config:{provider:'phase1-scripted',model:'scripted-no-model'}},
  {id:'agent-preset-registry',config:{default:'research'}},
  {id:'lab-science-projects',config:{stateRoot:join(area,'dsh-home/science-state'),projects,maxBytes:65536,timeoutMs:4000,networkPolicy:'LOOPBACK_ONLY_SEATBELT_AND_NODE_GUARD',isolation:'SEATBELT_ALLOWLIST_SYNTHETIC_ONLY'}},
  {id:'preset-standard',config:{id:'standard',name:'Standard (isolated Phase 1 control)',plugins:[]}},
  {id:'preset-cordis',disabled:true},
  {insert:[{id:'directory-picker-browse',name:'@deepseek-ai/dsh-host-directory-picker-browse'},{id:'ui-directory-picker-browse',name:'@deepseek-ai/dsh-client-ui-directory-picker-browse'}]});
await writeFile(join(area,'dsh-home/profiles/science/cordis.patch.yml'),JSON.stringify(patch,null,2));
const policy = `(version 1)
(allow default)
(deny file-read-data)
(deny file-write*)
(deny network*)
(allow process* sysctl-read mach-lookup signal file-read-metadata file-map-executable)
(allow file-read-data (subpath "/System") (subpath "/usr") (subpath "/Library") (subpath "/private/etc") (subpath "/private/var/db") (subpath "/bin") (subpath "/sbin") (subpath "/private/var/folders") (subpath "/dev") (subpath "/Users/sam/.nvm/versions/node/v26.5.0") (subpath "${area}") (subpath "${root}/tests"))
(allow file-write* (subpath "/dev") (subpath "${area}") (subpath "${root}/audit/phase1"))
(allow network-bind (local ip "localhost:18971"))
(allow network-inbound (local ip "localhost:18971"))
(allow network-outbound (remote ip "localhost:18971"))

(allow file-read-data (vnode-type DIRECTORY))
`;
await writeFile(join(area,'host.sb'),policy);
console.log('Synthetic fixtures, profile and OS sandbox policy prepared');
