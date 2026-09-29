/** TEST ONLY: deterministic provider and observation/control surface over the real DSH host. */
import { LlmAdapter } from '@deepseek-ai/dsh-llm';
import { randomUUID } from 'node:crypto';
import { appendFileSync } from 'node:fs';
import { privacyProbes } from './privacy-probes.mjs';

export const name = 'phase3-test-driver';
export const inject = ['llm', 'webServer', 'connection', 'sessionController', 'workspaceController', 'agents', 'sessions', 'tools', 'agentPresets', 'pluginManager'];
const PROVIDER = 'phase3-scripted';
const MODEL = 'scripted-no-model';
const textOf = message => (message?.content ?? []).filter(x => x.type === 'text').map(x => x.text).join('\n');

class ScriptedAdapter extends LlmAdapter {
  providerInfo() { return { id: PROVIDER, name: 'TEST ONLY · Scripted provider · no external model' }; }
  async listModels() { return [{ provider: PROVIDER, id: MODEL, name: 'Scripted fixture (NOT DeepSeek tested)' }]; }
  async resolveModel() { return { provider: PROVIDER, id: MODEL, name: 'Scripted fixture' }; }
  async *stream(options) {
    options.signal?.throwIfAborted();
    if(options.system?.startsWith('P3_REVIEW_PROTOCOL_ONLY')){
      const prepared=JSON.parse(textOf(options.messages[0]));const text=JSON.stringify({assessment:'INSUFFICIENT',evidence_ids:prepared.bundle.evidence.map(x=>x.span.id),limitations:['SCRIPTED_REVIEWER_PROTOCOL_ONLY; semantic judgment NOT_ASSESSED'],suggested_revision:'Require separately authorized semantic review.'});
      appendFileSync(process.env.PHASE3_REQUEST_LOG,JSON.stringify({at:new Date().toISOString(),mode:'SCRIPTED_REVIEWER_PROTOCOL_ONLY',provider:options.provider,model:options.model,input_manifest_sha256:prepared.input_manifest_sha256,author_context_inherited:false,tools:options.tools})+'\n');
      yield {type:'block-start',index:0,blockType:'text'};yield {type:'text-delta',index:0,text};yield {type:'block-end',index:0,block:{type:'text',text}};yield {type:'finish',reason:{kind:'stop'}};return;
    }
    const last = options.messages.at(-1);
    appendFileSync(process.env.PHASE3_REQUEST_LOG, JSON.stringify({ at: new Date().toISOString(), test_mode: 'REAL_HOST_SCRIPTED_PROVIDER', tools: options.tools, provider: options.provider, model: options.model, received_last_tool_message:last?.role==='tool'?last:null })+'\n');
    if (last?.role === 'tool') {
      const text = 'SCRIPTED_PROVIDER_DONE — real host tool settled; MODEL_LIVE_TEST: NOT_RUN';
      yield { type: 'block-start', index: 0, blockType: 'text' };
      yield { type: 'text-delta', index: 0, text };
      yield { type: 'block-end', index: 0, block: { type: 'text', text } };
      yield { type: 'finish', reason: { kind: 'stop' } };
      return;
    }
    const user = [...options.messages].reverse().find(x => x.role === 'user' && textOf(x).includes('P3_CALL '));
    const text = textOf(user);
    const marker = text.indexOf('P3_CALL ');
    if (marker < 0) throw new Error('SCRIPTED_PROVIDER_REQUIRES_P3_CALL');
    const task = JSON.parse(text.slice(marker + 8));
    if (!task.tool.startsWith('science_')) throw new Error('SCRIPTED_TOOL_DENIED');
    const id = `p3-${randomUUID()}`;
    const args = JSON.stringify(task.args);
    yield { type: 'block-start', index: 0, blockType: 'tool-call' };
    yield { type: 'tool-call-delta', index: 0, id, name: task.tool, argumentsDelta: args };
    yield { type: 'block-end', index: 0, block: { type: 'tool-call', id, name: task.tool, arguments: args } };
    yield { type: 'finish', reason: { kind: 'tool-calls' } };
  }
}

export function apply(ctx) {
  ctx.llm.registerAdapter([PROVIDER], new ScriptedAdapter());
  const calls = [];
  const nativeControllers=new Map();
  const events = [];
  ctx.on('session/event', (session, event) => {
    const record = { session: session.id, event };
    events.push(record);
    appendFileSync(process.env.PHASE3_EVENT_LOG, JSON.stringify(record)+'\n');
  });
  ctx.on('tools/result', (exec, result) => { calls.push({ callId: exec.callId, name: exec.name, result }); });
  ctx.tools.guard(exec => exec.name.startsWith('science_') ? undefined : 'PHASE3_NONSCIENCE_EXECUTION_DENIED');
  ctx.effect(() => () => { appendFileSync(process.env.PHASE3_EVENT_LOG, JSON.stringify({ lifecycle: 'TEST_DRIVER_DISPOSED' })+'\n'); });
  ctx.webServer.register({ kind: 'exact', path: '/phase3-control', async handler(req, res) {
    try {
      if (req.headers['x-phase3-test'] !== 'synthetic-local-only') { res.writeHead(403).end(); return; }
      const chunks=[];let size=0;
      for await (const chunk of req) { size+=chunk.length;if(size>128000)throw new Error('TOO_LARGE');chunks.push(chunk); }
      const body=new TextDecoder('utf-8',{fatal:true}).decode(Buffer.concat(chunks));
      const input = body ? JSON.parse(body) : { op: 'snapshot' };
      let value;
      const agent = input.sessionId ? ctx.agents.get(input.sessionId) : undefined;
      switch (input.op) {
        case 'model-prompt': {
          const model=ctx.get('scienceModel');if(!model?.enabled)throw Error('MODEL_ACCESS_DISABLED');
          model.authorize(input.sessionId,input.caseId,input.role??'author',input.regression);
          await ctx.sessionController.selectModel({sessionId:input.sessionId,provider:'deepseek',model:'deepseek-flash',reasoningEffort:'off'});
          value=await ctx.sessionController.prompt({sessionId:input.sessionId,requestId:randomUUID(),mode:'queue',content:[{type:'text',text:input.prompt}]},new AbortController().signal);break;
        }
        case 'review-raw-evidence': {
          const p=await ctx.get('scienceProjects').bound(input.sessionId);if(!p)throw Error('PROJECT_NOT_BOUND');
          value=await ctx.get('scienceExecutor').call('research_reviewer_bundle',{project_id:p.id,project_root:p.root,agent_scope:input.sessionId,tool_call_id:'review-read-'+randomUUID()},{claim_id:input.claimId},new AbortController().signal);break;
        }
        case 'native-reviewer-fixture': {
          const m=ctx.get('scienceModel');if(m?.mode!=='OFFLINE_TEST_DOUBLE')throw Error('OFFLINE_AUTH_TRANSPORT_REQUIRED');
          const p=await ctx.get('scienceProjects').bound(input.sessionId);m.authorize(input.sessionId,'P3B-04','author',input.regression);
          try{value=await ctx.get('scienceReviewer').review({project_id:p.id,project_root:p.root,agent_scope:input.sessionId,tool_call_id:'review-test-'+randomUUID()},{claim_id:input.claimId},new AbortController().signal);}finally{m.revoke(input.sessionId);}break;
        }
        case 'native-model': {
          const model=ctx.get('scienceModel');if(!model?.enabled)throw Error('MODEL_ACCESS_DISABLED');
          const owner=input.owner??('fixture-'+randomUUID());
          if(!input.unregistered)model.authorize(owner,input.caseId??'P3B-01',input.role??'author',input.regression);
          model.testFault=input.fault??null;const abort=new AbortController();const timer=input.cancelMs?setTimeout(()=>abort.abort(),input.cancelMs):null;
          const chunks=[];try{for await(const chunk of ctx.llm.stream({provider:'deepseek',model:'deepseek-flash',sessionId:owner,purpose:input.purpose,messages:[{role:'user',content:[{type:'text',text:'OWNED_SYNTHETIC_PROTOCOL_TEST'}]}],tools:[],maxTokens:2000,reasoningEffort:'off',signal:abort.signal}))chunks.push(chunk);value={status:chunks.some(x=>x.type==='finish'&&['error','aborted'].includes(x.reason?.kind))?'denied_or_failed':'ok',chunks};}catch(e){value={status:'denied_or_failed',error:e.message};}finally{clearTimeout(timer);model.revoke(owner);}break;
        }
        case 'model-denied': {try{for await(const chunk of ctx.llm.stream({provider:'deepseek',model:'deepseek-flash',messages:[{role:'user',content:[{type:'text',text:'DO NOT SEND'}]}]})){};value={denied:false};}catch(e){value={denied:true,reason:e.message};}break;}
        case 'addon-diagnostic': value={present:Boolean(ctx.get('scienceDomains')),plugins:(await ctx.pluginManager.listPlugins()).filter(x=>JSON.stringify(x).includes('science-domain'))};break;
        case 'snapshot':
          value = { ready: true, scienceServicePresent: Boolean(ctx.get('scienceProjects')), providers: ctx.llm.listProviders(), agents: ctx.agents.list().map(a => ({ id: a.id, status: a.status, tools: a.ctx.tools.schemas(a) })), calls, events,
            streams: globalThis.__phase3Streams ?? [], network: globalThis.__phase3Network ?? [] };
          break;
        case 'create': {
          if (!['A','B'].includes(input.project)) throw new Error('TEST_PROJECT_DENIED');
          const path = process.env[`PHASE3_PROJECT_${input.project}`];
          const ws = await ctx.workspaceController.create({ path });
          value = await ctx.sessionController.create({ workspaceId: ws.workspace.workspaceId, agentPreset: input.preset ?? 'research', ...(input.sessionId ? { sessionId: input.sessionId } : {}) });
          value.workspace = ws;
          break;
        }
        case 'prompt':
          value = await ctx.sessionController.prompt({ sessionId: input.sessionId, requestId: randomUUID(), mode: 'queue', content: [{ type: 'text', text: `P3_CALL ${JSON.stringify({ tool: input.tool, args: input.args })}` }] }, new AbortController().signal);
          break;
        case 'cancel': value = ctx.sessionController.cancel({ sessionId: input.sessionId }); break;
        case 'browser': value = { url: ctx.connection.authenticatedUrl('http://127.0.0.1:19011/') }; break;
        case 'native-cancel': nativeControllers.get(input.callId)?.abort();value={cancel_requested:true};break;
        case 'native-execute': {
          if(!agent||!input.tool.startsWith('science_'))throw Error('TEST_NATIVE_DENIED');
          ctx.get('scienceModel')?.revoke(input.sessionId);
          const abort=new AbortController();nativeControllers.set(input.callId,abort);if(input.preabort)abort.abort();
          try{value=await agent.ctx.tools.execute({agent,callId:input.callId,name:input.tool,arguments:input.args,signal:abort.signal});}finally{nativeControllers.delete(input.callId);}break;
        }
        case 'preabort': {
          if (!agent) throw new Error('TEST_AGENT_MISSING');
          const abort = new AbortController(); abort.abort();
          value = await agent.ctx.tools.execute({ agent, callId: `preabort-${randomUUID()}`, name: 'science_file_fingerprint', arguments: input.args, signal: abort.signal });
          break;
        }
        case 'history': {
          const page = await ctx.sessionController.page({ address: { kind: 'session', sessionId: input.sessionId }, throughSeq: input.throughSeq, maxMessages: 500 }, new AbortController().signal);
          value = page; break;
        }
        case 'privacy-probe': value=await privacyProbes(); break;
        case 'enable-science': value=await ctx.pluginManager.setBundleEnabled('dsh-lab-science',true);break;
        case 'disable-science': value=await ctx.pluginManager.setBundleEnabled('dsh-lab-science',false);break;
        default: throw new Error('UNKNOWN_TEST_OP');
      }
      res.setHeader('Content-Type','application/json'); res.end(JSON.stringify(value));
    } catch (error) { res.writeHead(500, {'Content-Type':'application/json'}).end(JSON.stringify({ error: String(error?.message ?? error) })); }
  }});
}
