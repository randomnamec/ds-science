/** Read-only browser replay of retained official model sessions; no new model. */
import {chromium} from '../../.phase1/upstream/apps/web/node_modules/playwright/index.mjs';
import {control,ready} from './client.mjs';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {DatabaseSync} from 'node:sqlite';
import assert from 'node:assert/strict';
const R=new URL('../../',import.meta.url).pathname,L=JSON.parse(readFileSync(R+'.phase3b/layout.json'));
const ref=JSON.parse(readFileSync(R+'.phase3b/live-remediation.json')),run=JSON.parse(readFileSync(R+ref.official_run+'/results.json'));
const D=R+ref.evidence+'/browser-live-replay-'+Date.now();mkdirSync(D,{recursive:true});
function counts(){const a=new DatabaseSync(L.area+'/dsh-home/science-execution/authority/facts.sqlite',{readOnly:true}),p=new DatabaseSync(L.public_ledger,{readOnly:true}),m=new DatabaseSync(L.model_ledger,{readOnly:true});try{return {runs:a.prepare('SELECT count(*) n FROM runs').get().n,research:a.prepare('SELECT count(*) n FROM research_records').get().n,public:p.prepare('SELECT count(*) n FROM attempts').get().n,model_reservations:m.prepare('SELECT count(*) n FROM requests').get().n,model_dispatches:m.prepare("SELECT count(*) n FROM events WHERE event='TRANSPORT_DISPATCH'").get().n};}finally{a.close();p.close();m.close();}}
await ready();
const wrapper=L.area+'/bin/chrome-isolated';writeFileSync(wrapper,`#!/bin/sh\nexec /usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)(allow network* (local unix-socket))(allow network* (remote unix-socket))(allow network-outbound (remote ip "localhost:19001"))' '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' "$@"\n`,{mode:0o755});
const result={status:'FAIL',mode:'REAL_CHROME_REPLAY_OF_OFFICIAL_MODEL_HISTORY',original_run:ref.official_run,MODEL_CALLS_DURING_REPLAY:0,screenshots:[],external_attempts:[],page_errors:[]};
const before=counts(),hostBefore=await control({op:'snapshot'});
const browser=await chromium.launch({headless:true,executablePath:wrapper,args:['--disable-background-networking']});
const page=await browser.newPage({locale:'en-US',viewport:{width:1440,height:1080}});
page.on('pageerror',e=>result.page_errors.push(e.message));
await page.route('**/*',route=>{const u=new URL(route.request().url());if(u.hostname==='127.0.0.1'&&u.port==='19001')return route.continue();result.external_attempts.push(u.origin+u.pathname);return route.abort();});
async function select(label,pattern){
 const s=run.rows.find(x=>x.label===label).sessionId;
 const row=page.locator(`[data-row-key="session:${s}"]`),workspace=page.locator('[data-row-key^="workspace:"]').filter({hasText:/^A/}).first();
 if(!await row.isVisible()&&await workspace.isVisible())await workspace.click();
 for(let i=0;i<50&&!await row.isVisible();i++){const more=page.getByText(/^(Show [0-9]+ more sessions|展开其余 [0-9]+ 个会话)$/).first();if(await more.isVisible())await more.click();else await page.waitForTimeout(100);}
 await row.click();await page.locator(`[data-conversation-session="${s}"]`).waitFor();
 await page.waitForFunction(text=>document.body.innerText.includes(text),pattern);
 await page.screenshot({path:D+'/'+label+'.png',fullPage:true});writeFileSync(D+'/'+label+'.txt',await page.locator('body').innerText());result.screenshots.push(D+'/'+label+'.png');
 const seq=Math.max(...run.rows.find(x=>x.label===label).events.map(x=>x.event.seq??0));
 const history=await control({op:'history',sessionId:s,throughSeq:seq});writeFileSync(D+'/'+label+'-native-history.json',JSON.stringify(history,null,2));
}
try{
 const {url}=await control({op:'browser'});await page.goto(url);await page.locator('[data-composer-input]').waitFor();
 const notice=page.getByRole('button',{name:/^(Continue|继续)$/});await page.addLocatorHandler(notice,()=>notice.click());
 await select('P3B-01-first-loop','SCIENCE_NOT_FOUND');
 await select('P3B-04-review','原始证据缺失');
 await select('P3B-06-1-0-draft','case-05');
 const after=counts(),hostAfter=await control({op:'snapshot'});
 assert.deepEqual(after,before);assert.equal(hostAfter.calls.length,hostBefore.calls.length);assert.equal(result.external_attempts.length,0);assert.equal(result.page_errors.length,0);
 result.counts={before,after};result.native_tool_calls={before:hostBefore.calls.length,after:hostAfter.calls.length};result.status='PASS';
}catch(e){result.error=e.stack;process.exitCode=1;await page.screenshot({path:D+'/failure.png',fullPage:true}).catch(()=>{});console.error(e.message);}
finally{await browser.close();writeFileSync(D+'/result.json',JSON.stringify(result,null,2));console.log(D,result.status);}
