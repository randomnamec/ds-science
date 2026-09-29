/** Connect only to the private local executor started by the documented isolated launcher. */
import {Service} from '@deepseek-ai/cordis';
import {connect} from 'node:net';
import {createInterface} from 'node:readline';
import {randomUUID} from 'node:crypto';
import {isAbsolute} from 'node:path';
export const name='lab-science-executor';
export default class ScienceExecutor extends Service{
 static inject=['scienceProjects'];
 constructor(ctx,config){super(ctx,'scienceExecutor');this.config=config;this.pending=new Map();this.socket=null;this.starting=null;this.disposed=false;ctx.effect(()=>async()=>this.shutdown(),'science-executor owned broker shutdown');}
 async start(){if(this.disposed)throw Error('SCIENCE_EXECUTOR_DISPOSED');if(this.starting)return this.starting;this.starting=this.launch().catch(e=>{this.starting=null;throw e;});return this.starting;}
 async launch(){
  if(!isAbsolute(this.config.brokerSocket??''))throw Error('SCIENCE_ENVIRONMENT_NOT_CONFIGURED');
  const socket=connect(this.config.brokerSocket);this.socket=socket;const lines=createInterface({input:socket});let ready,failed;const started=new Promise((resolve,reject)=>{ready=resolve;failed=reject;});const timeout=setTimeout(()=>{socket.destroy();failed(Error('SCIENCE_BROKER_START_TIMEOUT'));},30000);
  lines.on('line',line=>{if(line.length>16*1024*1024){socket.destroy();return;}let value;try{value=JSON.parse(line);}catch{socket.destroy();failed(Error('SCIENCE_BROKER_PROTOCOL'));return;}if(value.event==='ready'){clearTimeout(timeout);ready();return;}const pending=this.pending.get(value.id);if(pending){this.pending.delete(value.id);pending.cleanup();value.ok?pending.resolve(value.value):pending.reject(Error(value.error));}});
  // readline re-emits input errors. Handle both surfaces so an absent executor
  // is reported by doctor instead of becoming a host-level uncaught exception.
  lines.on('error',e=>{clearTimeout(timeout);failed(e);});
  socket.on('error',e=>{clearTimeout(timeout);failed(e);});socket.on('close',()=>{clearTimeout(timeout);this.socket=null;this.starting=null;const error=Error('SCIENCE_BROKER_DISCONNECTED');failed(error);for(const p of this.pending.values()){p.cleanup();p.reject(error);}this.pending.clear();});await started;
 }
 async call(op,context,args,signal){signal?.throwIfAborted();await this.start();signal?.throwIfAborted();const id=randomUUID();return new Promise((resolve,reject)=>{const cancel=()=>this.socket?.write(JSON.stringify({op:'cancel',target:id})+'\n');this.pending.set(id,{resolve,reject,cleanup:()=>signal?.removeEventListener('abort',cancel)});signal?.addEventListener('abort',cancel,{once:true});this.socket.write(JSON.stringify({id,op,context:{...context,request_id:id},args})+'\n');});}
 async shutdown(){this.disposed=true;const socket=this.socket;if(!socket)return;socket.write(JSON.stringify({op:'shutdown'})+'\n');await new Promise(resolve=>{const timer=setTimeout(()=>{socket.destroy();resolve();},12000);socket.once('close',()=>{clearTimeout(timer);resolve();});});}
}
