import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync,readFileSync,writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createServer } from 'node:http';
import { fixture,grant,user } from './compute-fixture.mjs';
import { plotData } from './plot-fixtures.mjs';
import { WindowsRuntime } from '../../packages/dsh-science-workbench/src/windows-runtime.mjs';
import { PlotManager } from '../../packages/dsh-science-workbench/src/plots.mjs';
import { wslExecutable } from '../../packages/dsh-science-workbench/src/compute/wsl.mjs';
import { WorkspaceService } from '../../packages/dsh-science-workbench/src/workspace/service.mjs';

const enabled=process.platform==='win32'&&process.env.SCIENCE_TEST_WSL==='1';
const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
test('real Windows host + Ubuntu 24.04 WSL2: terminals, managed compute, files and plotting',
 {skip:!enabled,timeout:360000},async t=>{
  const root=mkdtempSync(join(tmpdir(),'science WSL 中文 ')),f=fixture({projectRoot:root});
  const distribution='Ubuntu-24.04',wslUser='science';
  f.service.windowsRuntime=new WindowsRuntime(f.service);
  f.service.plots=new PlotManager(f.service);
  let adapter,backendId,contextFork,workspace,web,ctx;
  const jobs=[];let count=0;
  const wsl=code=>{const r=spawnSync(wslExecutable(),['--distribution',distribution,'--user',wslUser,'--exec','/usr/bin/python3','-c',code],{encoding:'utf8',timeout:30000});assert.equal(r.status,0,r.stderr);return r.stdout.trim();};
  const run=async(language,text,outputs=['result.json'],options={})=>{
    const code=f.compute.registerCode(f.scope,{language,code:text});f.compute.reviewCode(f.scope,code.id,user);
    const plan=await f.compute.plan(f.scope,{backend_id:backendId,code_id:code.id,input_ids:[],output_paths:outputs,resources:{cpus:1,memory_mb:512,gpus:0,disk_mb:32},runtime_mode:'bounded',wall_time_seconds:30,idempotency_key:'wsl-test-'+(++count),...options});
    assert.equal(plan.status,'READY',JSON.stringify(plan));const job=await f.compute.submit(f.scope,plan.id);assert.ok(job.remote_id,JSON.stringify(job));jobs.push(job.id);return job;
  };
  const collect=async job=>{await f.compute.wait(f.scope,job.id);const result=await f.compute.collect(f.scope,job.id);return result.outputs.map(id=>f.store.readBlob(f.store.get(id,f.scope.project,'artifact').sha256));};
  try{
    await t.test('choice validates actual WSL2 Ubuntu and persists per project',async()=>{
      const available=await f.service.windowsRuntime.discover();assert.ok(available.distributions.includes(distribution),JSON.stringify(available));
      const selected=await f.service.windowsRuntime.select(f.scope,{mode:'wsl2',distribution,user:wslUser},user);
      backendId=selected.backendId;adapter=f.compute.adapter(backendId);assert.equal(selected.mode,'wsl2');
      assert.equal(new WindowsRuntime(f.service).defaultBackend(f.scope),backendId);
      assert.equal(new WindowsRuntime(f.service).defaultBackend({...f.scope,project:'another-project'}),'compute-backend-local');
      const info=await adapter.prepare();assert.equal(info.release,'24.04');assert.notEqual(info.uid,0);
      assert.match(wsl('import os;print(os.uname().release)'),/microsoft.*WSL2/i);
      const versions=f.compute.versionPolicy(f.compute.backend(backendId));
      // Real target selection, interpreter hashes and Linux version comparison;
      // upstream release metadata alone is intentionally offline in this test.
      versions.official=async(scope,row)=>({latestStable:row.version,checkedAt:new Date().toISOString(),verification:'OWNED_OFFLINE_CURRENT_VERSION'});
      grant(f,{backend_id:backendId,output_paths:['result.json','figure.png','results.json'],resources:{cpus:2,memory_mb:2048,gpus:0,disk_mb:128}});
    });
    await t.test('Python uses Linux identity, enforces resources and hides control state',async()=>{
      const info=await adapter.prepare();
      const code=`import json,os,socket\nassert len(os.sched_getaffinity(0))==1\ntry:\n os.sched_setaffinity(0,set(range(16)))\nexcept PermissionError: pass\nassert len(os.sched_getaffinity(0))==1\nassert not os.path.exists(${JSON.stringify(info.policy)})\nassert 'SCIENCE_TEST_SECRET' not in os.environ\ns=socket.socket()\ntry:\n s.connect(('1.1.1.1',443)); raise AssertionError('network escaped')\nexcept OSError: pass\nopen('result.json','w',encoding='utf8').write(json.dumps({'value':42,'text':'中文 path','platform':os.uname().sysname}))`;
      const result=JSON.parse((await collect(await run('python',code)))[0]);assert.equal(result.platform,'Linux');assert.equal(result.text,'中文 path');
    });
    await t.test('cancellation and timeout stop complete Linux task trees',async()=>{
      for(const timeout of [false,true]){
        const marker='science-owned-wsl-child-'+count;
        const code=`import subprocess,time,sys\np=subprocess.Popen([sys.executable,'-c','import time;time.sleep(180)',${JSON.stringify(marker)}],start_new_session=True)\nprint(p.pid,flush=True)\ntime.sleep(180)`;
        const job=await run('python',code,['result.json'],timeout?{wall_time_seconds:8}:{});let pid;
        for(let i=0;i<50;i++){const logs=await f.compute.logs(f.scope,job.id);if(/^\d+/.test(logs.stdout)){pid=Number(logs.stdout.trim());break;}await delay(100);}
        assert.ok(pid,'child PID recorded');
        // /proc inside Bubblewrap exposes namespace PIDs. Identify the same
        // detached child in the host namespace before verifying its removal.
        const hostPids=JSON.parse(wsl(`import json\nfrom pathlib import Path\nfound=[]\nfor p in Path('/proc').glob('[0-9]*'):\n try:\n  if ${JSON.stringify(marker)}.encode() in (p/'cmdline').read_bytes().split(b'\\0'): found.append(int(p.name))\n except (OSError,ProcessLookupError): pass\nprint(json.dumps(found))`));
        assert.equal(hostPids.length,1,'live detached child exists in host namespace');
        if(!timeout)await f.compute.cancel(f.scope,job.id);
        let status;for(let i=0;i<80;i++){status=await f.compute.status(f.scope,job.id);if(status.termination_confirmed)break;await delay(100);}
        assert.equal(status.termination_confirmed,true,JSON.stringify(status));assert.equal(status.status,timeout?'TIMEOUT':'CANCELLED');
        assert.equal(wsl(`from pathlib import Path;print(Path('/proc/${hostPids[0]}').exists())`),'False');
      }
    });
    await t.test('Linux cgroup memory limit terminates oversized allocation',async()=>{
      const job=await run('python','data=bytearray(900*1024*1024)');
      let status;for(let i=0;i<100;i++){status=await f.compute.status(f.scope,job.id);if(status.termination_confirmed)break;await delay(100);}
      assert.equal(status.termination_confirmed,true,JSON.stringify(status));assert.equal(status.status,'OUT_OF_MEMORY',JSON.stringify(status));
      await assert.rejects(f.compute.collect(f.scope,job.id));
    });
    await t.test('WSL2 R produces a real PNG and Unicode JSON returned to Windows',async()=>{
      const job=await run('r',"png('figure.png');plot(1:5,1:5);dev.off();jsonlite::write_json(list(text='中文结果',value=42),'result.json',auto_unbox=TRUE)",['figure.png','result.json']);
      const [png,json]=await collect(job);assert.equal(png.subarray(0,8).toString('hex'),'89504e470d0a1a0a');assert.equal(JSON.parse(json).text,'中文结果');
      writeFileSync(join(root,'中文 figure.png'),png);assert.ok(readFileSync(join(root,'中文 figure.png')).length>1000);
    });
    await t.test('packaged plotting adapter runs analysis and rendering in WSL2',async()=>{
      f.store.create('execution-environment',f.scope,{language:'r',backend_id:backendId,executionRole:'COMPUTE',status:'READY',executable:'/usr/bin/Rscript',env:{R_LIBS_USER:'/usr/lib/R/library'}});
      const input=f.store.artifact(f.scope,{name:'synthetic.json',bytes:Buffer.from(JSON.stringify(plotData())),mediaType:'application/json'});
      f.compute.labelData(f.scope,input.id,'SYNTHETIC',user,'owned test fixture');
      grant(f,{backend_id:backendId,input_ids:[input.id],output_paths:['results.json','figure.png'],resources:{cpus:2,memory_mb:2048,gpus:0,disk_mb:128}});
      for(const language of ['r','python']){
      const packages=language==='r'?['jsonlite','ggplot2']:['numpy','scipy','matplotlib','sklearn'];
      const spec=f.service.plots.register(f.scope,{language,type:'pca',inputId:input.id});assert.equal(spec.backendId,backendId);
      const check=await f.compute.versionGate(f.scope,f.compute.backend(backendId),{id:spec.id,version_task_id:spec.id,language,packages,builtin:true},{});assert.equal(check.status,'READY',JSON.stringify(check));
      const recheck=await f.compute.probeEnvironment(f.scope,backendId,language,packages);assert.equal(recheck.fingerprint,check.lockedEnvironment.fingerprint,'plot pre-dispatch probe retains selected Linux package context');
      const record=f.store.create('run',f.scope,{status:'RUNNING'});
      let result;
      try{result=await f.compute.executePlot(f.scope,{spec,data:plotData(),check,runId:record.id,timeoutMs:30000});}
      catch(error){for(const id of f.store.get(record.id,f.scope.project,'run').computeJobIds??[])console.error(JSON.stringify({language,status:await f.compute.status(f.scope,id),logs:await f.compute.logs(f.scope,id)}));throw error;}
      assert.equal(result.ok,true);assert.equal(result.computeJobIds.length,2);jobs.push(...result.computeJobIds);
      assert.ok(readFileSync(result.figurePath).length>1000);assert.ok(result.figurePath.startsWith(root));
      assert.ok(result.computeJobIds.every(id=>f.compute.getJob(f.scope,id).backend_id===backendId));
      }
    });
    await t.test('real ConPTY opens Bash in Linux project directory with Unicode I/O',async()=>{
      const modules=join(process.env.SCIENCE_TEST_DSH_RUNTIME,'node_modules');
      const {Context}=await import(pathToFileURL(join(modules,'@deepseek-ai/cordis/lib/index.js')).href);
      const {LocalSubprocessRuntime}=await import(pathToFileURL(join(modules,'@deepseek-ai/dsh-subprocess-local/lib/index.js')).href);
      const {default:xterm}=await import(pathToFileURL(join(modules,'@xterm/headless/lib-headless/xterm-headless.js')).href);
      ctx=new Context();ctx.logger={warn:()=>{},error:console.error,info:()=>{},debug:()=>{}};contextFork=ctx.plugin(LocalSubprocessRuntime);await delay(100);
      const facade={subprocess:ctx.subprocess,sessions:{get:()=>({})},sandboxPolicy:{resolve:()=>({mode:'danger-full-access'})}};
      workspace=new WorkspaceService(facade,f.service);
      const source='backend:'+backendId;assert.ok(workspace.info(f.scope).sources.some(s=>s.id===source));
      const terminal=await workspace.open(f.scope,{source,cols:100,rows:30});
      const screen=new xterm.Terminal({cols:100,rows:30,allowProposedApi:true});screen.onData(data=>workspace.input(f.scope,terminal.id,Buffer.from(data).toString('base64')));
      let cursor=0,output='';const poll=async()=>{const p=await workspace.poll(f.scope,terminal.id,cursor);cursor=p.cursor;const value=Buffer.from(p.base64??'','base64').toString();output+=value;screen.write(value);};
      await delay(1200);await poll();await workspace.resize(f.scope,terminal.id,120,40);
      await workspace.input(f.scope,terminal.id,Buffer.from("printf 'WSL_%s\\n' '中文_OK'; printf 'x,y\\n1,2\\n' > '中文 data.csv'; pwd\r").toString('base64'));
      for(let i=0;i<80;i++){await delay(100);await poll();if(output.includes('WSL_中文_OK'))break;}
      assert.match(output,/WSL_中文_OK/);assert.ok(output.includes(await adapter.workspace(f.scope.project)),output);
      await workspace.closeTerminal(f.scope,terminal.id);screen.dispose();
      const file=await workspace.read(f.scope,source,'中文 data.csv');assert.equal(Buffer.from(file.base64,'base64').toString(),'x,y\n1,2\n');
      await assert.rejects(workspace.read(f.scope,source,'../permit.key'));
    });
    await t.test('WSL2 Shiny opens from Windows and control requests cross stdio',async()=>{
      f.store.create('execution-environment',f.scope,{language:'r',backend_id:backendId,executionRole:'UI',status:'READY',executable:'/usr/bin/Rscript',env:{R_LIBS_USER:'/usr/lib/R/site-library'}});
      let controlReads=0;const originalContext=f.service.plots.context.bind(f.service.plots);f.service.plots.context=(...args)=>{controlReads++;return originalContext(...args);};
      f.service.ctx={connection:{requestRejection:()=>null}};f.service.figures={};
      const opened=await f.service.plots.shiny.open(f.scope);assert.equal(opened.status,'RUNNING',JSON.stringify(opened));
      assert.equal(f.store.all(f.scope.project,'software-check').at(-1).environment.executionRole,'UI');
      const shiny=f.service.plots.shiny,entry=shiny.live.get(f.scope.session);
      web=createServer((req,res)=>shiny.proxy(req,res));web.on('upgrade',(req,socket,head)=>shiny.upgrade(entry,req,socket,head));
      await new Promise(resolve=>web.listen(0,'127.0.0.1',resolve));const base='http://127.0.0.1:'+web.address().port;
      const response=await fetch(base+opened.url);assert.equal(response.status,200);assert.match(await response.text(),/Science/);
      const ws=new WebSocket(base.replace('http:','ws:')+opened.url+'websocket/');const messages=[];ws.onmessage=e=>messages.push(e.data);
      await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject;});ws.send(JSON.stringify({method:'init',data:{gallerySearch:'',parameterSearch:'',advanced:false,refresh:0}}));
      for(let i=0;i<80&&!messages.some(x=>x.includes('科学')||x.includes('可编辑')||x.includes('会话图形库'));i++)await delay(100);
      assert.ok(messages.some(x=>x.includes('values')),JSON.stringify(messages));assert.ok(controlReads>0,'Shiny gallery reached the Windows controller over stdio');ws.close();await shiny.closeSession(f.scope.session);
    });
    await t.test('switching back keeps plot binding; WSL termination never becomes success',async()=>{
      const job=await run('python','import time\ntime.sleep(180)');
      await f.service.windowsRuntime.select(f.scope,{mode:'native'},user);assert.equal(f.compute.defaultBackend(f.scope),'compute-backend-local');assert.equal(f.compute.getJob(f.scope,job.id).backend_id,backendId);
      assert.equal(f.store.all(f.scope.project,'plot-spec').at(-1).backendId,backendId);
      const stopped=spawnSync(wslExecutable(),['--terminate',distribution],{encoding:'utf8',timeout:30000});assert.equal(stopped.status,0,stopped.stderr);
      await delay(1500);const status=await f.compute.status(f.scope,job.id);assert.equal(status.status,'BACKEND_TERMINATED',JSON.stringify(status));assert.equal(status.termination_confirmed,true);
    });
  }finally{
    if(web)await new Promise(resolve=>web.close(resolve));await workspace?.close();await contextFork?.dispose();
    for(const id of jobs)try{if(!f.compute.getJob(f.scope,id).termination_confirmed)await f.compute.cancel(f.scope,id);}catch{}
    await f.service.plots.close();await f.close();
  }
});
