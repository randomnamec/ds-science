import {readFileSync,writeFileSync} from 'node:fs';
import {scientificContract,taskGuidance} from '../../packages/dsh-science-workbench/src/prompts/scientific-contract.mjs';
import {unifiedGuidance,plotGuidance,completionGuidance,figureGuidance} from '../../packages/dsh-science-workbench/src/prompts/unified-workbench.mjs';
const file=new URL('../../packages/dsh-science-workbench/cordis.patch.yml',import.meta.url),original=readFileSync(file,'utf8');
if((original.match(/config:\n        id: science\n/g)??[]).length!==1)throw Error('SCIENCE_PERSONA_SYNC_TARGET_INVALID');
const text=[scientificContract,taskGuidance,unifiedGuidance,plotGuidance,completionGuidance,figureGuidance].join('\n\n');
const updated=original.replace(/(              prefix: >-\n)[\s\S]*?(              includeRuntimeContext: true)/,(_,a,b)=>a+text.split('\n').map(l=>l?'                '+l:'').join('\n')+'\n'+b);
if(process.argv.includes('--check')){if(updated!==original)throw Error('SCIENCE_PERSONA_SYNC_REQUIRED');console.log('Unified scientific prompts synchronized');}else writeFileSync(file,updated);
