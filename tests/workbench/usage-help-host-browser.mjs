// Verify the installed client in DSH's real conversation header and right sidebar.
// SCIENCE_WORKBENCH_TEST_LAYOUT=/absolute/layout.json node tests/workbench/usage-help-host-browser.mjs
import assert from 'node:assert/strict';
import { readFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';

const layout=JSON.parse(readFileSync(process.env.SCIENCE_WORKBENCH_TEST_LAYOUT,'utf8'));
const base='http://127.0.0.1:'+layout.port;
const project=join(layout.area,'project','usage-help-browser');mkdirSync(project,{recursive:true});
const request=async value=>{
  const response=await fetch(base+'/science-test',{method:'POST',headers:{'x-science-test':'owned-isolated-fixture'},body:JSON.stringify(value)});
  const data=await response.json();assert.equal(response.status,200,JSON.stringify(data));return data;
};
const {sessionId}=await request({op:'create',path:project});
const initialCalls=(await request({op:'calls'})).length;
await request({op:'seed',session:sessionId});
const opened=await request({op:'browser',session:sessionId,port:layout.port});
const bootstrap=new URL(opened.url);bootstrap.pathname='/';bootstrap.searchParams.delete('session');
const {chromium}=await import(process.env.SCIENCE_PLAYWRIGHT??'/home/crafy/.cache/ms-playwright-go/1.57.0/package/index.mjs');
const browser=await chromium.launch({headless:true,executablePath:process.env.SCIENCE_CHROMIUM??'/home/crafy/.cache/ms-playwright/chromium-1208/chrome-linux64/chrome',args:['--disable-background-networking']});
const titles=['转录组分析','单细胞测序分析','空间转录组','各类表观遗传分析','各类生物信息学图像绘图与调整','复现好图','生成解读报告'];
const screenshot=process.env.SCIENCE_HELP_SCREENSHOT??'/tmp/science-usage-help-desktop.png';
try {
  const context=await browser.newContext({viewport:{width:1440,height:1000},permissions:['clipboard-read','clipboard-write']});
  const page=await context.newPage(),errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.route('**/*',route=>new URL(route.request().url()).origin===base?route.continue():route.abort());
  await page.goto(bootstrap.href);await page.waitForTimeout(3000);
  const continueButton=page.getByRole('button',{name:'继续',exact:true});
  if(await continueButton.count())await continueButton.click();
  await page.getByText('Owned offline protocol fixture. Reply',{exact:true}).last().click();
  // Seed queues a turn; wait for it to finish before measuring effects from help.
  await page.getByText(/已完成，用时/).waitFor();
  const beforeCalls=(await request({op:'calls'})).length;
  assert.equal(beforeCalls-initialCalls,1);
  const beforeRecords=await request({op:'snapshot',session:sessionId});
  const helpButton=page.getByRole('button',{name:'如何使用',exact:true});
  await helpButton.waitFor();
  assert.equal(await helpButton.evaluate(button=>getComputedStyle(button).fontSize),'12px');
  await helpButton.focus();await page.keyboard.press('Enter');
  const help=page.locator('.science-help');await help.waitFor();
  const categories=help.getByRole('navigation',{name:'使用示例分类'});
  assert.equal(await categories.getByRole('button').count(),7);
  for(const title of titles) {
    const category=categories.getByRole('button',{name:title,exact:true});await category.click();
    assert.equal(await category.getAttribute('aria-pressed'),'true');
    assert.equal(await categories.locator('[aria-pressed="true"]').count(),1);
    const detail=help.getByRole('region',{name:title,exact:true});await detail.waitFor();
    for(const heading of ['准备材料','示例提问','预期产物'])assert.equal(await detail.getByRole('heading',{name:heading,exact:true}).count(),1);
    const prompt=detail.getByRole('textbox',{name:title+'示例提问',exact:true});
    const text=await prompt.inputValue();assert.ok(text.includes('<'));assert.ok(text.length>100);
    await detail.getByRole('button',{name:'复制示例',exact:true}).click();
    await page.waitForFunction(()=>document.querySelector('.science-help [role="status"]')?.textContent.startsWith('已复制'));
    assert.equal(await page.evaluate(()=>navigator.clipboard.readText()),text);
  }
  // Denied / unavailable clipboard access must keep the prompt selectable and explain manual copying.
  await page.evaluate(()=>Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async()=>{throw Error('CLIPBOARD_DENIED');}}}));
  await help.getByRole('button',{name:'复制示例',exact:true}).click();
  await page.waitForFunction(()=>document.querySelector('.science-help [role="status"]')?.textContent.includes('Ctrl+C'));
  assert.equal(await help.getByRole('textbox').evaluate(input=>input.selectionStart===0&&input.selectionEnd===input.value.length&&document.activeElement===input),true);
  await categories.getByRole('button',{name:titles[0],exact:true}).click();
  assert.equal(await help.getByRole('status').innerText(),'');
  // The existing server tab continues to work, and repeated help entry opens reuse one body.
  await page.getByRole('button',{name:'服务器',exact:true}).click();
  await page.frameLocator('iframe[title="Science · 服务器文件与终端"]').locator('#workspace-files').waitFor();
  await helpButton.click();await help.waitFor();await helpButton.click();
  assert.equal(await page.locator('.science-help').count(),1);
  await page.screenshot({path:screenshot,fullPage:true});
  const lightColor=await help.evaluate(element=>getComputedStyle(element).color);
  await page.evaluate(()=>document.body.setAttribute('data-ds-dark-theme',''));
  assert.notEqual(await help.evaluate(element=>getComputedStyle(element).color),lightColor);
  await page.screenshot({path:screenshot.replace(/\.png$/,'-dark.png'),fullPage:true});
  await page.evaluate(()=>document.body.removeAttribute('data-ds-dark-theme'));
  // On narrow screens DSH overlays the open sidebar above the chat header.
  await page.setViewportSize({width:390,height:844});await help.waitFor();
  assert.equal(await help.evaluate(element=>element.scrollWidth<=element.clientWidth),true);
  await categories.getByRole('button',{name:titles[4],exact:true}).click();
  assert.equal(await help.getByRole('textbox').evaluate(element=>element.getBoundingClientRect().width<=element.parentElement.clientWidth),true);
  await page.screenshot({path:screenshot.replace(/\.png$/,'-mobile.png'),fullPage:true});
  assert.deepEqual(errors,[]);
  assert.equal((await request({op:'calls'})).length,beforeCalls,'browsing/copying help must not call a model');
  assert.deepEqual(await request({op:'snapshot',session:sessionId}),beforeRecords,'help must not submit analyses or change research records');
  console.log(JSON.stringify({status:'PASS',checks:['native header link and keyboard activation','seven categories and complete examples','clipboard copy and denied-access fallback','existing server tab and repeated help opening','host dark theme and 390px layout','no page errors, model calls or research mutations from help'],scriptedOfflineTurns:1,externalModelCalls:0,screenshot},null,2));
} finally {await browser.close();}
