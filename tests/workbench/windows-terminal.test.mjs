import test from 'node:test';
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
import { join } from 'node:path';
import { mkdtempSync,rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { terminalArgv } from '../../packages/dsh-science-workbench/src/platform.mjs';

test('real DSH ConPTY: PowerShell Unicode I/O, resize and termination',{skip:process.platform!=='win32',timeout:45000},async()=>{
  const modules=join(process.env.SCIENCE_TEST_DSH_RUNTIME,'node_modules');
  const {Context}=await import(pathToFileURL(join(modules,'@deepseek-ai/cordis/lib/index.mjs')).href).catch(()=>import(pathToFileURL(join(modules,'@deepseek-ai/cordis/lib/index.js')).href));
  const {LocalSubprocessRuntime}=await import(pathToFileURL(join(modules,'@deepseek-ai/dsh-subprocess-local/lib/index.js')).href);
  const {default:xterm}=await import(pathToFileURL(join(modules,'@xterm/headless/lib-headless/xterm-headless.js')).href);
  const ctx=new Context();
  ctx.logger={warn:()=>{},error:console.error,info:()=>{},debug:()=>{}};
  const fork=ctx.plugin(LocalSubprocessRuntime);
  await new Promise(resolve=>setTimeout(resolve,50));
  const cwd=mkdtempSync(join(tmpdir(),'science 终端 space '));let handle;
  try {
    const argv=await terminalArgv(name=>ctx.subprocess.resolveExecutable(name));
    assert.match(argv[0],/pwsh|powershell/i);
    handle=await ctx.subprocess.spawnTerminal({argv,cwd,cols:80,rows:24,terminalType:'xterm-256color',graceMs:1000,env:{}});
    const screen=new xterm.Terminal({cols:120,rows:40,allowProposedApi:true});
    screen.onData(data=>handle.write(data));
    let output='';handle.output.on('data',chunk=>{const data=chunk.toString('utf8');output+=data;screen.write(data);});
    handle.resize(120,40);
    await new Promise(resolve=>setTimeout(resolve,1500));
    handle.write("[Console]::WriteLine('SCIENCE_' + '终端_OK'); [Console]::WriteLine((Get-Location).Path)\r");
    const deadline=Date.now()+20000;
    while(Date.now()<deadline&&!output.includes('SCIENCE_终端_OK'))await new Promise(r=>setTimeout(r,100));
    assert.ok(output.includes('SCIENCE_终端_OK'),output);
    assert.ok(output.includes('science 终端 space'),output);
    handle.terminate();await handle.done;screen.dispose();
  } finally {handle?.terminate();await fork.dispose();rmSync(cwd,{recursive:true,force:true});}
});
