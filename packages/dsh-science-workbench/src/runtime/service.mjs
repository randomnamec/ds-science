import { randomUUID } from 'node:crypto';
import { RunJournal } from './journal.mjs';
import { ModelRoutes } from './models.mjs';
import { compilePrompt, captureValue } from './prompt.mjs';
import { RunLineage } from './lineage.mjs';

/** Registers the supported DSH waterfall instead of monkey-patching llm.stream. */
export class RuntimeTrace {
  constructor(service,config={}) {
    this.service=service;this.config=config;this.routes=new ModelRoutes(config);this.journal=new RunJournal(service.store);
    this.closed=false;
    this.lineage=new RunLineage(this);
  }
  scope(sessionId) {
    const host=this.service.ctx.sessions.get(sessionId);
    if(!host)return null;
    // Native preset changes are log-derived state; the creation header is immutable.
    const selected=this.service.ctx.sessionProjections?.stateOf(host,'agentPreset');
    const preset=selected===undefined?host.header?.agentPreset:selected;
    if(!/^science(?:-|$)/.test(preset??''))return null;
    return this.service.scope(sessionId);
  }
  install(ctx) {
    ctx.on('session/event',(session,event)=>{const scope=this.scope(session.id);if(scope&&!this.closed)this.observe(scope,event);});
    ctx.on('llm/stream',(options,next)=>this.stream(options,next));
    ctx.on('tools/pre-execute',(exec,next)=>{this.lineage.prepare(exec);return next();});
    ctx.on('tools/execute',(exec,next)=>this.lineage.execute(exec,next));
    ctx.on('tools/result',(exec,result)=>this.lineage.result(exec,result));
  }
  observe(scope,event){return this.service.store.transaction(()=>{
    const run=this.journal.observe(scope,event);if(run)this.lineage.observe(scope,run,event);return run;
  });}
  withRecord(scope,id,operation){return this.lineage.withRecord(scope,id,operation);}
  async *stream(options,next) {
    const scope=this.scope(options.sessionId);
    if(!scope||this.closed){yield* next();return;}
    const binding=this.lineage.current(scope);
    let run=binding?this.journal.get(scope,binding.runId):this.journal.nativeCurrent(scope),owned=false,requestId,finish,usage,settled=false;
    if(!run){run=this.journal.accept(scope,{requestKey:'model:'+randomUUID(),input:{provider:options.provider,model:options.model},origin:'model_call'});
      run=this.journal.transition(scope,run.id,'RUNNING');owned=true;}
    try {
      // An explicit native selection always wins. Defaults are used only when no selection exists.
      const route=this.routes.resolve({provider:options.provider,model:options.model});
      const manifest=compilePrompt(options,route,this.config.prompt);
      requestId=this.journal.prepareModel(scope,run,manifest,route);
      this.service.store.transaction(()=>this.lineage.model(scope,run.id,requestId));
      this.journal.finishModel(scope,requestId,'STREAMING');
      for await(const chunk of next()) {
        if(chunk.type==='block-end'&&chunk.block?.type==='tool-call'&&!this.closed)
          this.lineage.announce(scope,run.id,requestId,chunk.block);
        if(chunk.type==='usage')usage=captureValue(chunk.usage??chunk);
        if(chunk.type==='finish'&&!this.closed){
          finish=chunk.reason;
          const kind=finish?.kind;
          const status=kind==='aborted'?'CANCELLED':['stop','tool-calls','tool-call','tool_use'].includes(kind)?'COMPLETED':'FAILED';
          this.journal.finishModel(scope,requestId,status,{finishKind:kind??'MISSING_TERMINAL_FINISH',usage:usage??null,
            errorCode:finish?.error?.code??null,usageSource:usage?'provider_reported':null});
          if(owned)this.journal.transition(scope,run.id,status,{completionScope:'MODEL_CALL_ONLY; no scientific validation implied'});
          settled=true;
        }
        // Text, reasoning and partial tool JSON are forwarded unchanged, never executed here.
        yield chunk;
      }
      if(this.closed||settled)return;
      this.journal.finishModel(scope,requestId,'FAILED',{finishKind:'MISSING_TERMINAL_FINISH',usage:usage??null});
      if(owned)this.journal.transition(scope,run.id,'FAILED');
    } catch(error) {
      if(this.closed)throw error;
      if(requestId&&!settled)this.journal.finishModel(scope,requestId,options.signal?.aborted?'CANCELLED':'FAILED',{
        errorCode:String(error.code??'NATIVE_STREAM_ERROR').slice(0,200)});
      else this.journal.append(scope,run.id,settled?'model.consumer_error':'model.rejected',{errorCode:String(error.code??'PROMPT_INVALID').slice(0,200)});
      if(owned&&!settled)this.journal.transition(scope,run.id,options.signal?.aborted?'CANCELLED':'FAILED');
      throw error;
    } finally {
      // Generator return (consumer stops reading) must not leave a request running forever.
      if(!this.closed&&requestId&&['PREPARED','STREAMING'].includes(this.journal.request(scope,requestId).status)) {
        this.journal.finishModel(scope,requestId,'INTERRUPTED',{errorCode:'CONSUMER_CLOSED_STREAM'});
        if(owned&&['RUNNING','WAITING'].includes(this.journal.get(scope,run.id).status))this.journal.transition(scope,run.id,'INTERRUPTED');
      }
    }
  }
  summary(scope){return {schemaVersion:'science-runtime/2',...this.routes.snapshot(),runs:this.journal.list(scope,10),
    inspect:`/science/runtime?session=${encodeURIComponent(scope.session)}`,capture:'NATIVE_CANONICAL; not provider wire body'};}
  close(){
    if(this.closed)return;
    this.closed=true;
    this.lineage.close();
    this.journal.interrupt('TRACE_SERVICE_DISABLED; native stream remains owned by DSH');
  }
}
