// Verify the installed help gallery in DSH's real conversation header and sidebar.
// SCIENCE_WORKBENCH_TEST_LAYOUT=/absolute/layout.json node tests/workbench/usage-help-host-browser.mjs
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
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
const seedText='Owned user guide '+Date.now()+'.';
await request({op:'seed',session:sessionId,text:seedText});
const opened=await request({op:'browser',session:sessionId,port:layout.port});
const bootstrap=new URL(opened.url);bootstrap.pathname='/';bootstrap.searchParams.delete('session');
const {chromium}=await import(process.env.SCIENCE_PLAYWRIGHT??'/home/crafy/.cache/ms-playwright-go/1.57.0/package/index.mjs');
const browser=await chromium.launch({headless:true,executablePath:process.env.SCIENCE_CHROMIUM??'/home/crafy/.cache/ms-playwright/chromium-1208/chrome-linux64/chrome',args:['--disable-background-networking']});
const ids=['rnaseq','single-cell','spatial','epigenetics','plotting','reconstruction','report'];
const titles={
  en:['Transcriptomics','Single-cell sequencing','Spatial transcriptomics','Epigenetic analysis','Plotting & refinement','Figure reconstruction','Interpretation reports'],
  zh:['转录组分析','单细胞测序分析','空间转录组','各类表观遗传分析','各类生物信息学图像绘图与调整','复现好图','生成解读报告'],
};
const screenshot=process.env.SCIENCE_HELP_SCREENSHOT??'/tmp/science-help-gallery-en.png';
try {
  const context=await browser.newContext({viewport:{width:1440,height:1000},permissions:['clipboard-read','clipboard-write']});
  const page=await context.newPage(),errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.route('**/*',route=>new URL(route.request().url()).origin===base?route.continue():route.abort());
  await page.goto(bootstrap.href);await page.waitForTimeout(3000);
  const continueButton=page.getByRole('button',{name:'继续',exact:true});
  if(await continueButton.count())await continueButton.click();
  const guideButton=page.getByRole('button',{name:'User guide',exact:true});
  await guideButton.waitFor();
  assert.equal(await guideButton.locator('span').innerText(),'User guide');
  // DSH may retain a blank Session on its welcome screen. A global panel has
  // no mounted conversation, so it exercises the session-free preview.
  await page.getByRole('button',{name:'插件',exact:true}).click();
  const initialRecords=await request({op:'snapshot',session:sessionId});
  await guideButton.focus();await page.keyboard.press('Enter');
  const preview=page.getByRole('dialog',{name:'User guide',exact:true});await preview.waitFor();
  assert.equal(await preview.locator('.science-help-card').count(),7,'guide is available before selecting a conversation');
  await preview.locator('[data-workflow="rnaseq"]').click();
  assert.equal(await preview.getByRole('button',{name:'Learn with AI · real-data lesson',exact:true}).isDisabled(),true);
  await preview.getByText('Open a conversation to start this AI lesson.',{exact:true}).waitFor();
  assert.equal(await preview.locator('iframe').count(),0);
  await page.screenshot({path:screenshot.replace(/\.png$/,'-welcome.png'),fullPage:true});
  await page.keyboard.press('Escape');await preview.waitFor({state:'hidden'});
  assert.equal(await guideButton.evaluate(button=>document.activeElement===button),true,'closing restores focus to the guide entry');
  await guideButton.click();await preview.waitFor();
  await preview.getByRole('button',{name:'Close user guide',exact:true}).click();await preview.waitFor({state:'hidden'});
  assert.equal((await request({op:'calls'})).length,initialCalls+1,'browsing before a conversation makes no extra model call');
  assert.deepEqual(await request({op:'snapshot',session:sessionId}),initialRecords);
  await page.getByText(seedText,{exact:true}).click();
  await page.getByText(/已完成，用时/).waitFor();
  const beforeCalls=(await request({op:'calls'})).length;
  assert.equal(beforeCalls-initialCalls,1);
  const beforeRecords=await request({op:'snapshot',session:sessionId});
  const helpButton=page.getByRole('button',{name:'How to use',exact:true});
  await helpButton.waitFor();
  assert.equal(await helpButton.evaluate(button=>getComputedStyle(button).fontSize),'12px');
  await guideButton.focus();await page.keyboard.press('Enter');
  const help=page.locator('.science-help');await help.waitFor();
  assert.equal(await preview.isVisible(),false,'a selected conversation uses its native right sidebar');
  assert.equal(await help.getAttribute('lang'),'en','a fresh browser defaults to English');
  assert.equal(await help.getByRole('heading',{name:'How to use',exact:true}).count(),1);
  assert.equal(await help.getByRole('navigation',{name:'Analysis workflows'}).getByRole('button').count(),7);
  await page.waitForFunction(()=>[...document.querySelectorAll('.science-help-gallery img')].length===7&&[...document.querySelectorAll('.science-help-gallery img')].every(image=>image.complete&&image.naturalWidth>0));
  assert.deepEqual(await help.locator('.science-help-gallery h3').allTextContents(),titles.en);
  assert.equal(await help.locator('.science-help-gallery').evaluate(element=>getComputedStyle(element).gridTemplateColumns.split(' ').length),2);
  assert.equal(await help.locator('.science-help-language').evaluate(element=>element.getBoundingClientRect().left-element.closest('.science-help').getBoundingClientRect().left<32),true);
  const hashes=[];
  for(const id of ids) {
    const asset='/science/workspace/help-covers/'+id+'.png';
    const response=await context.request.get(base+asset);assert.equal(response.status(),200);
    assert.match(response.headers()['content-type'],/^image\/png/);
    const body=await response.body(),source=readFileSync(new URL('../../packages/dsh-science-workbench/src/workspace/help-covers/'+id+'.png',import.meta.url));
    assert.deepEqual(body,source,'installed cover must match source: '+id);
    hashes.push(createHash('sha256').update(body).digest('hex'));
    assert.ok([401,403].includes((await fetch(base+asset,{redirect:'manual'})).status),'cover requires DSH authentication');
  }
  assert.equal(new Set(hashes).size,7,'each analysis has its own generated illustration');
  assert.equal((await context.request.get(base+'/science/workspace/help-covers/unknown.png')).status(),404);
  await page.screenshot({path:screenshot,fullPage:true});
  for(const language of ['en','zh']) {
    if(language==='zh') {
      await help.locator('.science-help-language').getByRole('button',{name:'中文',exact:true}).click();
      assert.equal(await help.getAttribute('lang'),'zh');
      await page.getByRole('button',{name:'如何使用',exact:true}).waitFor();
      await page.getByRole('button',{name:'使用指南',exact:true}).waitFor();
      await page.getByText('Science · 如何使用',{exact:true}).first().waitFor();
      assert.equal(await help.getByRole('status').innerText(),'','changing language clears copy feedback');
      await help.getByRole('button',{name:'全部分析场景',exact:true}).click();
      await page.screenshot({path:screenshot.replace(/\.png$/,'-zh.png'),fullPage:true});
    }
    for(let index=0;index<ids.length;index++) {
      await help.locator('[data-workflow="'+ids[index]+'"]').click();
      const title=titles[language][index],detail=help.getByRole('region',{name:title,exact:true});await detail.waitFor();
      const headings=language==='en'?['Prompt','Data & inputs','Tools & methods','Deliverables']:['提示词','数据与材料','可用工具与方法','预期产物'];
      for(const name of headings)assert.equal(await detail.getByRole('heading',{name,exact:true}).count(),1);
      assert.equal(await detail.locator('.science-help-tools li').count(),3);
      const prompt=detail.getByRole('textbox'),text=await prompt.inputValue();
      assert.ok(text.includes('<')&&text.length>100);
      if(language==='en')assert.match(text,/^(Analyze|Plot|Recreate|Create) /);
      else assert.match(text,/^请/);
      await detail.getByRole('button',{name:language==='en'?'Copy prompt':'复制提示词',exact:true}).click();
      await page.waitForFunction(()=>/^Copied|^已复制/.test(document.querySelector('.science-help [role="status"]')?.textContent??''));
      assert.equal(await page.evaluate(()=>navigator.clipboard.readText()),text);
      if(index===0&&language==='en')await page.screenshot({path:screenshot.replace(/\.png$/,'-detail.png'),fullPage:true});
      if(index<ids.length-1)await detail.getByRole('button',{name:language==='en'?'All workflows':'全部分析场景',exact:true}).click();
    }
  }
  await page.reload();
  await page.getByRole('button',{name:'如何使用',exact:true}).waitFor();
  await page.getByRole('button',{name:'使用指南',exact:true}).click();await help.waitFor();
  assert.equal(await help.getAttribute('lang'),'zh','language preference survives reload');
  await help.locator('.science-help-language').getByRole('button',{name:'English',exact:true}).click();
  assert.equal(await help.getAttribute('lang'),'en');
  await page.getByRole('button',{name:'How to use',exact:true}).waitFor();
  await page.getByRole('button',{name:'User guide',exact:true}).waitFor();
  await help.locator('[data-workflow="rnaseq"]').click();
  await page.evaluate(()=>Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async()=>{throw Error('CLIPBOARD_DENIED');}}}));
  await help.getByRole('button',{name:'Copy prompt',exact:true}).click();
  await page.waitForFunction(()=>document.querySelector('.science-help [role="status"]')?.textContent.includes('Ctrl+C'));
  assert.equal(await help.getByRole('textbox').evaluate(input=>input.selectionStart===0&&input.selectionEnd===input.value.length&&document.activeElement===input),true);
  await help.getByRole('button',{name:'All workflows',exact:true}).click();
  await page.getByRole('button',{name:'服务器',exact:true}).click();
  await page.frameLocator('iframe[title="Science · 服务器文件与终端"]').locator('#workspace-files').waitFor();
  await helpButton.click();await help.waitFor();await helpButton.click();
  assert.equal(await page.locator('.science-help').count(),1);
  await page.getByRole('button',{name:'收起侧边栏',exact:true}).click();
  await page.locator('.science-guide-navigation[data-wide=false]').waitFor();
  assert.equal(await guideButton.locator('span').count(),0,'collapsed sidebar keeps the book icon and accessible label');
  await page.getByRole('button',{name:'服务器',exact:true}).click();
  await guideButton.click();await help.waitFor();
  assert.equal(await help.count(),1,'collapsed guide reuses the native help tab');
  await page.screenshot({path:screenshot.replace(/\.png$/,'-collapsed.png'),fullPage:true});
  await page.getByRole('button',{name:'打开侧边栏',exact:true}).click();
  await page.locator('.science-guide-navigation[data-wide=true]').waitFor();
  const lightColor=await help.evaluate(element=>getComputedStyle(element).color);
  await page.evaluate(()=>document.body.setAttribute('data-ds-dark-theme',''));
  assert.notEqual(await help.evaluate(element=>getComputedStyle(element).color),lightColor);
  await page.screenshot({path:screenshot.replace(/\.png$/,'-dark.png'),fullPage:true});
  await page.evaluate(()=>document.body.removeAttribute('data-ds-dark-theme'));
  await page.setViewportSize({width:390,height:844});await help.waitFor();
  assert.equal(await help.evaluate(element=>element.scrollWidth<=element.clientWidth),true);
  assert.equal(await help.locator('.science-help-gallery').evaluate(element=>getComputedStyle(element).gridTemplateColumns.split(' ').length),1);
  await page.screenshot({path:screenshot.replace(/\.png$/,'-mobile.png'),fullPage:true});
  await help.locator('.science-help-language').getByRole('button',{name:'中文',exact:true}).click();
  await help.locator('[data-workflow="plotting"]').click();
  assert.equal(await help.getByRole('textbox').evaluate(element=>element.getBoundingClientRect().width<=element.parentElement.clientWidth),true);
  assert.equal(await help.evaluate(element=>element.scrollWidth<=element.clientWidth),true);
  await page.screenshot({path:screenshot.replace(/\.png$/,'-mobile-detail.png'),fullPage:true});
  assert.deepEqual(errors,[]);
  assert.equal((await request({op:'calls'})).length,beforeCalls,'help must not call a model');
  assert.deepEqual(await request({op:'snapshot',session:sessionId}),beforeRecords,'help must not submit analyses or change research records');
  console.log(JSON.stringify({status:'PASS',checks:['persistent sidebar entry and keyboard activation before a conversation','preview closes with Escape/button and restores focus','native conversation tab from the sidebar and existing header','collapsed book icon and expanded label','English default and upper-left language control','seven distinct authenticated bundled cover images','English and Chinese prompts, data and tools','language persistence and live sidebar/header/tab translation','clipboard success and denied-access fallback','server tab, repeated help opening, dark theme and mobile layout','no errors, model calls or research mutations from help'],scriptedOfflineTurns:1,externalModelCalls:0,screenshot},null,2));
} finally {await browser.close();}
