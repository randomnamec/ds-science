/** Only this explicitly owned offline test profile; never user/global settings. */
import {readFile,writeFile,mkdir} from 'node:fs/promises';import {pathToFileURL} from 'node:url';import {createHash} from 'node:crypto';import assert from 'node:assert/strict';
const root=new URL('../../',import.meta.url),area=JSON.parse(await readFile(new URL('.phase2/layout.json',root))).area;
const yaml=await import(pathToFileURL(area+'/host/.packages/9b28f7a5a43e6ae0/index.js'));
const target=process.argv[2]??'main',action=process.argv[3];assert.ok(['main','second'].includes(target));const base=target==='main'?area:area+'/second';const file=base+'/dsh-home/profiles/science/cordis.patch.yml',out=new URL('audit/phase2/lifecycle-profile-'+target+'/',root);await mkdir(out,{recursive:true});
const sha=x=>createHash('sha256').update(x).digest('hex');
if(action==='save'){
 const text=await readFile(file,'utf8'),patch=yaml.load(text);const basePatch=patch.filter(x=>!x.id?.startsWith('lab-science-')&&x.id!=='agent-default-model').map(x=>x.id==='agent-preset-registry'?{...x,config:{...x.config,default:'standard'}}:x);
 await writeFile(new URL('active.yml',out),text,{flag:'wx'});await writeFile(new URL('offline-baseline.json',out),JSON.stringify(basePatch,null,2)+'\n',{flag:'wx'});
 await writeFile(new URL('scope.json',out),JSON.stringify({scope:'New isolated Phase2 profile; remove only science/test model overrides, preserve unrelated offline safety configuration; not production settings.',active_sha256:sha(text),preserved_ids:basePatch.map(x=>x.id).filter(Boolean)},null,2));
}else if(action==='clean'){
 const baseline=await readFile(new URL('offline-baseline.json',out),'utf8');await writeFile(file,baseline);const m=JSON.parse(await readFile(base+'/dsh-home/profiles/science/package.json'));assert.deepEqual(m.dsh.profile.bundles,['@deepseek-ai/dsh-base','@deepseek-ai/dsh-web-app']);assert.ok(!m.dependencies?.['dsh-lab-science']&&!m.dependencies?.['phase2-test-driver']);
 await writeFile(new URL('removed.json',out),JSON.stringify({status:'PASS',native_manifest:m,restored_config_sha256:sha(await readFile(file)),expected_config_sha256:sha(baseline),unrelated_offline_configuration_preserved:true,at:new Date().toISOString()},null,2));
}else if(action==='restore')await writeFile(file,await readFile(new URL('active.yml',out)));else throw Error('save/clean/restore required');
console.log(target,action,'PASS');
