import {chromium} from '/Users/sam/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs';
import {readFileSync,writeFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const {session,port}=JSON.parse(readFileSync('audit/workbench/demo/session.json'));const base=`http://127.0.0.1:${port}`;
const response=await fetch(base+'/science-test',{method:'POST',headers:{'x-science-test':'owned-isolated-fixture'},body:JSON.stringify({op:'browser',session,port})});const {url}=await response.json();const auth=new URL(url);auth.pathname='/';auth.searchParams.delete('session');
const browser=await chromium.launch({headless:true,executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-background-networking']});
const page=await browser.newPage({viewport:{width:1440,height:1080},locale:'zh-CN'});const errors=[];page.on('pageerror',e=>errors.push(e.message));
await page.route('**/*',route=>new URL(route.request().url()).origin===base?route.continue():route.abort());
try{
 await page.goto(auth.href);await page.goto(base+'/science?session='+session);await page.waitForSelector('article img');
 assert.ok(await page.locator('article img').first().evaluate(img=>img.complete&&img.naturalWidth>0));
 await page.locator('[data-filter="artifact"]').click();assert.equal(await page.locator('article[data-kind="run"]:visible').count(),0);assert.ok(await page.locator('article[data-kind="artifact"]:visible').count()>=4);
 await page.screenshot({path:'audit/workbench/demo/workbench.png',fullPage:true});
 await page.locator('[data-filter="memory"]').click();await Promise.all([page.waitForResponse(r=>r.request().method()==='POST'&&r.url().includes('/science')),page.getByRole('button',{name:'保存并确认'}).click()]);await page.locator('article[data-kind="memory"] .badge.good').waitFor();assert.ok((await page.locator('body').innerText()).includes('CONFIRMED'));
 await page.reload();assert.ok((await page.locator('body').innerText()).includes('CONFIRMED'));
 await page.setViewportSize({width:390,height:844});await page.screenshot({path:'audit/workbench/demo/workbench-mobile.png',fullPage:true});
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),true);
 assert.deepEqual(errors,[]);writeFileSync('audit/workbench/browser.json',JSON.stringify({status:'PASS',browser:'isolated Chrome via Playwright',checks:['authenticated live page','PNG renders','artifact filter','user memory confirmation','confirmation survives reload','390px responsive width','no page errors'],externalModel:'NOT_RUN',session,screenshots:['demo/workbench.png','demo/workbench-mobile.png']},null,2));console.log('PASS browser UI, memory persistence and responsive layout');
}finally{await browser.close();}
