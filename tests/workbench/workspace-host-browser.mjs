// Full installed DSH main-chat + native sidebar verification, with one offline scripted turn.
// SCIENCE_WORKBENCH_TEST_LAYOUT=/absolute/layout.json node tests/workbench/workspace-host-browser.mjs
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
const layout=JSON.parse(readFileSync(process.env.SCIENCE_WORKBENCH_TEST_LAYOUT,'utf8'));
const base='http://127.0.0.1:'+layout.port,project=join(layout.area,'project','workspace-browser');mkdirSync(project,{recursive:true});
writeFileSync(join(project,'data.csv'),'x,y\n1,3\n2,7\n');
const request=async value=>{const r=await fetch(base+'/science-test',{method:'POST',headers:{'x-science-test':'owned-isolated-fixture'},body:JSON.stringify(value)});const data=await r.json();assert.equal(r.status,200,JSON.stringify(data));return data;};
const {sessionId}=await request({op:'create',path:project}),opened=await request({op:'browser',session:sessionId,port:layout.port});
const beforeTurns=(await request({op:'calls'})).length;
await request({op:'seed',session:sessionId});
const bootstrap=new URL(opened.url);bootstrap.pathname='/';bootstrap.searchParams.delete('session');
const {chromium}=await import(process.env.SCIENCE_PLAYWRIGHT??'/home/crafy/.cache/ms-playwright-go/1.57.0/package/index.mjs');
const browser=await chromium.launch({headless:true,executablePath:process.env.SCIENCE_CHROMIUM??'/home/crafy/.cache/ms-playwright/chromium-1208/chrome-linux64/chrome',args:['--disable-background-networking']});
try {
  const context=await browser.newContext({viewport:{width:1440,height:1000}}),page=await context.newPage(),errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*',route=>new URL(route.request().url()).origin===base?route.continue():route.abort());
  await page.goto(bootstrap.href);await page.waitForTimeout(3000);
  const continueButton=page.getByRole('button',{name:'继续',exact:true});if(await continueButton.count())await continueButton.click();
  await page.getByText('Owned offline protocol fixture. Reply',{exact:true}).last().click();
  await page.waitForTimeout(1500);
  const serverButton=page.getByRole('button',{name:'服务器',exact:true});
  if(await serverButton.count()===0)throw Error('MAIN_CHAT_ENTRY_MISSING: '+(await page.locator('body').innerText()).slice(0,2000)+' ERRORS '+JSON.stringify(errors));
  await serverButton.click();
  const frame=page.frameLocator('iframe[title="Science · 服务器文件与终端"]');
  await frame.getByRole('listitem',{name:'文件 data.csv',exact:true}).click();
  await frame.locator('#preview-content table').waitFor();assert.match(await frame.locator('#preview-content table').innerText(),/7/);
  await frame.getByRole('button',{name:'连接当前服务器'}).click();
  await page.waitForFunction(()=>[...document.querySelectorAll('iframe')].some(f=>f.contentDocument?.querySelector('#terminal-status')?.textContent==='工作区'));
  await frame.locator('#terminal-screen .xterm-helper-textarea').focus();await page.keyboard.type("printf '__HOST_%s__\\n' 'PTY'");await page.keyboard.press('Enter');
  await page.waitForFunction(()=>[...document.querySelectorAll('iframe')].some(f=>f.contentDocument?.querySelector('#terminal-screen')?.textContent.includes('__HOST_PTY__')));
  const screenshot=process.env.SCIENCE_WORKSPACE_SCREENSHOT??'/tmp/science-workspace-main-chat.png';await page.screenshot({path:screenshot,fullPage:true});
  assert.deepEqual(errors,[]);assert.equal((await request({op:'calls'})).length-beforeTurns,1);
  console.log(JSON.stringify({status:'PASS',checks:['installed Client bundle boots without page errors','main chat Server action opens native sidebar','native sidebar previews server CSV','interactive PTY inside main-chat sidebar'],scriptedOfflineTurns:1,externalModelCalls:0,screenshot},null,2));
} finally {await browser.close();}
