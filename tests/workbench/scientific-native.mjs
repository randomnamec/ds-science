// Explicit isolated host only. Uses its sole scripted provider; no public retrieval.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {scopeData} from './science-fixture.mjs';
const layout=JSON.parse(readFileSync(process.env.SCIENCE_WORKBENCH_TEST_LAYOUT));const base=`http://127.0.0.1:${layout.port}`;
const request=async v=>{const r=await fetch(base+'/science-test',{method:'POST',headers:{'x-science-test':'owned-isolated-fixture'},body:JSON.stringify(v)});const result=await r.json();assert.ok(r.ok,JSON.stringify(result));return result;};
const rawCall=(session,name,args={})=>request({op:'call',session,name,args});
const call=async(session,name,args)=>{const r=await rawCall(session,name,args);assert.ok(!r.isError,JSON.stringify(r));return JSON.parse(r.content.filter(c=>c.type==='text').map(c=>c.text).join('')).data;};
const ready=await request({op:'ready'});assert.deepEqual(ready.providers.map(p=>p.id),['science-fixture']);
const path=join(layout.area,'project');writeFileSync(join(path,'evidence.txt'),'x'.repeat(30000)+'GeneA knockout decreased bulk tRNA modification.');
const {sessionId:session}=await request({op:'create',path});
const artifact=await call(session,'science_artifact',{path:'evidence.txt'});
const index=await call(session,'science_source_index',{artifactId:artifact.id});assert.equal(index.sourceIds.length,1);
const source=await call(session,'science_record',{id:index.sourceIds[0]});
const found=await call(session,'science_artifact_find',{id:source.normalizedTextArtifactId,needle:'GeneA'});assert.equal(found.matches[0].start,30000);
const read=await call(session,'science_artifact_read',{id:source.normalizedTextArtifactId,offset:30000});assert.ok(read.eof);assert.equal(read.offsetUnit,'UTF16_CODE_UNIT');
const span=await call(session,'science_evidence_span_register',{sourceId:source.id,textArtifactId:source.normalizedTextArtifactId,start:30000,end:30000+read.preview.length,quote:read.preview,role:'RESULT'});
const claim=await call(session,'science_claim_register',{text:'GeneA knockout decreased bulk tRNA modification in these test cells.',claimType:'FACT',importance:'CENTRAL',scope:scopeData,evidenceLinks:[{spanId:span.spanId,relation:'SUPPORTS',scopeRelation:'DIRECT'}]});
const synth=await call(session,'science_synthesis_register',{taskType:'QUICK_FACT',title:'Native fixed version fixture',sections:[{title:'Result',blocks:[{markdown:claim.text,claimIds:[claim.claimId]}]}]});
const ownCalls=async()=> (await request({op:'calls'})).filter(c=>JSON.stringify(c.messages).includes(synth.synthesisId)).length;const before=await ownCalls();const draft=await call(session,'science_synthesis_finalize',{synthesisId:synth.synthesisId});assert.equal(draft.evidenceStatus,'UNREVIEWED');assert.equal(await ownCalls(),before);
const reviewed=await call(session,'science_review',{synthesisId:synth.synthesisId,reviewScope:'ALL_REGISTERED_CLAIMS'});assert.equal(reviewed.schemaVersion,'science-review-v2');assert.equal(reviewed.claimAssessments.length,1);
const final=await call(session,'science_synthesis_finalize',{synthesisId:synth.synthesisId});assert.equal(final.evidenceStatus,'EVIDENCE_REVIEWED');
for(const preset of ['science-evidence','science-review']){const id=(await request({op:'create',path,preset})).sessionId;const schemas=await request({op:'schemas',session:id});const names=schemas.map(s=>s.name);assert.ok(names.includes('science_artifact_find'));assert.ok(!names.includes('science_review'));assert.ok(!names.includes('science_run'));if(preset==='science-evidence')assert.ok(names.includes('science_synthesis_finalize'));else assert.ok(!names.includes('science_claim_register'));}
const result={status:'PASS',host:'0.2.0-rc.2',checks:['native registered schemas','long passage read/find','source/span/claim/report chain','finalize zero calls','explicit V2 fixture review','specialist tool boundaries','MCP namespace from core-native'],externalPaidCalls:0,semanticValidity:'SCRIPTED_PROTOCOL_ONLY_NOT_ESTABLISHED',session,reportArtifactId:final.reportArtifactId};writeFileSync(join(layout.auditRoot,'scientific-native.json'),JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result));
