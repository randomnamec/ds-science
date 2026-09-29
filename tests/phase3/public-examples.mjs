/** Real installed tool paths and public APIs. Fixed bounded public selection, no model. */
import {session,invoke,data,control,ready} from './client.mjs';
import {readFile,writeFile,mkdir} from 'node:fs/promises';import assert from 'node:assert/strict';
const root=new URL('../../',import.meta.url);const stamp=new Date().toISOString().replace(/[:.]/g,'-');const folder=new URL(`audit/phase3/public/${stamp}/`,root);await mkdir(folder,{recursive:true});const steps=[];await ready();
async function call(s,tool,args){if(tool==='science_search'&&args.refresh===undefined)args={...args,refresh:true};const began=new Date().toISOString();const raw=await invoke(s.session,tool,tool==='science_environment'?args:{project_id:s.project,...args});const result={tool,args,started_at:began,ended_at:new Date().toISOString(),raw};steps.push(result);await writeFile(new URL(String(steps.length).padStart(2,'0')+'-'+tool+'.json',folder),JSON.stringify(result,null,2));return data(raw);}
let output={},error;
try{
 const s=await session('A');output.A=s;const env=await call(s,'science_environment',{});assert.equal(env.research_policy.external_model_access,'DISABLED');
 const task=await call(s,'science_research_plan',{template:'brief',question:'人类 TP53 / p53：公共数据库注释、检索范围与证据限制是什么？',gene:'TP53',taxon:9606});output.taskA=task;
 const usearch=await call(s,'science_search',{task_id:task.id,provider:'uniprot',operation:'search',page_size:3});assert.equal(usearch.query.status,'OK');assert.equal(usearch.query.cache_hit,false);
 const entry=await call(s,'science_search',{task_id:task.id,provider:'uniprot',operation:'fetch',identifier:'P04637'});assert.equal(entry.query.status,'OK');output.uniprot=entry.source_versions[0];
 const entity=await call(s,'science_entity_resolve',{name:'TP53/p53',taxon:9606,selected_accession:'P04637',source_version_ids:entry.source_versions.map(x=>x.id)});assert.equal(entity.status,'RESOLVED');
 const psearch=await call(s,'science_search',{task_id:task.id,provider:'pubmed',operation:'search',page_size:3});assert.equal(psearch.query.status,'OK');assert.ok(psearch.query.returned_ids.length>0);
 const pfetch=await call(s,'science_search',{task_id:task.id,provider:'pubmed',operation:'fetch',identifier:psearch.query.returned_ids[0]});assert.equal(pfetch.query.status,'OK');output.pubmed=pfetch.source_versions[0];
 const mapping=await call(s,'science_search',{task_id:task.id,provider:'pmc',operation:'map',identifier:'PMC5210571'});assert.equal(mapping.query.status,'OK');output.mapping=mapping;
 const meta=await call(s,'science_search',{task_id:task.id,provider:'pmc',operation:'metadata',identifier:'PMC5210571'});assert.equal(meta.query.status,'OK');assert.equal(meta.source_versions[0].license.fulltext_allowed,true);
 const full=await call(s,'science_search',{task_id:task.id,provider:'pmc',operation:'fulltext',identifier:'PMC5210571',metadata_version_id:meta.source_versions[0].id});assert.equal(full.query.status,'OK');output.pmc=full.source_versions[0];
 const mapPmid=mapping.mappings[0]?.ids?.pmid;if(mapPmid){const related=await call(s,'science_search',{task_id:task.id,provider:'pubmed',operation:'fetch',identifier:mapPmid});assert.equal(related.query.status,'OK');output.related=related.source_versions[0];}
 const spans=[];for(const v of [output.uniprot,output.pubmed,output.pmc])spans.push(await call(s,'science_evidence_register',{source_version_id:v.id,block_index:0}));
 const claims=[];
 claims.push(await call(s,'science_claim_register',{task_id:task.id,category:'LITERATURE',claim_type:'metadata',scope:{taxon:9606,gene:'TP53'},text:'UniProt 将 P04637 登记为人类 p53 蛋白；数据库注释是公共知识条目，不等于本项目验证了其作用机制。',relations:[{evidence_id:spans[0].id,relation:'supports'}]}));
 claims.push(await call(s,'science_claim_register',{task_id:task.id,category:'INFERENCE',claim_type:'association',scope:{taxon:9606,gene:'TP53'},text:'当前 PubMed 查询只取得一小页题录和一个摘要片段；这些范围不足以评价 TP53 的全部研究证据。',relations:[{evidence_id:spans[1].id,relation:'limits'},{evidence_id:spans[2].id,relation:'limits'}]}));
 claims.push(await call(s,'science_claim_register',{task_id:task.id,category:'HYPOTHESIS',claim_type:'mechanism',scope:{taxon:9606,gene:'TP53'},text:'后续可研究不同实验条件下 TP53 相关结论是否一致；这是待研究问题，并非已证实的新机制。',validation_questions:['哪些研究有明确干预、对照、物种和相反结果？'],relations:[{evidence_id:spans[1].id,relation:'limits'}]}));
 for(const c of claims){const checked=await call(s,'science_claim_check',{claim_id:c.id});assert.equal(checked.verified,false);assert.equal(checked.semantic_support.status,'NEEDS_REVIEW');}
 const reviewer=await call(s,'science_reviewer',{claim_id:claims[0].id});assert.equal(reviewer.mode,'SCRIPTED_REVIEWER_PROTOCOL_ONLY');assert.equal(reviewer.semantic_support.status,'NOT_ASSESSED');output.reviewer=reviewer;
 output.reportA=await call(s,'science_research_report',{task_id:task.id});await writeFile(new URL('example-A.md',folder),output.reportA.markdown);
 const cached=await call(s,'science_search',{task_id:task.id,provider:'uniprot',operation:'fetch',identifier:'P04637',refresh:false});assert.equal(cached.query.cache_hit,true);assert.equal(cached.query.attempts.length,0);
 output.status='PASS';
}catch(e){error=e.stack;output.status='FAIL';process.exitCode=1;console.error(error);}
output.error=error;output.steps=steps.length;output.mode='REAL_INSTALLED_HOST_PUBLIC_APIS_SCRIPTED_AUTHOR_AND_REVIEWER';output.MODEL_LIVE_TEST='NOT_RUN';output.LLM_REVIEWER_LIVE='NOT_RUN';await writeFile(new URL('result.json',folder),JSON.stringify(output,null,2));console.log(folder.pathname,output.status);
