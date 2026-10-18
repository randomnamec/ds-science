import { spawn } from 'node:child_process';
import { EventEmitter } from 'node:events';
import { readFileSync,realpathSync } from 'node:fs';
import { join } from 'node:path';
import { hash } from '../store.mjs';
import { fail } from '../store.mjs';
import { payloadHash } from '../workflow.mjs';
import { schemas,validate } from '../contracts.mjs';
import { absoluteHostPath, nativeEnvironment } from '../platform.mjs';

export const COLAB_UPSTREAM=Object.freeze({repository:'https://github.com/googlecolab/colab-mcp',commit:'b9ab3899e0f1fa493390b1fd6d54aa2e464ecdf1',version:'1.0.1',python_requires:'>=3.13',sourceVerification:'SOURCE_REVIEWED; BROWSER_RUNTIME_NOT_RUN'});
const upstreamLock=JSON.parse(readFileSync(new URL('./colab-upstream.lock.json',import.meta.url),'utf8'));
// Private client: none of the dynamically advertised tools are registered in
// the host's model tool namespace. MCP seconds -> milliseconds is explicit.
export class StdioMCP extends EventEmitter{
  constructor(config){super();this.config=config;this.pending=new Map();this.sequence=0;this.generation=0;}
  async connect(){
    if(this.child)return;
    if(this.config.commit!==COLAB_UPSTREAM.commit||!absoluteHostPath(this.config.installed_executable))fail('SCIENCE_COLAB_PINNED_LOCAL_INSTALLATION_REQUIRED');
    if(!absoluteHostPath(this.config.installed_source_root)||realpathSync(this.config.installed_source_root)!==this.config.installed_source_root)fail('SCIENCE_COLAB_INSTALLED_SOURCE_REQUIRED');
    for(const file of ['__init__.py','session.py','websocket_server.py'])if(hash(readFileSync(join(this.config.installed_source_root,file)))!==upstreamLock.files['src/colab_mcp/'+file])fail('SCIENCE_COLAB_INSTALLED_SOURCE_CHANGED');
    this.generation++;
    const child=spawn(this.config.installed_executable,this.config.args??[],{shell:false,env:{...nativeEnvironment(),...this.config.browser_env},windowsHide:true,stdio:['pipe','pipe','pipe']});
    this.child=child;let buffer='';child.stdout.setEncoding('utf8');
    child.stdout.on('data',chunk=>{
      buffer+=chunk;if(Buffer.byteLength(buffer)>4*1024*1024){child.kill();this.disconnect('MCP_OUTPUT_LIMIT');return;}
      while(buffer.includes('\n')){const i=buffer.indexOf('\n'),line=buffer.slice(0,i);buffer=buffer.slice(i+1);try{const msg=JSON.parse(line);if(msg.id!==undefined){const p=this.pending.get(msg.id);if(p){this.pending.delete(msg.id);clearTimeout(p.timer);msg.error?p.reject(new Error('SCIENCE_COLAB_MCP_ERROR')):p.resolve(msg.result);}}else if(msg.method==='notifications/tools/list_changed')this.emit('toolsChanged');}catch{this.disconnect('MCP_PROTOCOL_ERROR');}}
    });
    // Credentials and upstream stderr never enter a model response or Store.
    child.stderr.on('data',()=>{});child.stdin.on('error',()=>this.disconnect('MCP_DISCONNECTED'));child.on('error',()=>this.disconnect('MCP_DISCONNECTED'));child.on('close',()=>this.disconnect('MCP_DISCONNECTED'));
    await this.request('initialize',{protocolVersion:'2025-03-26',capabilities:{},clientInfo:{name:'DS Science controlled Colab bridge',version:'1'}});
    child.stdin.write(JSON.stringify({jsonrpc:'2.0',method:'notifications/initialized'})+'\n');
  }
  request(method,params){
    if(!this.child)fail('SCIENCE_COLAB_MCP_DISCONNECTED');
    const id=++this.sequence,timeoutMs=(this.config.rpc_timeout_seconds??30)*1000;
    return new Promise((resolve,reject)=>{const timer=setTimeout(()=>{this.pending.delete(id);reject(new Error('SCIENCE_COLAB_RPC_TIMEOUT_RESULT_UNKNOWN'));},timeoutMs);this.pending.set(id,{resolve,reject,timer});this.child.stdin.write(JSON.stringify({jsonrpc:'2.0',id,method,params})+'\n');});
  }
  disconnect(reason){this.child?.kill();this.child=null;for(const p of this.pending.values()){clearTimeout(p.timer);p.reject(new Error(reason));}this.pending.clear();this.generation++;this.emit('disconnected');}
  close(){this.disconnect('MCP_CLOSED');}
}

export class ColabBackend{
  constructor(config,client=new StdioMCP(config)){
    this.config=config;this.client=client;this.tools=new Map();this.binding=null;this.dirty=true;
    client.on('toolsChanged',()=>{this.dirty=true;this.binding=null;});client.on('disconnected',()=>{this.dirty=true;this.binding=null;});
  }
  async discover(){
    if(!this.config.local_bridge)fail('SCIENCE_COLAB_AUTHENTICATED_LOCAL_BRIDGE_REQUIRED');
    await this.client.connect();let cursor,tools=[],pages=0;
    do{const result=await this.client.request('tools/list',cursor?{cursor}:{});tools.push(...(result.tools??[]));cursor=result.nextCursor;if(++pages>10||tools.length>200)fail('SCIENCE_COLAB_TOOL_LIST_LIMIT');}while(cursor);
    this.tools=new Map(tools.map(t=>[t.name,{name:t.name,schemaHash:payloadHash(t.inputSchema),inputSchema:t.inputSchema}]));this.dirty=false;
    return {tools:[...this.tools.values()].map(({name,schemaHash})=>({name,schemaHash})),generation:this.client.generation,unknownTools:tools.filter(t=>!Object.values(this.config.reviewed_tools??{}).some(p=>p.name===t.name)).map(t=>t.name)};
  }
  async callPurpose(purpose,args){
    if(this.dirty)await this.discover();
    const approved=this.config.reviewed_tools?.[purpose],actual=approved&&this.tools.get(approved.name);
    if(!approved||!actual||actual.schemaHash!==approved.schema_hash)fail('SCIENCE_COLAB_TOOL_UNREVIEWED_OR_SCHEMA_CHANGED:'+purpose);
    validate(actual.inputSchema,args);
    const result=await this.client.request('tools/call',{name:approved.name,arguments:args});
    if(result.isError)fail('SCIENCE_COLAB_UPSTREAM_TOOL_FAILED');
    if(!result.structuredContent)fail('SCIENCE_COLAB_STRUCTURED_EVIDENCE_REQUIRED');
    return result.structuredContent;
  }
  async connectBrowser(){
    if(this.dirty)await this.discover();
    const manifest=this.config.reviewed_tools?.connect;
    if(manifest?.name!=='open_colab_browser_connection')fail('SCIENCE_COLAB_OFFICIAL_CONNECT_TOOL_REQUIRED');
    // Only invoked by the authenticated user connect action, never probe.
    return this.callPurpose('connect',{});
  }
  async probe(){const inventory=await this.discover();return {capabilities:{enforcement:Object.fromEntries(['filesystem','network','process_tree','wall_time','cpu','memory','gpu','disk','cost','monitoring'].map(k=>[k,false])),python:'NOT_RUN',r:'NOT_RUN',resume:false},upstream:COLAB_UPSTREAM,inventory,status:'DYNAMIC_TOOL_DISCOVERY_ONLY; configuration booleans cannot attest hard enforcement'};}
  async environment(language,packages){await this.identity();const result=await this.callPurpose('environment',{language,packages,binding:this.binding});validate(schemas['compute-environment'],result);return result;}
  validatePlan(spec){
    if(spec.language!=='python')fail('UNSUPPORTED: COLAB_R_NOT_LIVE_VERIFIED');
    for(const p of ['identity','submit','status','logs','cancel','collect','reconcile'])if(!this.config.reviewed_tools?.[p])fail('POLICY_ENFORCEMENT_UNAVAILABLE: Colab '+p);
    fail('POLICY_ENFORCEMENT_UNAVAILABLE: Colab live monitoring/termination and hard resource enforcement not verified; configuration flags cannot enable execution');
  }
  async identity(){
    const value=await this.callPurpose('identity',{}),expected=this.config.binding;
    for(const k of ['project','notebook_id','runtime_id'])if(!expected?.[k]||expected[k]!==value[k])fail('SCIENCE_COLAB_SESSION_OWNERSHIP_CHANGED');
    if(value.sensitive_mounts!==false)fail('SCIENCE_COLAB_RUNTIME_MOUNTS_UNVERIFIED');
    this.binding={...expected,generation:this.client.generation};return this.binding;
  }
  async submit(spec,permit){this.validatePlan(spec);await this.identity();if(spec.project!==this.binding.project)fail('SCIENCE_COLAB_PROJECT_MISMATCH');return this.callPurpose('submit',{spec,permit,binding:this.binding});}
  async bound(job,purpose){
    await this.identity();if(job.binding&&payloadHash(job.binding)!==payloadHash(this.binding))fail('BACKEND_TERMINATED: Colab runtime changed');
    return this.callPurpose(purpose,{job_id:job.id,remote_id:job.remote_id,spec_hash:job.spec_hash,binding:this.binding});
  }
  async getStatus(jobs){const result={jobs:{}};for(const j of jobs)result.jobs[j.id]=await this.bound(j,'status');return result;}
  readLogs(job){return this.bound(job,'logs');}
  cancel(job){return this.bound(job,'cancel');}
  collectArtifacts(job){return this.bound(job,'collect');}
  reconcile(job){return this.bound(job,'reconcile');}
  resume(){return {status:'UNSUPPORTED',reason:'Runtime recovery requires separately verified checkpoints and a new plan; no automatic reconnect/replay'};}
  close(){this.client.close();}
}
