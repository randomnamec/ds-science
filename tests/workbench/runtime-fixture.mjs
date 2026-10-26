import { RuntimeTrace } from '../../packages/dsh-science-workbench/src/runtime/service.mjs';

export function traced(store,scope={project:'p',session:'s'},service={}) {
  const listeners=new Map(),ctx={sessions:{get:id=>['s','other'].includes(id)?{header:{agentPreset:'science',cwd:store.root}}:undefined},
    on:(name,callback)=>listeners.set(name,callback)};
  service.store=store;service.ctx=ctx;service.scope=session=>({...scope,session});
  const runtime=new RuntimeTrace(service);service.runtime=runtime;runtime.install(ctx);
  return {store,scope,service,runtime,listeners};
}
export const execution=(name,argumentsValue={},extra={})=>({token:Symbol('owned-native-token'),agent:{id:'s'},
  callId:'call-'+name,name,arguments:argumentsValue,signal:new AbortController().signal,...extra});
export async function dispatch(f,exec,body,{finalResult}={}) {
  await f.listeners.get('tools/pre-execute')(exec,async()=>({kind:'allow'}));
  let result;
  try{result=await f.listeners.get('tools/execute')(exec,async()=>({content:[],isError:false,value:await body()}));}
  catch(error){result={content:[],isError:true,error:{info:{code:error.code??error.message??'OWNED_FAILURE'}}};}
  f.listeners.get('tools/result')(exec,finalResult??result);return result;
}
