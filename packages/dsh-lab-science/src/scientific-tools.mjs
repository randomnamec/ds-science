/** Phase2 tool schemas expose registered IDs and reviewed code catalog entries, never arbitrary code. */
import {HarnessError} from '@deepseek-ai/dsh-llm';
import {readFileSync} from 'node:fs';
export const name='lab-science-execution-tools';
export const inject=['tools','scienceProjects','scienceExecutor','sessions','fs'];
const s={type:'string',minLength:1,maxLength:1024};
const language={type:'string',enum:['python','r']};
const reviewedCatalog=JSON.parse(readFileSync(new URL('../examples/catalog.json',import.meta.url),'utf8'));
const reviewedCode={type:'string',enum:[...new Set(Object.values(reviewedCatalog).map(x=>x.name))],description:'Reviewed code catalog key, such as analysis. This is not an AnalysisRecipe ID or a CodeSnapshot ID.'};
const snapshotRef={...s,description:'ID of an existing DatasetSnapshot belonging to this project. Await its returned ID; placeholders are invalid.'};
const recipeRef={...s,description:'ID of an existing AnalysisRecipe belonging to this project. Pass the registered ID unchanged; it is not a code_id.'};
const safeErrors={
 SCIENCE_CODE_NOT_REVIEWED:'field=code_id; expected=reviewed catalog key for the selected language, such as analysis. An existing AnalysisRecipe ID belongs in science_execute.recipe_id; do not re-register it.',
 SCIENCE_RECORD_NOT_FOUND:'expected=an existing record of the required type in this project. Read its returned ID; do not use placeholders or infer the latest record.',
 SCIENCE_REVISION_CONFLICT:'field=revision; expected=current project revision. Read current project state before modifying it.',
 SCIENCE_REVIEWED_CODE_CHANGED:'Reviewed code integrity check failed; stop execution.',
 SCIENCE_PARAMETERS_DENIED:'field=parameters; expected=reviewed bounded parameters only.',
 SCIENCE_REQUEST_KEY_CONFLICT:'field=request_key; already bound to another recipe; do not reuse it for a different operation.',
};
function executorError(error,op){
 const code=Object.hasOwn(safeErrors,error?.message)?error.message:'SCIENCE_EXECUTOR_ERROR';
 const field=code==='SCIENCE_RECORD_NOT_FOUND'?(op==='recipe'?'snapshot_id':op==='execute'?'recipe_id':'record_id'):null;
 const message=code+(field?'; field='+field:'')+(safeErrors[code]?'; '+safeErrors[code]:'');
 return new HarnessError(message,code);
}
const contracts={
 science_snapshot_register:{op:'snapshot',description:'Copy one authorized synthetic input into a checked immutable byte snapshot.',properties:{project_id:s,relative_path:s,revision:{type:'integer',minimum:0}},required:['project_id','relative_path']},
 science_recipe_register:{op:'recipe',description:'Register a NEW recipe from an existing DatasetSnapshot and a reviewed code catalog key (for example code_id=analysis). If an AnalysisRecipe is already registered, pass its ID to science_execute.recipe_id directly. Never use a recipe ID as code_id or a placeholder as snapshot_id. Arbitrary code is forbidden.',properties:{project_id:s,snapshot_id:snapshotRef,language,code_id:reviewedCode,parameters:{type:'object',properties:{seed:{type:'integer',minimum:0,maximum:4294967295},scale:{type:'number',minimum:-100,maximum:100},probe_path:s},additionalProperties:false},revision:{type:'integer',minimum:0}},required:['project_id','snapshot_id','language','code_id']},
 science_kernel:{op:'kernel',description:'Start, inspect, interrupt or shut down the real scope-bound Python or R persistent kernel.',properties:{project_id:s,language,action:{type:'string',enum:['start','status','interrupt','shutdown']}},required:['project_id','language','action']},
 science_execute:{op:'execute',description:'Execute an EXISTING AnalysisRecipe by recipe_id in the real persistent kernel, which is started as needed. No recipe re-registration or separate kernel-start call is required. Returns executor facts; failed/cancelled/timeout are not scientific success.',properties:{project_id:s,recipe_id:recipeRef,request_key:s,fresh:{type:'boolean'},timeout_s:{type:'number',exclusiveMinimum:0,maximum:120}},required:['project_id','recipe_id','request_key']},
 science_check:{op:'check',description:'Check registered artifacts against the frozen synthetic numeric oracle and decoded PNG structure. This is not scientific peer review.',properties:{project_id:s,run_id:s},required:['project_id','run_id']},
 science_reproduce:{op:'reproduce',description:'Run the registered recipe in a genuinely fresh kernel and working directory, then record deterministic comparisons.',properties:{project_id:s,run_id:s,request_key:s},required:['project_id','run_id','request_key']},
 science_project_resume:{op:'resume',description:'Read persisted project facts after restart. Never executes code or restores arbitrary kernel memory.',properties:{project_id:s},required:['project_id']},
 science_record:{op:'record',description:'Read one persisted record by registered ID; never execute code.',properties:{project_id:s,record_id:s},required:['project_id','record_id']},
 science_report:{op:'report',description:'Create a deterministic Chinese synthetic report citing actual execution, artifact, check and reproduction IDs. No model or scientific peer review.',properties:{project_id:s,run_id:s},required:['project_id','run_id']},
 science_environment:{op:'doctor',description:'Report actual isolated Python/R environment observations and limits without network or automatic installation.',properties:{},required:[]},
};
function valid(value,schema){if(schema.enum&&!schema.enum.includes(value))return false;if(schema.type==='string')return typeof value==='string'&&value.length>0&&value.length<=1024;if(schema.type==='integer')return Number.isSafeInteger(value)&&(schema.minimum===undefined||value>=schema.minimum)&&(schema.maximum===undefined||value<=schema.maximum);if(schema.type==='number')return Number.isFinite(value)&&(schema.minimum===undefined||value>=schema.minimum)&&(schema.maximum===undefined||value<=schema.maximum)&&(schema.exclusiveMinimum===undefined||value>schema.exclusiveMinimum);if(schema.type==='boolean')return typeof value==='boolean';if(schema.type==='object')return value&&typeof value==='object'&&!Array.isArray(value)&&Object.keys(value).every(k=>schema.properties[k]&&valid(value[k],schema.properties[k]));return false;}
function publicValue(value){
 const v=structuredClone(value);
 if(v.run_id&&v.agent_scope)v.view_url="/science-view?session_id="+encodeURIComponent(v.agent_scope)+"&run_id="+encodeURIComponent(v.run_id);
 if(v.logs){let remaining=4096;v.logs=v.logs.map(x=>{const text=x.text.slice(0,remaining);remaining-=text.length;return {...x,text};});v.log_preview_truncated=JSON.stringify(value.logs).length>JSON.stringify(v.logs).length;}
 if(v.environment?.packages){v.environment.package_count=v.environment.packages.length;v.environment.packages=v.environment.packages.map(x=>({name:x.name,version:x.version}));}
 if(v.facts)v.facts=v.facts.slice(-25).map(x=>({id:x.id,kind:x.kind,status:x.status,run_id:x.run_id,recipe_id:x.recipe_id}));
 if(v.runs)v.runs=v.runs.slice(-10).map(x=>({run_id:x.run_id,language:x.language,request_status:x.request_status,recipe_id:x.recipe_id,kernel_generation:x.kernel_generation,artifact_commit:x.artifact_commit}));
 if(v.packages){v.package_count=v.packages.length;v.packages=v.packages.map(x=>({name:x.name,version:x.version}));}
 return JSON.parse(JSON.stringify(v));
}
export function apply(ctx){for(const [name,c] of Object.entries(contracts))ctx.tools.register({name,description:c.description,parameters:{type:'object',properties:c.properties,required:c.required,additionalProperties:false},timeoutMs:300000,output:{schema:{type:'object',required:['schema_version','status','data'],properties:{schema_version:{type:'string',const:'2.0'},status:{type:'string',const:'ok'},data:{type:'object'}}},render:(_args,value)=>[{type:'text',text:JSON.stringify(value,null,2)}],presentationMeta:(_args,value)=>({kind:'dsh-lab-science',version:'2.0',tool:name,result:value})},async execute(args,exec){
 if(c.op==='recipe'&&typeof args?.code_id==='string'&&typeof args?.language==='string'&&!Object.hasOwn(reviewedCatalog,args.language+':'+args.code_id))throw executorError(new Error('SCIENCE_CODE_NOT_REVIEWED'),c.op);
 if(!args||typeof args!=='object'||Array.isArray(args)||Object.keys(args).some(k=>!c.properties[k]||!valid(args[k],c.properties[k]))||c.required.some(k=>args[k]===undefined))throw new HarnessError('SCIENCE_INVALID_ARGUMENT','SCIENCE_INVALID_ARGUMENT');
 let project,context={};if(c.op!=='doctor'){
  project=await ctx.scienceProjects.bound(exec.agent.id);if(!project||project.id!==args.project_id)throw new HarnessError('SCIENCE_PROJECT_MISMATCH','SCIENCE_PROJECT_MISMATCH');
  const cwd=ctx.sessions.get(exec.agent.id)?.header?.cwd;if(typeof cwd!=='string'||(await ctx.fs.resolve(cwd)).targetKey!==(await ctx.fs.resolve(project.root)).targetKey)throw new HarnessError('SCIENCE_WORKSPACE_MISMATCH','SCIENCE_WORKSPACE_MISMATCH');
  context={project_id:project.id,agent_scope:exec.agent.id,project_root:project.root,tool_call_id:exec.callId};
 }
 try{const value=await ctx.scienceExecutor.call(c.op,context,args,exec.signal);return {schema_version:'2.0',status:'ok',data:publicValue(value)};}catch(e){throw executorError(e,c.op);}
}});}
