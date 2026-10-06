// Source-grounded, zero-model local examples. These are deliverable demonstrations, not a live benchmark.
import {readFileSync,writeFileSync,mkdirSync,mkdtempSync} from 'node:fs';import {join} from 'node:path';import {tmpdir} from 'node:os';
import {Store} from '../../packages/dsh-science-workbench/src/store.mjs';
import {sourceIndex,findArtifact,readArtifact,spanRegister} from '../../packages/dsh-science-workbench/src/evidence.mjs';
import {claimRegister,gapRegister,synthesisRegister,synthesisFinalize} from '../../packages/dsh-science-workbench/src/synthesis.mjs';
import {scopeData} from './science-fixture.mjs';
const out=process.argv[2]??'audit/workbench-history/0.9.6/examples';mkdirSync(out,{recursive:true});const store=new Store(mkdtempSync(join(tmpdir(),'science-examples-'))),scope={project:'examples',session:'offline'};const results=[];
try {
 function source(pmid,late=false) {
  const v=JSON.parse(readFileSync(new URL(`./fixtures/literature/${pmid}.excerpts.json`,import.meta.url),'utf8'));const quote=v.excerpts[0].quote;
  // A fixture container holds the authentic quote; it is explicitly USER_PROVIDED, not a fake full article.
  const raw=store.artifact(scope,{name:`case/${pmid}.txt`,mediaType:'text/plain',bytes:Buffer.from((late?'Fixture padding.\n'.repeat(2000):'')+quote),source:{kind:'fixture-excerpt',pmid,sourceUrl:v.source.fulltextUrl??v.source.metadataUrl,sourceSha256:v.source.fulltextSha256??v.source.metadataSha256}});
  const indexed=sourceIndex(store,scope,{artifactId:raw.id});const s=store.get(indexed.sourceIds[0],scope.project,'source');const found=findArtifact(store,scope,{id:s.normalizedTextArtifactId,needle:quote.slice(0,50)});const start=found.matches[0].start;readArtifact(store,scope,{id:s.normalizedTextArtifactId,offset:start});
  return {raw,span:spanRegister(store,scope,{sourceId:s.id,textArtifactId:s.normalizedTextArtifactId,start,end:start+quote.length,quote,role:'RESULT'})};
 }
 function claim(text,span,scoped=scopeData,type='FACT') {return claimRegister(store,scope,{text,claimType:type,importance:'CENTRAL',scope:scoped,evidenceLinks:span?[{spanId:span.id,relation:'SUPPORTS',scopeRelation:'DIRECT'}]:[]});}
 function deliver(name,type,claims,markdown,searchLogIds=[]) {
  const synthesis=synthesisRegister(store,scope,{taskType:type,title:name,sections:[{title:'研究结论与边界',blocks:[{markdown,claimIds:claims.map(c=>c.id)}]}],searchLogIds});const state=synthesisFinalize(store,scope,{synthesisId:synthesis.id});writeFileSync(join(out,name+'.md'),store.readBlob(synthesis.reportSha256));writeFileSync(join(out,name+'.manifest.json'),store.readBlob(synthesis.manifestSha256));results.push({case:name,...state});
 }
 const a=source('15861136');const ca=claim('该研究报告 PKB/RSK 对 METTL1 Ser27 的磷酸化与酶失活；这不等同表达量变化。',a.span,{...scopeData,entities:[{identifier:'METTL1',originalName:'METTL1',resolution:'RESOLVED',species:'human'}],entitiesActuallyPerturbed:['METTL1'],perturbationType:'OTHER',substrateClass:'tRNA',modification:'phosphorylation',site:'Ser27',measurementLevel:'OTHER',effectDirection:'DECREASE'});
 deliver('A-quick-fact','QUICK_FACT',[ca],ca.text+'\n\n仅使用固定摘要片段；未运行额外模型或独立语义复核。');
 const b=source('38982125',true);const cb=claim('该研究已有 HAC-seq 和 METTL2A/2B 联合扰动；这些组合不能静默改成 METTL2A 单基因闭环。',b.span,{...scopeData,entitiesActuallyPerturbed:['METTL2A','METTL2B'],perturbationType:'COMBINED_KO',measurementLevel:'SITE_MODIFICATION',effectDirection:'UNKNOWN'});
 const h=claim('假说：在明确定义的新背景中，单个旁系同源基因的贡献可能与组合扰动不同。',null,scopeData,'HYPOTHESIS');
 deliver('B-long-dossier','TARGET_DOSSIER',[cb,h],cb.text+'\n\n'+h.text+'\n\n增量是特定背景中的单基因贡献，既有映射方法不是新方法。先核对相关原始研究与数据可用性，再判断是否值得继续。假说尚无直接支持，资源/成本未知。');
 const c=source('32427860');const prior=claim('已有 DALRD3 与 METTL2A/2B 及 arginine tRNA 识别工作，不能称伙伴完全未知。',c.span,{...scopeData,entitiesActuallyPerturbed:['METTL2A','METTL2B','DALRD3'],perturbationType:'OTHER',effectDirection:'UNKNOWN'});
 const cg=claim('截至2026-10-06，此演示的固定输入不包含特定新应激背景的直接实验；不能推出领域缺口。',null,scopeData,'SEARCH_GAP');
 const log=store.createDomain('search-log',scope,{database:'OFFLINE_FIXTURE_NOT_LIVE_SEARCH',operation:'fixed-reference-inspection',exactQuery:'DALRD3 METTL2A/B context',queryTranslation:null,searchedFields:'FIXED_REFERENCE_ONLY',aliases:[],executedAt:'2026-10-06T00:00:00Z',requestedLimit:1,pagination:{},pageOrdinal:1,totalHits:null,recordsReturned:1,resultArtifactId:c.raw.id,sourceIds:[c.span.sourceId],coverageStatus:'INCONCLUSIVE',stoppingReason:'FIXED_REFERENCE_ONLY_NO_FIELD_RECALL'});
 gapRegister(store,scope,{claimId:cg.id,searchLogIds:[log.id],boundary:{target:'METTL2A/B DALRD3',species:'human',model:'defined new context not supplied',intervention:'not established',measurement:'not established',cutoff:'2026-10-06',aliases:['METTL2A','METTL2B','DALRD3'],fields:['FIXTURE']},priorArtClaimIds:[prior.id],remainingUnknowns:['新背景的直接全文证据缺失','未运行完整领域检索'],proposedNovelty:'Known-complex regulation in a specific context; proposed only'});
 deliver('C-prior-art-and-missing','TARGET_DOSSIER',[prior,cg],prior.text+'\n\n'+cg.text+'\n\n应把“发现未知伙伴”收窄为“特定背景中的已知复合体调控”。缺少新背景全文时，仅限定这项候选延伸；不停止交付已有证据。未运行语义复核，不显示 EVIDENCE_REVIEWED。',[log.id]);
 writeFileSync(join(out,'results.json'),JSON.stringify({modelRequests:0,scientificQuality:'NOT_ESTABLISHED',cases:results},null,2)+'\n');console.log(JSON.stringify({examples:results.length,modelRequests:0,output:out}));
}finally{store.close();}
