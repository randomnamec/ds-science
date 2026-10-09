// Actual DSH filesystem/subprocess/Cordis host, plus optional Chromium smoke.
// node tests/workbench/workspace-native.mjs /absolute/path/to/dsh/package.json [--browser]
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import { mkdtempSync, mkdirSync, readFileSync, writeFileSync, realpathSync, symlinkSync, rmSync } from 'node:fs';
import { tmpdir, userInfo } from 'node:os';
import { join, resolve } from 'node:path';
import { spawn, execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { createServer } from 'node:net';
import { hash } from '../../packages/dsh-science-workbench/src/store.mjs';
import { setTimeout as pause } from 'node:timers/promises';
import * as ui from '../../packages/dsh-science-workbench/src/ui.mjs';

const require=createRequire(import.meta.url),runtime=createRequire(realpathSync(process.argv[2]??require.resolve('@deepseek-ai/dsh/package.json')));
const load=async name=>import(pathToFileURL(runtime.resolve('@deepseek-ai/'+name)));
const [{Context},{default:WebServer},{default:FileSystem},{default:Subprocess}]=await Promise.all([
  load('cordis'),load('dsh-host-webserver'),load('dsh-fs-local'),load('dsh-subprocess-local')]);
const root=realpathSync(mkdtempSync(join(tmpdir(),'science-workspace-native-'))),ctx=new Context(),checks=[];
const project=join(root,'project');mkdirSync(project);mkdirSync(join(project,'nested'));
writeFileSync(join(project,'data.csv'),'sample,value,other\n"one, quoted",2,4\ntwo,3,9\n');
writeFileSync(join(project,'notes.txt'),'科研文件预览\n<svg onload="globalThis.previewExecuted=true">\n');
writeFileSync(join(project,'nested','result.json'),'{"value":42}');
writeFileSync(join(root,'outside.txt'),'outside-project');symlinkSync(join(root,'outside.txt'),join(project,'outside-link'));
writeFileSync(join(project,'large.txt'),'a'.repeat(300000));
writeFileSync(join(project,'image.png'),Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jA8sAAAAASUVORK5CYII=','base64'));
writeFileSync(join(project,'notebook.ipynb'),JSON.stringify({cells:[{cell_type:'code',source:['print(42)'],outputs:[{text:['42\n']}]}]}));
const pdfObjects=['<< /Type /Catalog /Pages 2 0 R >>','<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
  '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
  '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>'];
const pdfStream='BT /F1 18 Tf 20 100 Td (Workspace PDF preview) Tj ET';pdfObjects.push('<< /Length '+pdfStream.length+' >>\nstream\n'+pdfStream+'\nendstream');
let pdf='%PDF-1.4\n',pdfOffsets=[0];pdfObjects.forEach((object,i)=>{pdfOffsets.push(Buffer.byteLength(pdf));pdf+=(i+1)+' 0 obj\n'+object+'\nendobj\n';});
const pdfXref=Buffer.byteLength(pdf);pdf+='xref\n0 '+pdfOffsets.length+'\n0000000000 65535 f \n'+pdfOffsets.slice(1).map(n=>String(n).padStart(10,'0')+' 00000 n \n').join('')+'trailer\n<< /Size '+pdfOffsets.length+' /Root 1 0 R >>\nstartxref\n'+pdfXref+'\n%%EOF';
writeFileSync(join(project,'document.pdf'),pdf);
let mode='danger-full-access',browser,bridgeChild,sshChild,fiber,sshBackend;
const sessions=new Map(['owned-session','other-session'].map(id=>[id,{id,header:{cwd:project}}]));
const workbench={config:{python:'python3'},scope(session){if(!sessions.has(session))throw Error('UNKNOWN_SESSION');return {session,project:'owned-project',root:project};},
  compute:{list:()=>sshBackend?[sshBackend]:[],backend:()=>sshBackend},store:{list:()=>[],recovery:()=>null},kernelStatus:(_scope,language)=>({language,status:'COLD',owner:'agent',cells:0}),
  plots:{shiny:{proxy:(_req,res)=>res.end('plot')}}};
ctx.provide('sessions',{get:id=>sessions.get(id)});ctx.provide('scienceWorkbench',workbench);
ctx.provide('connection',{authorizeIndex(req,res){if(req.headers.cookie==='science_owned_test=yes')return true;res.writeHead(401).end();return false;}});
ctx.provide('sandboxPolicy',{resolve:()=>({mode,workspaceRoot:project})});
for(const name of ui.inject.filter(name=>!['fs','subprocess','webServer','sessions','scienceWorkbench','connection','sandboxPolicy'].includes(name)))ctx.provide(name,{});
const pass=name=>{checks.push(name);console.log('PASS '+name);};
try {
  await ctx.plugin(FileSystem,{cwd:project}).await();await ctx.plugin(Subprocess).await();
  await ctx.plugin(WebServer,{host:'127.0.0.1',port:0}).await();fiber=ctx.plugin(ui).ctx.fiber;await fiber.await();
  const base='http://127.0.0.1:'+ctx.webServer.port,headers={cookie:'science_owned_test=yes',Origin:base,'Content-Type':'application/json'};
  const html=await(await fetch(base+'/science?session=owned-session',{headers})).text();
  const csrf=html.match(/data-csrf="([^"]+)"/)[1];
  const otherHtml=await(await fetch(base+'/science?session=other-session',{headers})).text();
  const otherCsrf=otherHtml.match(/data-csrf="([^"]+)"/)[1];
  const raw=async(action,args={},session='owned-session',extra={})=>{
    const response=await fetch(base+'/science/workspace/api?session='+session,{method:'POST',headers:{...headers,...extra},body:JSON.stringify({action,csrf:session==='owned-session'?csrf:otherCsrf,...args})});
    return {status:response.status,data:await response.json()};};
  const call=async(action,args={},session)=>{const r=await raw(action,args,session);assert.equal(r.status,200,JSON.stringify(r.data));return r.data;};
  assert.equal((await fetch(base+'/science/workspace/client.js')).status,401);
  assert.equal((await raw('info',{csrf:'wrong'})).status,403);assert.equal((await raw('info',{},'owned-session',{Origin:'https://other.example'})).status,403);
  assert.equal((await raw('info',{csrf:'汉'.repeat(csrf.length)})).status,403);
  const html2=await(await fetch(base+'/science?session=owned-session',{headers})).text();assert.equal(html2.match(/data-csrf="([^"]+)"/)[1],csrf);
  pass('authentication, Origin, CSRF and concurrent page tokens');
  const listing=await call('list',{source:'local',path:''});assert.ok(listing.entries.some(e=>e.name==='nested'&&e.type==='directory'));
  assert.equal(listing.entries.find(e=>e.name==='outside-link').type,'other');
  const content=await call('read',{source:'local',path:'notes.txt'});assert.match(Buffer.from(content.base64,'base64').toString(),/科研文件/);
  assert.equal((await raw('read',{source:'local',path:'../outside.txt'})).status,400);
  assert.equal((await raw('read',{source:'local',path:'outside-link'})).status,400);
  const large=await call('read',{source:'local',path:'large.txt'});assert.equal(large.truncated,true);assert.equal(Buffer.from(large.base64,'base64').length,262144);
  const download=await fetch(base+'/science/workspace/download?'+new URLSearchParams({session:'owned-session',source:'local',path:'notes.txt'}),{headers});assert.match(await download.text(),/科研文件/);
  assert.match(download.headers.get('content-disposition'),/attachment/);
  pass('native filesystem directory, bounded previews, downloads and symlink containment');
  const terminal=await call('terminal-open',{source:'local',path:'nested',cols:90,rows:20});
  assert.equal((await raw('terminal-input',{id:terminal.id,base64:Buffer.alloc(65538).toString('base64')})).status,400);
  const input=async(id,value)=>call('terminal-input',{id,base64:Buffer.from(value).toString('base64')});
  let cursor=0,output='';
  const until=async(id,pattern)=>{for(let i=0;i<120;i++){const p=await call('terminal-poll',{id,cursor});cursor=p.cursor;output+=Buffer.from(p.base64,'base64').toString();if(pattern.test(output))return;await pause(50);}throw Error('TERMINAL_OUTPUT_MISSING: '+output);};
  await input(terminal.id,"printf '__TTY__'; test -t 0 && printf 'YES'; printf '\\n'; pwd; stty size\n");
  await until(terminal.id,/__TTY__YES/);assert.match(output,/nested/);await until(terminal.id,/20 90/);
  await call('terminal-resize',{id:terminal.id,cols:110,rows:30});await input(terminal.id,'stty size\n');await until(terminal.id,/30 110/);
  assert.equal((await raw('terminal-input',{id:terminal.id,base64:Buffer.from('touch unwanted\n').toString('base64')},'other-session')).status,400);
  await input(terminal.id,'sleep 30\n');await pause(120);await input(terminal.id,'\x03');await input(terminal.id,"printf '__INTERRUPTED__\\n'\n");await until(terminal.id,/__INTERRUPTED__/);
  pass('native PTY, persistent cwd, resize, Ctrl+C and same-project session isolation');
  mode='read-only';assert.equal((await raw('terminal-poll',{id:terminal.id,cursor})).status,400);
  assert.deepEqual((await call('info')).sources.map(s=>s.id),['local']);
  assert.equal((await raw('connect',{type:'ssh',host:'127.0.0.1',user:userInfo().username,port:22})).status,400);mode='danger-full-access';
  pass('policy changes stop active terminals and remove full-access host/remote controls');
  const bridgeWorker=resolve('packages/dsh-science-workbench/workers/workspace_bridge.py'),token='owned-bridge-token-'.repeat(3);
  bridgeChild=spawn('python3',['-u',bridgeWorker,'serve','--root',project,'--port','0','--allow-terminal'],{env:{...process.env,SCIENCE_WORKSPACE_TOKEN:token},stdio:['ignore','pipe','pipe']});
  let bridgeOutput='';const bridgePort=await new Promise((resolve,reject)=>{const timer=setTimeout(()=>reject(Error('BRIDGE_START_TIMEOUT')),10000);bridgeChild.stdout.on('data',b=>{bridgeOutput+=b;const match=bridgeOutput.match(/port (\d+)/);if(match){clearTimeout(timer);resolve(Number(match[1]));}});bridgeChild.once('error',reject);});
  const connection=await call('connect',{type:'bridge',url:'http://127.0.0.1:'+bridgePort,token});
  const info=await call('info');assert.equal(JSON.stringify(info).includes(token),false);
  assert.equal((await raw('list',{source:connection.id,path:''},'other-session')).status,400);
  const bridgeFiles=await call('list',{source:connection.id,path:'nested'});assert.equal(bridgeFiles.entries[0].name,'result.json');
  const bridgeRead=await call('read',{source:connection.id,path:'nested/result.json'});assert.equal(Buffer.from(bridgeRead.base64,'base64').toString(),'{"value":42}');
  assert.equal((await raw('read',{source:connection.id,path:'outside-link'})).status,400);
  const bt=await call('terminal-open',{source:connection.id,path:'nested',cols:80,rows:20});cursor=0;output='';await input(bt.id,"printf '__BRIDGE__'; test -t 0 && printf 'YES'; printf '\\n'\n");await until(bt.id,/__BRIDGE__YES/);
  await call('terminal-close',{id:bt.id});await call('disconnect',{source:connection.id});
  pass('live notebook bridge token protection, file browsing, previews and remote PTY');
  const notebook=await(await fetch(base+'/science/workspace/colab.ipynb',{headers})).json();assert.equal(notebook.nbformat,4);assert.ok(notebook.cells.some(c=>c.source.join('').includes('make_server')));
  pass('downloadable self-contained Colab connection Notebook');
  if(process.argv.includes('--ssh')) {
    const run=promisify(execFile),hostKey=join(root,'ssh-host'),clientKey=join(root,'ssh-client');
    await run('/usr/bin/ssh-keygen',['-q','-t','ed25519','-N','','-f',hostKey]);await run('/usr/bin/ssh-keygen',['-q','-t','ed25519','-N','','-f',clientKey]);
    const listener=createServer();await new Promise(r=>listener.listen(0,'127.0.0.1',r));const sshPort=listener.address().port;await new Promise(r=>listener.close(r));
    const authorized=join(root,'authorized_keys');writeFileSync(authorized,readFileSync(clientKey+'.pub'),{mode:0o600});
    const known=join(root,'known_hosts'),pub=readFileSync(hostKey+'.pub','utf8').trim().split(' ').slice(0,2).join(' ');writeFileSync(known,'[127.0.0.1]:'+sshPort+' '+pub+'\n');
    const daemon=join(root,'sshd_config');writeFileSync(daemon,`Port ${sshPort}\nListenAddress 127.0.0.1\nHostKey ${hostKey}\nPidFile ${join(root,'sshd.pid')}\nAuthorizedKeysFile ${authorized}\nPasswordAuthentication no\nKbdInteractiveAuthentication no\nUsePAM no\nStrictModes no\nAllowUsers ${userInfo().username}\n`);
    let sshErrors='';sshChild=spawn('/usr/sbin/sshd',['-D','-e','-f',daemon],{stdio:['ignore','ignore','pipe']});sshChild.stderr.on('data',b=>sshErrors+=b);
    await pause(300);assert.equal(sshChild.exitCode,null,sshErrors);
    const snapshot=join(root,'ssh_config'),config=`Host owned-ssh\n HostName 127.0.0.1\n User ${userInfo().username}\n Port ${sshPort}\n IdentityFile ${clientKey}\n IdentitiesOnly yes\n UserKnownHostsFile ${known}\n StrictHostKeyChecking yes\n`;
    writeFileSync(snapshot,config,{mode:0o600});sshBackend={id:'owned-ssh-backend',type:'ssh',name:'Owned SSH',alias:'owned-ssh',workspace_root:project,reviewed_config:true,config_path:snapshot,config_sha256:hash(config),runner_path:'/trusted-unused',policy_path:'/trusted-unused'};
    const files=await call('list',{source:'backend:'+sshBackend.id,path:'nested'});assert.equal(files.entries[0].name,'result.json');
    const remote=await call('read',{source:'backend:'+sshBackend.id,path:'nested/result.json'});assert.equal(Buffer.from(remote.base64,'base64').toString(),'{"value":42}');
    assert.equal((await raw('read',{source:'backend:'+sshBackend.id,path:'outside-link'})).status,400);
    const st=await call('terminal-open',{source:'backend:'+sshBackend.id,path:'nested',cols:100,rows:25});cursor=0;output='';
    await input(st.id,"printf '__SSH__'; test -t 0 && printf 'YES'; printf '\\n'; pwd\n");await until(st.id,/__SSH__YES/);assert.match(output,/nested/);
    await call('terminal-close',{id:st.id});sshBackend=null;sshChild.kill('SIGTERM');
    pass('real isolated loopback SSH strict host verification, remote directories/files and interactive PTY');
  }
  if(process.argv.includes('--browser')) {
    const {chromium}=await import(process.env.SCIENCE_PLAYWRIGHT??'/home/crafy/.cache/ms-playwright-go/1.57.0/package/index.mjs');
    browser=await chromium.launch({headless:true,executablePath:process.env.SCIENCE_CHROMIUM??'/home/crafy/.cache/ms-playwright/chromium-1208/chrome-linux64/chrome',args:['--disable-background-networking']});
    const context=await browser.newContext({viewport:{width:1440,height:1000}});await context.addCookies([{name:'science_owned_test',value:'yes',url:base,httpOnly:true,sameSite:'Strict'}]);
    const page=await context.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));
    await page.route('**/*',route=>new URL(route.request().url()).origin===base?route.continue():route.abort());
    await page.goto(base+'/science?session=owned-session');await page.getByRole('listitem',{name:'文件 data.csv',exact:true}).click();
    await page.waitForSelector('#preview-content table');assert.match(await page.locator('#preview-content table').innerText(),/one, quoted/);assert.equal(await page.locator('#preview-content svg circle').count(),2);
    await page.getByRole('listitem',{name:'文件 notes.txt',exact:true}).click();await page.waitForFunction(()=>document.querySelector('#preview-content pre')?.textContent.includes('previewExecuted'));
    assert.equal(await page.evaluate(()=>globalThis.previewExecuted),undefined);
    await page.getByRole('listitem',{name:'文件 image.png',exact:true}).click();await page.waitForFunction(()=>document.querySelector('#preview-content img')?.naturalWidth>0);
    await page.getByRole('listitem',{name:'文件 document.pdf',exact:true}).click();await page.waitForSelector('#preview-content canvas[data-page="1"]');
    assert.ok(await page.locator('#preview-content canvas').evaluate(c=>c.getContext('2d').getImageData(0,0,c.width,c.height).data.some((v,i)=>i%4!==3&&v<100)));
    await page.screenshot({path:'/tmp/science-workspace-pdf.png',fullPage:true});
    await page.getByRole('listitem',{name:'文件 notebook.ipynb',exact:true}).click();await page.waitForSelector('.notebook-cell');assert.match(await page.locator('.notebook-cell').innerText(),/print\(42\)/);
    await page.getByRole('button',{name:'连接当前服务器'}).click();await page.waitForFunction(()=>document.querySelector('#terminal-status')?.textContent==='工作区');
    await page.locator('#terminal-screen .xterm-helper-textarea').focus();await page.keyboard.type("printf '__BROWSER_%s__\\n' 'PTY'");await page.keyboard.press('Enter');await page.waitForFunction(()=>document.querySelector('#terminal-screen')?.textContent.includes('__BROWSER_PTY__'));
    const screenshot=process.env.SCIENCE_WORKSPACE_SCREENSHOT??'/tmp/science-workspace-desktop.png';await page.screenshot({path:screenshot,fullPage:true});
    await page.setViewportSize({width:390,height:844});await page.waitForTimeout(300);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    assert.ok(await page.locator('#workspace-terminal .workspace-heading strong').evaluate(e=>e.getBoundingClientRect().height)<30);
    await page.screenshot({path:screenshot.replace('.png','-mobile.png'),fullPage:true});
    assert.deepEqual(errors,[]);pass('Chromium table/chart, image, PDF viewer, safe text, Notebook, terminal input and mobile layout');
    await page.goto(base+'/science?session=owned-session&dock=1');await page.waitForSelector('#workspace-files .file-entry');
    assert.equal(await page.locator('main').isVisible(),false);assert.equal(await page.locator('#workspace-files').isVisible(),true);
    assert.equal(await page.locator('#workspace-terminal').isVisible(),true);
    pass('native sidebar iframe shows files above terminal in compact mode');
    await browser.close();browser=null;
  }
  await fiber.dispose();assert.equal((await fetch(base+'/science/workspace/client.js',{headers})).status,404);
  pass('plugin disposal removes assets/API and terminates its sessions');
  console.log(JSON.stringify({runtime:'DSH 0.2.0-rc.2',checks,SSH:process.argv.includes('--ssh')?'LIVE_OWNED_LOOPBACK':'NOT_RUN',realColab:'NOT_RUN',modelCalls:0},null,2));
} finally {
  await browser?.close();await ctx.fiber.dispose();bridgeChild?.kill('SIGTERM');sshChild?.kill('SIGTERM');
  if(bridgeChild&&!bridgeChild.exitCode)await Promise.race([new Promise(r=>bridgeChild.once('close',r)),pause(3000)]);
  rmSync(root,{recursive:true,force:true});
}
