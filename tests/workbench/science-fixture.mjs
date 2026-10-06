import { mkdtempSync,realpathSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { Store } from '../../packages/dsh-science-workbench/src/store.mjs';
import { sourceIndex,spanRegister,readArtifact } from '../../packages/dsh-science-workbench/src/evidence.mjs';
import { claimRegister,synthesisRegister } from '../../packages/dsh-science-workbench/src/synthesis.mjs';
export const scopeData={entities:[{identifier:'TEST:1',originalName:'GeneA',resolution:'RESOLVED',species:'human'}],entitiesActuallyPerturbed:['GeneA'],perturbationType:'SINGLE_KO',substrateClass:'tRNA',modification:'m3C',site:'32',species:'human',model:'test cells',condition:'test',measurementLevel:'BULK_MODIFICATION',effectDirection:'DECREASE',unresolvedScope:[]};
export function fixture(text='GeneA knockout decreased bulk tRNA modification.',n=1) {
 const store=new Store(realpathSync(mkdtempSync(join(tmpdir(),'science-v2-')))),scope={project:'fixture',session:'test'};
 const raw=store.artifact(scope,{name:'fixture.txt',mediaType:'text/plain',bytes:Buffer.from(text)});
 const indexed=sourceIndex(store,scope,{artifactId:raw.id});const source=store.get(indexed.sourceIds[0],scope.project,'source');
 const start=text.lastIndexOf('GeneA'),end=text.length;readArtifact(store,scope,{id:source.normalizedTextArtifactId,offset:Math.max(0,start),limit:24000});
 const span=spanRegister(store,scope,{sourceId:source.id,textArtifactId:source.normalizedTextArtifactId,start:Math.max(0,start),end,quote:text.slice(Math.max(0,start)),role:'RESULT'});
 const claims=Array.from({length:n},(_,i)=>claimRegister(store,scope,{text:`Observed result ${i}: GeneA knockout decreased bulk tRNA modification.`,claimType:'FACT',importance:i===0?'CENTRAL':'SUPPORTING',scope:scopeData,evidenceLinks:[{spanId:span.id,relation:'SUPPORTS',scopeRelation:'DIRECT'}]}));
 const synthesis=synthesisRegister(store,scope,{taskType:n===1?'QUICK_FACT':'TARGET_DOSSIER',title:'Test report',sections:[{title:'Results',blocks:claims.map(c=>({markdown:c.text,claimIds:[c.id]}))}]});
 return {store,scope,raw,source,span,claims,synthesis};
}
export function verdict(packet,overrides={}) {return {schemaVersion:'science-review-v2',verdict:'PASS',summary:'Scoped support checked',claimAssessments:packet.claims.map(c=>({claimId:c.id,assessment:({FACT:'SUPPORTED',INFERENCE:'REASONABLE_INFERENCE',HYPOTHESIS:'LABELLED_HYPOTHESIS',SEARCH_GAP:'BOUNDED_SEARCH_SUPPORTED'})[c.claimType],evidenceSpanIds:c.evidenceLinks.map(l=>l.spanId),reason:'Exact source supports this bounded experimental scope.',scopeProblems:[],proposedCorrection:''})),unregisteredClaims:[],findings:[],resolvedFindingIds:[],...overrides};}
export function provider(make) {return {llm:{async *stream(request){const packet=JSON.parse(request.messages[0].content[0].text).packet;yield {type:'text-delta',text:JSON.stringify(make(packet,request))};yield {type:'finish',reason:{kind:'stop'}};yield {type:'usage',inputTokens:100,outputTokens:100};}}};}
