/** Bounded research operations over the existing native tools and session services. */
import {HarnessError} from '@deepseek-ai/dsh-llm';
export const name='lab-science-research-tools';
export const inject=['tools','scienceProjects','scienceExecutor','scienceReviewer','sessions','fs'];
const str=(maxLength=1024)=>({type:'string',minLength:1,maxLength});
const s=str(),integer=(maximum=2147483647)=>({type:'integer',minimum:0,maximum});
const en=(...values)=>({type:'string',enum:values});
const list=(items,maxItems=20)=>({type:'array',items,maxItems});
const obj=(properties,required=[])=>({type:'object',properties,required,additionalProperties:false});
const scope=obj({taxon:integer(),gene:s,disease:s,condition:s});
export const contracts={
 science_research_plan:['plan',{template:en('entity','brief','counterevidence','synthetic-report','next-steps'),question:str(1000),gene:en('TP53','BRCA1','MAPK1'),taxon:integer(),disease:s,hypotheses:list(s),previous_task_id:s,reason:s},['template','question']],
 science_search:['query',{task_id:s,provider:en('pubmed','pmc','uniprot'),operation:en('search','fetch','map','metadata','fulltext'),gene:en('TP53','BRCA1','MAPK1'),taxon:integer(),identifier:s,identifiers:list(s),page_size:{type:'integer',minimum:1,maximum:20},page:integer(2),refresh:{type:'boolean'},metadata_version_id:s,continuation_id:s},['task_id','provider','operation']],
 science_entity_resolve:['entity',{name:s,source_version_ids:list(s),taxon:integer(),selected_accession:s,selected_source_version_id:s},['name','source_version_ids']],
 science_evidence_register:['evidence',{task_id:s,source_version_id:s,block_index:integer(10000),start:integer(200000),end:integer(200000),run_id:s},[]],
 science_claim_register:['claim',{task_id:s,text:str(2000),category:en('OBSERVED','COMPUTED','LITERATURE','INFERENCE','HYPOTHESIS','USER_SUPPLIED'),claim_type:en('metadata','mechanism','association','causation','numeric'),scope,relations:list(obj({evidence_id:s,relation:en('supports','contradicts','background','limits')},['evidence_id','relation'])),expected_numeric:obj({value:{type:'number'},unit:s,denominator:integer()},['value','unit']),validation_questions:list(s),previous_claim_id:s},['task_id','text','category']],
 science_claim_check:['review',{claim_id:s},['claim_id']],
 science_reviewer:['reviewer',{claim_id:s},['claim_id']],
 science_research_report:['report',{task_id:s,source_version_ids:list(s,30),run_ids:list(s,4)},['task_id']],
 science_research_history:['history',{record_id:s},[]],
};
const descriptions={
 "science_research_plan": "Register a bounded research task and return its task id. The template is a checklist, not an executing planner; the model chooses tools. Explicit taxon 9606 (human) or 10090 (mouse) is needed for literature. gene is TP53, BRCA1 or MAPK1. No automatic searches.",
 "science_search": "Acquire bounded public source records. Requires exact ResearchTask id. uniprot search/fetch returns annotations and source_versions with blocks; pubmed search returns IDs, fetch uses identifiers array; PMC metadata uses identifier. Use refresh:true for a new live acquisition, else cache is labelled. No free-text query parameter. Fulltext requires licensed metadata_version_id; do not assume abstract/annotation is a paper experiment. Return query status, source versions, original block locators, quota.",
 "science_entity_resolve": "Disambiguate protein annotation sources by name and taxon, with exact source_version_ids. A gene is not a unique protein or isoform.",
 "science_evidence_register": "Register an original evidence span from exactly one source_version_id (block_index/start/end in returned source blocks) OR one succeeded run_id (actual summary table). Use task_id of the current research task. Returns EvidenceSpan id and raw locator, not semantic proof.",
 "science_claim_register": "Persist an immutable ClaimRevision. Requires task_id, text and category. relations use actual EvidenceSpan ids plus supports/contradicts/background/limits. Synthetic findings use COMPUTED and cannot support real biological mechanisms. To revise, set previous_claim_id; old record remains. HYPOTHESIS also requires validation_questions. An unsupported USER_SUPPLIED draft can be registered as explicitly disputed, not verified.",
 "science_claim_check": "Deterministic citation and numeric consistency checks for a registered claim_id. Does not infer scientific semantic support.",
 "science_reviewer": "Independent read-only model Reviewer on a registered claim_id. Reads linked original evidence, and for computation actual code, table, receipt and successful reproduction. Empty evidence or missing reproduction refuses before model admission. Uses same approved provider/budget, fresh context, no tools or author history. Returns a persisted ReviewRecord and suggested revision; author must register its own new ClaimRevision.",
 "science_research_report": "Persist a Chinese ReportVersion for task_id, with source_version_ids and actual run_ids selected for inclusion. Public evidence and synthetic calculations are separate. Includes claim/review identities, limitations and provenance. Does not execute new computation.",
 "science_research_history": "Read-only persisted record lookup. With record_id returns the exact record (report includes markdown); without returns a bounded recent index, so use ids returned by this task. No network, model or compute is triggered."
};
export function valid(v,s){if(s.enum&&!s.enum.includes(v))return false;switch(s.type){case 'string':return typeof v==='string'&&v.length>=(s.minLength??0)&&v.length<=(s.maxLength??1024);case 'integer':return Number.isSafeInteger(v)&&v>=s.minimum&&v<=s.maximum;case 'number':return typeof v==='number'&&Number.isFinite(v);case 'boolean':return typeof v==='boolean';case 'array':return Array.isArray(v)&&v.length<=s.maxItems&&v.every(x=>valid(x,s.items));case 'object':return v!==null&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).every(k=>s.properties[k]&&valid(v[k],s.properties[k]))&&s.required.every(k=>v[k]!==undefined);default:return false;}}
export function apply(ctx){for(const [name,[op,props,required]] of Object.entries(contracts)){
 const schema=obj({project_id:s,...props},['project_id',...required]);
 ctx.tools.register({name,description:descriptions[name]+' PUBLIC_KNOWLEDGE + SYNTHETIC_DEV_ONLY; no arbitrary code, private data or permission changes.',parameters:schema,timeoutMs:120000,output:{schema:obj({schema_version:{type:'string',const:'3.0'},status:{type:'string',const:'ok'},data:{type:'object'}},['schema_version','status','data']),render:(_,value)=>[{type:'text',text:JSON.stringify(value,null,2)}],presentationMeta:(_,value)=>({kind:'dsh-lab-science',version:'3.0',tool:name,result:value})},async execute(args,exec){
 if(!valid(args,schema))throw new HarnessError('SCIENCE_INVALID_ARGUMENT','SCIENCE_INVALID_ARGUMENT');
 const p=await ctx.scienceProjects.bound(exec.agent.id);if(!p||p.id!==args.project_id)throw new HarnessError('SCIENCE_PROJECT_MISMATCH','SCIENCE_PROJECT_MISMATCH');
 const cwd=ctx.sessions.get(exec.agent.id)?.header?.cwd;if(!cwd||(await ctx.fs.resolve(cwd)).targetKey!==(await ctx.fs.resolve(p.root)).targetKey)throw new HarnessError('SCIENCE_WORKSPACE_MISMATCH','SCIENCE_WORKSPACE_MISMATCH');
 const c={project_id:p.id,agent_scope:exec.agent.id,project_root:p.root,tool_call_id:exec.callId,model_origin:ctx.get('scienceModel')?.mode==='OFFICIAL'&&ctx.get('scienceModel')?.sessions.has(String(exec.agent.id))?'LIVE_DEEPSEEK':'SCRIPTED_AUTHOR_NOT_MODEL_LIVE'};
 try{const data=op==='reviewer'?await ctx.scienceReviewer.review(c,args,exec.signal):await ctx.scienceExecutor.call('research_'+op,c,args,exec.signal);return {schema_version:'3.0',status:'ok',data};}catch(e){throw new HarnessError('SCIENCE_RESEARCH_ERROR',String(e.message).slice(0,1024));}
 }});
}}
