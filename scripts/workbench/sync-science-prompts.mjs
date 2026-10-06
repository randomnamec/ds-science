// Sync shared guidance into the actual native persona YAML without importing vendor bodies.
import {readFileSync,writeFileSync} from 'node:fs';
import {scientificContract,taskGuidance,specialistGuidance} from '../../packages/dsh-science-workbench/src/prompts/scientific-contract.mjs';
const file=new URL('../../packages/dsh-science-workbench/cordis.patch.yml',import.meta.url);const original=readFileSync(file,'utf8');
let updated=original.replace(/(              prefix: >-\n)([\s\S]*?)(              includeRuntimeContext: true)/,(_,start,body,end)=>{
 const base=body.split('                SCIENCE_EVIDENCE_CONTRACT_V2')[0].trimEnd();const extra=(scientificContract+'\n\n'+taskGuidance).split('\n').map(l=>l?'                '+l:'').join('\n');return start+base+'\n'+extra+'\n'+end;
});
let i=0;const prompts=[scientificContract+'\n\n'+specialistGuidance.evidence,specialistGuidance.analysis,specialistGuidance.review];updated=updated.replace(/              prefix: ".*"/g,()=> '              prefix: '+JSON.stringify(prompts[i++]));
if(i!==3)throw Error('SCIENCE_PERSONA_SYNC_TARGETS_INVALID');
if(process.argv.includes('--check')){if(updated!==original)throw Error('SCIENCE_PERSONA_SYNC_REQUIRED');console.log('Scientific persona prompts synchronized');}else writeFileSync(file,updated);
