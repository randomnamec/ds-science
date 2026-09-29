import {HarnessError} from '@deepseek-ai/dsh-llm';
import {catalog,VERSION,id,text,obj,en,designSchema,valid} from './design.mjs';
import {remoteSpec} from './remote.mjs';
export const name='lab-science-domain-tools';
export const inject=['tools','scienceProjects','scienceDomains','sessions','fs'];
const schemas={
 science_domain_catalog:obj({project_id:id}),
 science_design_check:obj({project_id:id,design:designSchema}),
 science_method_record:obj({project_id:id,method_id:en(...catalog.methods.map(m=>m.id)),check_id:id,previous_id:id,reason:text},['project_id','method_id','check_id']),
 science_domain_history:obj({project_id:id,record_id:id},['project_id']),
 science_remote_job:obj({project_id:id,action:en('submit','status','cancel','reconcile'),request_key:id,method_id:en(...catalog.methods.map(m=>m.id)),resources:obj(remoteSpec)},['project_id','action','request_key'])
};
const descriptions={science_domain_catalog:'List optional oncology, single-cell and transcriptomics bounded design methods. These audit synthetic metadata; they do not execute domain analysis.',science_design_check:'Check explicit SYNTHETIC metadata for replication, missing groups/units, batch confounding and declared parameters. Saves all rows and findings. Does not infer missing fields, delete samples or choose thresholds.',science_method_record:'Register an immutable method revision from a CHECKED_LIMITED DesignCheck. Changes require previous_id and reason. This is not preregistration, scientific approval or permission to execute code.',science_domain_history:'Read immutable design/method/job history. Never executes, contacts a model, or polls a remote service.',science_remote_job:'Remote job interface is BLOCKED: no approved SSH/Slurm host, resource budget or live transport. Local protocol fixture evidence cannot enable a remote job.'};
export function apply(ctx){for(const [name,schema]of Object.entries(schemas))ctx.tools.register({name,parameters:schema,description:descriptions[name]+' SYNTHETIC_DEV_ONLY.',output:{schema:obj({schema_version:{type:'string',const:'4.0'},status:en('ok'),data:{type:'object'}}),render:(_,value)=>[{type:'text',text:JSON.stringify(value,null,2)}],presentationMeta:(_,value)=>({kind:'dsh-lab-science-domain',version:VERSION,tool:name,result:value})},async execute(args,exec){
  if(!valid(args,schema))throw new HarnessError('DOMAIN_INVALID_ARGUMENT','DOMAIN_INVALID_ARGUMENT');
  const p=await ctx.scienceProjects.bound(exec.agent.id);if(!p||p.id!==args.project_id)throw new HarnessError('DOMAIN_PROJECT_MISMATCH','DOMAIN_PROJECT_MISMATCH');
  const cwd=ctx.sessions.get(exec.agent.id)?.header?.cwd;if(!cwd||(await ctx.fs.resolve(cwd)).targetKey!==(await ctx.fs.resolve(p.root)).targetKey)throw new HarnessError('DOMAIN_WORKSPACE_MISMATCH','DOMAIN_WORKSPACE_MISMATCH');
  exec.signal?.throwIfAborted();let data;
  try{
   if(name==='science_domain_catalog')data=catalog;
   if(name==='science_design_check')data=await ctx.scienceDomains.check(p.id,args.design);
   if(name==='science_method_record')data=await ctx.scienceDomains.method(p.id,args);
   if(name==='science_domain_history'){const rows=await ctx.scienceDomains.journal.all(p.id);data=args.record_id?rows.find(r=>r.id===args.record_id):{records:rows.slice(-100).map(r=>({id:r.id,type:r.type,sequence:r.sequence,created_at:r.created_at,method_id:r.data.method?.id??null,status:r.data.result?.status??r.data.state??'RECORDED'})),truncated:rows.length>100};if(!data)throw Error('DOMAIN_RECORD_NOT_FOUND');}
   if(name==='science_remote_job'){if(args.action==='submit'&&(!args.method_id||!args.resources))throw Error('DOMAIN_INVALID_ARGUMENT');data=await ctx.scienceDomains.remote.act(p.id,args);}
   return {schema_version:'4.0',status:'ok',data};
  }catch(e){const code=/^(?:DOMAIN|REMOTE)_[A-Z0-9_]+$/.test(e.message??'')?e.message:'DOMAIN_OPERATION_FAILED';throw new HarnessError(code,code);}
 }});}
