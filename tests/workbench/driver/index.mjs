// TEST ONLY, never distributed with the science plugin. No external model adapter.
import { LlmAdapter } from '@deepseek-ai/dsh-llm';
import { randomUUID } from 'node:crypto';
export const inject=['llm','webServer','connection','workspaceController','sessionController','sessions','agents','scienceWorkbench','skills','jobs'];
let calls=[];
class Fixture extends LlmAdapter{
 providerInfo(){return{id:'science-fixture',name:'Test fixture, not DeepSeek'};}
 async listModels(){return[{provider:'science-fixture',id:'fixture',name:'Fixture'}];}
 async resolveModel(){return{provider:'science-fixture',id:'fixture',name:'Fixture'};}
 async *stream(options){calls.push({system:options.system,tools:options.tools,provider:options.provider,messages:options.messages});const packet=options.system?.startsWith('SCIENCE_INDEPENDENT_REVIEW_V2')?JSON.parse(options.messages[0].content[0].text).packet:null;
 const text=options.system?.startsWith('SCIENCE_CLASSROOM_TEACHER')?(options.system.includes('in Chinese')?'读段是测序仪读出的一小段序列，可以把它想成书中的一小句。先核对这些短句来自哪个样本，再决定怎样比较。为什么不能把同一供体的很多细胞当作很多独立的人？':'A read is a short sequence measured by the sequencer, like a short phrase copied from a book. Sample labels tell us where those phrases came from. Why do you think a sample label matters?'):JSON.stringify(packet?{schemaVersion:'science-review-v2',verdict:'PASS',summary:'SCRIPTED PROTOCOL TEST ONLY; scientific validity not assessed',claimAssessments:packet.claims.map(c=>({claimId:c.id,assessment:{FACT:'SUPPORTED',INFERENCE:'REASONABLE_INFERENCE',HYPOTHESIS:'LABELLED_HYPOTHESIS',SEARCH_GAP:'BOUNDED_SEARCH_SUPPORTED'}[c.claimType],evidenceSpanIds:c.evidenceLinks.map(l=>l.spanId),reason:'Owned fixture protocol response only',scopeProblems:[],proposedCorrection:''})),unregisteredClaims:[],findings:[],resolvedFindingIds:[]}:{verdict:'PASS',summary:'SCRIPTED PROTOCOL TEST ONLY; scientific validity not assessed',findings:[]});yield{type:'block-start',index:0,blockType:'text'};yield{type:'text-delta',index:0,text};yield{type:'block-end',index:0,block:{type:'text',text}};yield{type:'finish',reason:{kind:'stop'}};}
}
export function apply(ctx){ctx.llm.registerAdapter(['science-fixture'],new Fixture());ctx.webServer.register({kind:'exact',path:'/science-test',async handler(req,res){try{
 if(req.headers['x-science-test']!=='owned-isolated-fixture'){res.writeHead(403).end();return;}const chunks=[];for await(const c of req)chunks.push(c);const input=JSON.parse(Buffer.concat(chunks));let value;const agent=ctx.agents.get(input.session);
 switch(input.op){
 case 'version-fixture':ctx.scienceWorkbench.versions.sourceMode='MOCK_OFFICIAL';ctx.scienceWorkbench.versions.fetch=async url=>new Response(url.includes('pypi.org')?JSON.stringify({releases:{'999.0.0':[{yanked:false}]}}):url.includes('github.com')?JSON.stringify([{tag_name:'v999.0.0',draft:false,prerelease:false}]):url.includes('python.org')?'<a href="999.0.0/">fixture</a><a href="Python-999.0.0.tgz">fixture artifact</a>':'Version: 999.0.0\n',{headers:{etag:'owned-fixture'}});value={status:'MOCK_OFFICIAL_FIXTURE_ONLY'};break;
 case 'ready':value={ready:true,providers:ctx.llm.listProviders(),readinessNonce:process.env.SCIENCE_TEST_NONCE??null};break;
 case 'create':{const ws=await ctx.workspaceController.create({path:input.path});value=await ctx.sessionController.create({workspaceId:ws.workspace.workspaceId,agentPreset:input.preset??'science'});break;}
 case 'seed':value=await ctx.sessionController.prompt({sessionId:input.session,requestId:randomUUID(),mode:'queue',content:[{type:'text',text:input.text??'Owned offline protocol fixture. Reply once so this test session has a completed fork boundary.'}]},new AbortController().signal);break;
 case 'call':if(!agent||(!input.name.startsWith('science_')&&!['skill','mcp__science__science_catalog'].includes(input.name)))throw Error('DENIED');value=await agent.ctx.tools.execute({agent,callId:randomUUID(),name:input.name,arguments:input.args??{},signal:new AbortController().signal});break;
 case 'skills':value=await ctx.skills.list({cwd:agent.session.header.cwd,scope:agent});break;
 case 'schemas':value=agent.ctx.tools.schemas(agent);break;
 case 'browser':value={url:ctx.connection.authenticatedUrl(`http://127.0.0.1:${input.port}/science?session=${input.session}`)};break;
 case 'calls':value=calls;break;
 case 'snapshot':value=ctx.scienceWorkbench.store.list(ctx.scienceWorkbench.scope(input.session).project);break;
 case 'export':value=ctx.scienceWorkbench.export(ctx.scienceWorkbench.scope(input.session),input.runId);break;
 case 'kill':value=ctx.jobs.kill(input.jobId,input.session);break;
 default:throw Error('UNKNOWN_OP');}
 res.setHeader('Content-Type','application/json');res.end(JSON.stringify(value));
 }catch(e){res.writeHead(500,{'Content-Type':'application/json'}).end(JSON.stringify({error:e.message,stack:e.stack?.split('\n').slice(0,4)}));}}});}
