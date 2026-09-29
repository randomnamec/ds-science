/** Real Chrome + built DSH client. Provider is scripted; all tool execution and history are real. */
import assert from 'node:assert/strict';
import {chromium} from '../../.phase1/upstream/apps/web/node_modules/playwright/index.mjs';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {resolve,join} from 'node:path';
const root=resolve(import.meta.dirname,'../..'), mode=process.argv[2]??'call';
const dir=join(root,'audit/phase1/browser',new Date().toISOString().replace(/[:.]/g,'-')+'-'+mode);await mkdir(dir,{recursive:true});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function control(body){const r=await fetch('http://127.0.0.1:18971/phase1-control',{method:'POST',headers:{'x-phase1-test':'synthetic-local-only'},body:JSON.stringify(body)});const x=await r.json();assert.ok(r.ok,JSON.stringify(x));return x;}
async function until(fn){for(let i=0;i<200;i++){const x=await control({op:'snapshot'});if(fn(x))return x;await sleep(50);}throw Error('wait expired');}
let session,baseline;
if(mode==='call') {session='p1-browser-'+Date.now();await control({op:'create',project:'A',sessionId:session});}
else {baseline=JSON.parse(await readFile(join(root,'audit/phase1/browser-baseline.json')));session=baseline.session;}
const {url}=await control({op:'browser'});
const browser=await chromium.launch({headless:true,executablePath:join(root,'.phase1/tools/bin/chrome-isolated'),args:['--disable-background-networking']});
const page=await browser.newPage({locale:'en-US',viewport:{width:1440,height:1100}});const errors=[];const blocked=[];
page.on('pageerror',e=>errors.push(e.message));await page.route('**/*',r=>{if(new URL(r.request().url()).hostname==='127.0.0.1')return r.continue();blocked.push(new URL(r.request().url()).origin);return r.abort();});
const started=new Date().toISOString();let result={mode,session,test_mode:'REAL_HOST_SCRIPTED_PROVIDER',doubles:['deterministic LLM adapter; no model API','test-only ReadStream pacing for cancellation'],status:'FAIL',started_at:started};
async function expand(){
 await page.waitForTimeout(150);
 for(let pass=0;pass<3;pass++)for(const el of await page.locator('[data-turn-process][aria-expanded="false"],[data-process-activity][aria-expanded="false"]').all())if(await el.isVisible())await el.click();
 for(let pass=0;pass<3;pass++){for(const el of await page.locator('[data-tool] [aria-expanded="false"]').all())if(await el.isVisible())await el.click();await page.waitForTimeout(75);}
}
async function save(name){await expand();const last=page.locator('[data-tool]').last();if(await last.count())await last.scrollIntoViewIfNeeded();await page.screenshot({path:join(dir,name+'.png'),fullPage:true});await writeFile(join(dir,name+'.txt'),await page.locator('body').innerText());
 const cards=page.locator('[data-tool="science_file_fingerprint"][data-state="ok"]');
 for(let i=0;i<await cards.count();i++){const card=cards.nth(i);await card.evaluate(el=>{for(const section of el.querySelectorAll('[class*="ioSection"]')){if(section.textContent.includes('"sha256"')){const lines=section.textContent.split('\n'),at=lines.findIndex(x=>x.includes('"sha256"'));section.scrollTop=Math.max(0,(at-2)*16);}}});await card.screenshot({path:join(dir,name+'-fingerprint-'+i+'.png')});}
}
async function send(tool,args){
 const before=await control({op:'snapshot'});const count=before.events.filter(x=>x.session===session&&x.event.type==='turn/end').length;
 const input=page.locator('[data-composer-input][contenteditable="true"]');await input.fill('P1_CALL '+JSON.stringify({tool,args}));await input.press('Enter');
 return {before,done:()=>until(s=>s.events.filter(x=>x.session===session&&x.event.type==='turn/end').length>count)};
}
try{
 await page.goto(url);await page.locator('[data-composer-input]').waitFor();
 const notice=page.getByRole('button',{name:'Continue',exact:true});if(await notice.isVisible()) {await notice.click();await notice.waitFor({state:'hidden'});}
 const row=page.locator(`[data-row-key="session:${session}"]`);
 if(!await row.isVisible()){const a=page.locator('[data-row-key^="workspace:"]').filter({hasText:/^A/}).first();if(await a.isVisible())await a.click();}
 await row.click();await page.locator(`[data-conversation-session="${session}"]`).waitFor();
 if(mode==='call'){
  await (await send('science_doctor',{})).done();await save('doctor');
  assert.ok((await page.locator('[data-tool="science_doctor"]').innerText()).includes('NOT_RUN'));
  await (await send('science_project_open',{project:'A'})).done();
  let s=await control({op:'snapshot'});const opened=s.events.filter(x=>x.session===session&&x.event.type==='tool/result').at(-1).event.data;
  const project=opened.meta.result.data.project_id;
  await writeFile(join(root,'.phase1/projects/A/browser.txt'),'browser-original-synthetic');
  await (await send('science_file_fingerprint',{project_id:project,relative_path:'browser.txt'})).done();await save('success');
  s=await control({op:'snapshot'});const success=s.events.filter(x=>x.session===session&&x.event.type==='tool/result').at(-1).event.data;
  const digest=success.meta.result.data.sha256;assert.match(digest,/^[a-f0-9]{64}$/);assert.equal(await page.locator('[data-tool="science_file_fingerprint"]').last().getAttribute('data-state'),'ok');
  const card=await page.locator('[data-tool="science_file_fingerprint"]').last().innerText();for(const value of [project,digest,'browser.txt','SHA-256','started_at','finished_at'])assert.ok(card.includes(value),value);
  await (await send('science_file_fingerprint',{project_id:project,relative_path:'absent-browser.txt'})).done();await save('failure');
  assert.equal(await page.locator('[data-tool="science_file_fingerprint"]').last().getAttribute('data-state'),'error');assert.ok((await page.locator('[data-tool="science_file_fingerprint"]').last().innerText()).includes('SCIENCE_NOT_FOUND'));
  const start=await send('science_file_fingerprint',{project_id:project,relative_path:'cancel.bin'});
  await until(s=>s.streams.slice(start.before.streams.length).some(x=>x.file==='cancel.bin'&&x.bytes>0&&!x.closed));
  await page.getByRole('button',{name:'Stop generating',exact:true}).first().click();await start.done();await save('cancelled');
  const cancelled=await page.locator('[data-tool="science_file_fingerprint"]').last().getAttribute('data-state');assert.equal(cancelled,'error');assert.ok((await page.locator('[data-tool="science_file_fingerprint"]').last().innerText()).includes('SCIENCE_CANCELLED'));assert.ok((await page.locator('body').innerText()).includes('Stopped'));assert.ok(!(await page.locator('[data-tool="science_file_fingerprint"]').last().innerText()).includes('sha256'));
  s=await until(s=>s.streams.slice(start.before.streams.length).every(x=>x.closed));
  const events=s.events.filter(x=>x.session===session);baseline={session,project,digest,success,events};
  await writeFile(join(root,'audit/phase1/browser-baseline.json'),JSON.stringify(baseline,null,2)+'\n');result={...result,project,digest,events,streams:s.streams.slice(start.before.streams.length)};
 }else{
  const before=await control({op:'snapshot'});await expand();await save('historical');
  const text=await page.locator('body').innerText();assert.ok(text.includes(baseline.digest));assert.ok(text.includes('SCIENCE_NOT_FOUND'));assert.ok(text.includes(baseline.project));
  await page.reload();await page.locator('[data-composer-input]').waitFor();await sleep(1000);await expand();
  const after=await control({op:'snapshot'});assert.equal(after.calls.length,before.calls.length);assert.equal(after.streams.length,before.streams.length);assert.equal(after.events.filter(x=>x.event.type==='tool/result').length,before.events.filter(x=>x.event.type==='tool/result').length);
  result={...result,history_digest:baseline.digest,before_calls:before.calls.length,after_calls:after.calls.length,before_streams:before.streams.length,after_streams:after.streams.length};
  if(mode==='replay'){
   await (await send('science_project_open',{project:'A'})).done();const opened=(await control({op:'snapshot'})).events.filter(x=>x.session===session&&x.event.type==='tool/result').at(-1).event.data;assert.equal(opened.meta.result.data.project_id,baseline.project);
   await (await send('science_file_fingerprint',{project_id:baseline.project,relative_path:'browser.txt'})).done();await save('explicit-recompute');
   const latest=(await control({op:'snapshot'})).events.filter(x=>x.session===session&&x.event.type==='tool/result').at(-1).event.data;assert.notEqual(latest.meta.result.data.sha256,baseline.digest);result.new_digest=latest.meta.result.data.sha256;
  }
 }
 assert.deepEqual(errors,[]);result.status='PASS';
}catch(e){result.error=e.stack;process.exitCode=1;await save('failed-attempt').catch(()=>{});}
finally{result.ended_at=new Date().toISOString();result.page_errors=errors;result.blocked_browser_origins=blocked;await writeFile(join(dir,'result.json'),JSON.stringify(result,null,2)+'\n');await browser.close();console.log(JSON.stringify({status:result.status,error:result.error,evidence:dir}));}
