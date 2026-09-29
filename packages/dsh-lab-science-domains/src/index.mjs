import {Service} from '@deepseek-ai/cordis';
import {Journal} from './journal.mjs';
import {checkDesign,catalog} from './design.mjs';
import {RemoteJobs} from './remote.mjs';
export const name='lab-science-domains';
export const inject=[];
export default class ScienceDomains extends Service{
 constructor(ctx,config){super(ctx,'scienceDomains');if(Object.keys(config).some(k=>k!=='stateRoot'))throw Error('DOMAIN_CONFIG_INVALID');this.journal=new Journal(config.stateRoot);this.remote=new RemoteJobs(this.journal);}
 async check(project,input){const result=checkDesign(input);return this.journal.transact(project,(_,append)=>append('DesignCheck',{input,result,catalog_version:catalog.version}));}
 async method(project,args){return this.journal.transact(project,async(rows,append)=>{
  const check=rows.find(r=>r.id===args.check_id&&r.type==='DesignCheck');
  if(!check||check.data.result.status!=='CHECKED_LIMITED')throw Error('DOMAIN_CHECK_NOT_ACCEPTABLE');
  const method=catalog.methods.find(m=>m.id===args.method_id&&m.domain===check.data.input.domain);if(!method)throw Error('DOMAIN_METHOD_DENIED');
  const previous=rows.filter(r=>r.type==='MethodRevision'&&r.data.method.id===args.method_id).at(-1);
  if((previous?.id??null)!==(args.previous_id??null))throw Error('DOMAIN_REVISION_CONFLICT');
  if(previous&&!args.reason)throw Error('DOMAIN_AMENDMENT_REASON_REQUIRED');
  return append('MethodRevision',{method,check_id:check.id,previous_id:previous?.id??null,reason:args.reason??'Initial bounded design method registration',parameters:check.data.input.parameters,intent:check.data.input.intent,amendment:Boolean(previous),preregistration:'NOT_ESTABLISHED',scientific_review:'NOT_ASSESSED',execution_permission:'NONE'});
 });}
}
