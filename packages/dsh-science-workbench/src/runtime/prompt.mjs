import { fail, hash } from '../store.mjs';
import { payloadHash } from '../workflow.mjs';
import { scientificContract, taskGuidance } from '../prompts/scientific-contract.mjs';
import { unifiedGuidance, plotGuidance, completionGuidance, figureGuidance, independentReviewGuidance } from '../prompts/unified-workbench.mjs';

const privateKeys = /^(apiKey|api_key|authorization|cookie|password|secret|access_token|refresh_token|replayState|toolHistory)$/i;
const privateBlocks = new Set(['thinking','reasoning','redacted-thinking','redacted_thinking']);

/** Ordered trusted instruction blocks. Evidence and history stay in native messages. */
export function assemblePrompt({systemBlocks,messages,tools=[],...parameters}) {
  if(!Array.isArray(systemBlocks)||!systemBlocks.length||systemBlocks.some(b=>typeof b!=='string'||!b.trim()))fail('SCIENCE_SYSTEM_BLOCK_INVALID');
  if(!Array.isArray(messages)||!Array.isArray(tools))fail('SCIENCE_PROMPT_COLLECTION_INVALID');
  return {...parameters,system:systemBlocks.join('\n'),messages,tools};
}

/** Preserve ordinary inputs; opaque provider replay and private reasoning remain with DSH. */
export function captureValue(value, path='$', redactions=[]) {
  if(value===undefined)return null;
  if(value===null||typeof value==='string'||typeof value==='boolean'||typeof value==='number')return value;
  if(Array.isArray(value))return value.map((v,i)=>captureValue(v,`${path}[${i}]`,redactions));
  if(typeof value!=='object') {redactions.push(path);return '[NOT_CAPTURED]';}
  if(privateBlocks.has(value.type)) {redactions.push(path);return {type:value.type,capture:'OMITTED_PRIVATE_PROVIDER_BLOCK'};}
  const result=Object.create(null);
  for(const key of Object.keys(value).sort()) {
    if(privateKeys.test(key)){redactions.push(path+'.'+key);result[key]='[REDACTED]';}
    else result[key]=captureValue(value[key],path+'.'+key,redactions);
  }
  return result;
}

/** Compile a receipt of the actual DSH boundary; do not mutate its frozen messages or tool pairs. */
export function compilePrompt(options,route,{maxInputBytes=2*1024*1024,maxSnapshotBytes=8*1024*1024}={}) {
  const redactions=[],blocks=[];
  const add=(kind,trust,source,value)=>{
    const captured=captureValue(value,'$.'+source,redactions),bytes=Buffer.from(JSON.stringify(captured));
    blocks.push({order:blocks.length,kind,trust,source,sha256:hash(bytes),bytes:bytes.length,content:captured});
  };
  if(options.system!==undefined)add('system','host','native.system',options.system);
  for(const [index,message] of (options.messages??[]).entries())add('message',message.role==='user'?'user':message.role==='system'?'host':'tool_or_model',
    'native.messages.'+index,message);
  add('tool_schemas','host','native.tools',options.tools??[]);
  const parameters={};
  for(const key of ['maxTokens','temperature','topP','reasoningEffort','stopSequences'])if(options[key]!==undefined)parameters[key]=options[key];
  const projection={provider:options.provider,model:options.model,system:options.system??null,messages:options.messages??[],tools:options.tools??[],parameters};
  const bytes=Buffer.byteLength(JSON.stringify(projection));
  if(!Number.isSafeInteger(maxInputBytes)||maxInputBytes<1||bytes>maxInputBytes)fail('SCIENCE_CONTEXT_BUDGET_EXCEEDED');
  if(route.maxOutputTokens&&options.maxTokens>route.maxOutputTokens)fail('SCIENCE_MODEL_OUTPUT_BUDGET_EXCEEDED');
  const maxOutput=options.maxTokens??route.maxOutputTokens;
  const estimate=Math.ceil(bytes/2); // Conservative heuristic only; not a tokenizer or provider guarantee.
  const estimateEnforced=!!route.contextWindow&&maxOutput!==undefined;
  if(estimateEnforced&&estimate+maxOutput>route.contextWindow)fail('SCIENCE_CONTEXT_BUDGET_EXCEEDED');
  const manifest={schemaVersion:'science-prompt-manifest/1',compilerVersion:'native-boundary/1',
    routeRevision:route.revision,blocks,parameters,
    input:{serializedBytes:bytes,serializedCharacters:JSON.stringify(projection).length,
      estimatedTokens:estimate,countSource:'BYTE_HEURISTIC_UNVERIFIED',contextWindow:route.contextWindow,
      estimatedTokenBudgetEnforced:estimateEnforced,byteBudgetEnforced:true,maxInputBytes},
    capture:{level:'NATIVE_CANONICAL_REDACTED',redactions,
      omittedOptionKeys:Object.keys(options).filter(k=>!['provider','model','system','messages','tools',...Object.keys(parameters),'signal','sessionId'].includes(k)),
      providerWireBodyCaptured:false,providerReplayCaptured:false},
    canonicalInputHash:payloadHash(captureValue(projection,'$.canonical',[])),hashScope:'REDACTED_CANONICAL_INPUT'};
  const systemText=[options.system??'',...(options.messages??[]).filter(m=>m.role==='system')
    .flatMap(m=>typeof m.content==='string'?[m.content]:(m.content??[]).filter(b=>b.type==='text').map(b=>b.text))].join('\n');
  manifest.templateInventory=Object.entries({scientificContract,taskGuidance,unifiedGuidance,plotGuidance,completionGuidance,figureGuidance,independentReviewGuidance})
    .map(([name,text])=>({name,sha256:hash(text),observedExactSubstring:systemText.includes(text),availability:'BUNDLED; match does not prove skill execution'}));
  if(Buffer.byteLength(JSON.stringify(manifest))>maxSnapshotBytes)fail('SCIENCE_PROMPT_SNAPSHOT_LIMIT');
  return manifest;
}
