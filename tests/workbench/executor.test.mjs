import test from 'node:test';import assert from 'node:assert/strict';import {Readable} from 'node:stream';import {processJSON,resourcePath} from '../../packages/dsh-science-workbench/src/executor.mjs';import {localContext} from '../../packages/dsh-science-workbench/src/local-executor.mjs';
import {pythonExecutable} from '../../packages/dsh-science-workbench/src/platform.mjs';
const python=process.env.SCIENCE_PYTHON??pythonExecutable(),scope={root:process.cwd(),session:'owned-fixture'};
test('P12 already cancelled managed computation starts no native child',async()=>{const ctx=localContext(),controller=new AbortController();controller.abort();let spawns=0;ctx.subprocess.spawn=()=>{spawns++;throw Error('unwanted child');};await assert.rejects(processJSON(ctx,scope,python,['-c','print(1)'],{signal:controller.signal}),/aborted/i);assert.equal(spawns,0);});
test('C01 JSON stdout cannot certify nonzero exit and timeout remains failed',async()=>{const ctx=localContext();await assert.rejects(processJSON(ctx,scope,python,['-c','import json,sys;print(json.dumps({"ok":True}));sys.exit(2)']),/SCIENCE_PROCESS_EXIT_2/);await assert.rejects(processJSON(ctx,scope,python,['-c','import time;time.sleep(2)'],{timeoutMs:50}),/SCIENCE_PROCESS_TIMEOUT/);});
test('fixed installed metadata workers use read-only native confinement without hiding a /tmp install',async()=>{const ctx=localContext(),modes=[];ctx.sandboxPolicy.resolve=()=>({mode:'workspace-write',workspaceRoot:scope.root});ctx.sandbox={confine:async(argv,policy)=>{modes.push(policy.mode);return {argv,enforcement:'owned-mock-policy-observation'};}};
 await processJSON(ctx,scope,python,['-B',resourcePath('workers/software_probe.py'),'{}']);await processJSON(ctx,scope,python,['-c','print("{}")']);assert.deepEqual(modes,['read-only','workspace-write']);});
test('R metadata retains native standing policy because R startup needs a temporary directory',async()=>{
 const ctx=localContext(),modes=[];ctx.sandboxPolicy.resolve=()=>({mode:'workspace-write',workspaceRoot:scope.root});
 ctx.sandbox={confine:async(argv,policy)=>{modes.push(policy.mode);return {argv,enforcement:'owned-observation'};}};
 ctx.subprocess.resolveExecutable=async name=>name;ctx.subprocess.spawn=()=>({stdin:{end(){}},stdout:Readable.from(['{}']),done:new Promise(resolve=>setImmediate(()=>resolve({exitCode:0}))),terminate(){}});
 await processJSON(ctx,scope,'Rscript',['--vanilla',resourcePath('workers/software_probe.R'),'{}']);assert.deepEqual(modes,['workspace-write']);
 ctx.sandboxPolicy.resolve=()=>({mode:'read-only',workspaceRoot:scope.root});
 await processJSON(ctx,scope,'Rscript',['--vanilla',resourcePath('workers/software_probe.R'),'{}']);assert.equal(modes[1],'read-only');
});
