// Owned native installation fixture; never installs into the user's profile.
import assert from 'node:assert/strict';
import {readFileSync,mkdirSync} from 'node:fs';
import {join} from 'node:path';

const layout=JSON.parse(readFileSync(process.env.SCIENCE_WORKBENCH_TEST_LAYOUT,'utf8')),base='http://127.0.0.1:'+layout.port;
const afterRestart=process.env.SCIENCE_UPDATE_AFTER_RESTART==='1',packageFile=process.env.SCIENCE_UPDATE_PACKAGE;
const project=join(layout.area,'project','plugin-update-browser');mkdirSync(project,{recursive:true});
const request=async value=>{const res=await fetch(base+'/science-test',{method:'POST',headers:{'x-science-test':'owned-isolated-fixture'},body:JSON.stringify(value)});const data=await res.json();assert.equal(res.status,200,JSON.stringify(data));return data;};
const {sessionId}=await request({op:'create',path:project});
const recordsBefore=await request({op:'snapshot',session:sessionId}),callsBefore=(await request({op:'calls'})).length;
await request({op:'update-fixture',failCheck:!afterRestart,packageFile});
const {url}=await request({op:'browser',session:sessionId,port:layout.port});const bootstrap=new URL(url);bootstrap.pathname='/';bootstrap.searchParams.delete('session');
const {chromium}=await import(process.env.SCIENCE_PLAYWRIGHT??'/home/crafy/.cache/ms-playwright-go/1.57.0/package/index.mjs');
const browser=await chromium.launch({headless:true,executablePath:process.env.SCIENCE_CHROMIUM??'/home/crafy/.cache/ms-playwright/chromium-1208/chrome-linux64/chrome',args:['--disable-background-networking']});
const screenshot=process.env.SCIENCE_UPDATE_SCREENSHOT??'/tmp/science-plugin-update.png';
try {
  const context=await browser.newContext({viewport:{width:1440,height:1000}}),page=await context.newPage(),errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.route('**/*',route=>new URL(route.request().url()).origin===base?route.continue():route.abort());
  await page.goto(bootstrap.href);await page.waitForTimeout(2000);
  const continueButton=page.getByRole('button',{name:'继续',exact:true});if(await continueButton.count())await continueButton.click();
  await page.getByRole('button',{name:'User guide',exact:true}).click();
  const panel=page.locator('.science-update-panel');await panel.waitFor();
  if(afterRestart) {
    await page.locator('.science-update-panel[data-status=CURRENT]').waitFor();
    const state=await request({op:'update-state'});assert.equal(state.state.current.version,'0.10.0-dev.12');assert.equal(state.nativeUpdateCalls,0);
    assert.ok(state.bundles.some(item=>item.version==='0.10.0-dev.12'&&item.enabled));
    assert.match(readFileSync(join(layout.area,'dsh-home/profiles',layout.profile,'node_modules/dsh-science-workbench/src/updates/fixture-version.txt'),'utf8'),/OWNED_NATIVE_UPDATE_FIXTURE/);
    console.log(JSON.stringify({status:'PASS',scope:'NATIVE_RESTART_ACTIVATES_INSTALLED_FIXTURE',current:state.state.current.version,extraInstalls:state.nativeUpdateCalls}));
  } else {
    await panel.getByText('Could not check for updates.',{exact:false}).waitFor();assert.equal((await request({op:'update-state'})).nativeUpdateCalls,0);
    await request({op:'update-fixture',packageFile,failInstall:true});
    await panel.getByRole('button',{name:'Check for updates',exact:true}).click();
    await page.getByRole('button',{name:'Update Science Workbench',exact:true}).waitFor();assert.match(await panel.innerText(),/0\.10\.0-dev\.11.*0\.10\.0-dev\.12/);
    const boot=await (await context.request.get(base+'/science/workspace/updates')).json();
    assert.ok([401,403].includes((await fetch(base+'/science/workspace/updates',{redirect:'manual'})).status));
    for(const [body,origin,status] of [[{action:'update',revision:boot.latest.revision,csrf:'wrong'},base,403],[{action:'update',revision:boot.latest.revision,csrf:boot.csrf},'https://invalid.example',403],[{action:'update',revision:'a'.repeat(40),csrf:boot.csrf},base,409]]){
      assert.equal((await context.request.post(base+'/science/workspace/updates',{headers:{Origin:origin},data:body})).status(),status);
    }
    assert.equal((await request({op:'update-state'})).updateCalls.length,0);
    await page.screenshot({path:screenshot,fullPage:true});
    await page.locator('.science-help-language').getByRole('button',{name:'中文',exact:true}).click();
    await panel.getByRole('button',{name:'立即更新',exact:true}).waitFor();await page.getByRole('button',{name:'更新 Science Workbench',exact:true}).waitFor();
    await page.getByRole('button',{name:'收起侧边栏',exact:true}).click();
    await page.locator('.science-update-navigation[data-wide=false]').waitFor();
    await page.getByRole('button',{name:'更新 Science Workbench',exact:true}).click();
    await panel.getByText('更新失败，请检查更新后重试。',{exact:true}).waitFor();assert.equal((await request({op:'update-state'})).nativeUpdateCalls,0);
    await request({op:'update-fixture',packageFile});
    await panel.getByRole('button',{name:'检查更新',exact:true}).click();
    const update=page.getByRole('button',{name:'更新 Science Workbench',exact:true});await update.waitFor();
    await page.route('**/science/workspace/updates',async route=>{
      if(route.request().method()==='POST'){await route.fetch();await route.abort('failed');}
      else await route.continue();
    });
    await update.evaluate(button=>{button.click();button.click();});
    await panel.getByText('更新状态暂不可用，请先查询状态再重试。',{exact:true}).waitFor();
    await panel.getByText('更新已安装，重启 DSH 后启用新版本。',{exact:true}).waitFor({timeout:90000});
    const state=await request({op:'update-state'});assert.equal(state.state.status,'RESTART_REQUIRED');assert.equal(state.state.current.version,'0.10.0-dev.11');
    assert.equal(state.reloaded.status,'RESTART_REQUIRED');assert.equal(state.reloaded.current.version,'0.10.0-dev.11','the persisted receipt keeps pending activation honest across a service reload');
    assert.equal(state.updateCalls.length,2,'one deliberate failure and one retry; rapid repeat click does not reinstall');assert.equal(state.nativeUpdateCalls,1);
    assert.ok(state.updateCalls.every(call=>call.spec==='git+https://github.com/randomnamec/ds-science.git#'+'b'.repeat(40)&&call.enabled));
    assert.ok(state.bundles.some(item=>item.version==='0.10.0-dev.12'&&item.enabled),'native manager observes the new installed package');
    assert.match(readFileSync(join(layout.area,'dsh-home/profiles',layout.profile,'node_modules/dsh-science-workbench/src/updates/fixture-version.txt'),'utf8'),/OWNED_NATIVE_UPDATE_FIXTURE/);
    await page.screenshot({path:screenshot.replace(/\.png$/,'-installed.png'),fullPage:true});
    await page.reload();await page.getByRole('button',{name:'使用指南',exact:true}).click();
    await page.locator('.science-update-panel[data-status=RESTART_REQUIRED]').waitFor();
    assert.equal((await request({op:'update-state'})).nativeUpdateCalls,1);
    await page.evaluate(()=>document.body.setAttribute('data-ds-dark-theme',''));await page.setViewportSize({width:390,height:844});
    assert.equal(await panel.evaluate(element=>element.scrollWidth<=element.clientWidth),true);await page.screenshot({path:screenshot.replace(/\.png$/,'-dark-mobile.png'),fullPage:true});
    console.log(JSON.stringify({status:'PASS',scope:'NATIVE_DSH_LOCAL_PACKAGE_UPGRADE_WITH_OFFLINE_DISCOVERY_AND_PINNED_SPEC_ADAPTER',checks:['read-only automatic check and failure recovery','English/Chinese prompt and collapsed icon','authenticated API, origin, CSRF and fixed target','native package installation after click','rapid double click submits once','explicit failure and manual retry','lost response reconciles without resubmitting installation','persisted activation receipt survives service and browser reload','dark mobile layout','no model calls or research changes'],nativeInstalls:state.nativeUpdateCalls,screenshot}));
  }
  assert.deepEqual(errors,[]);assert.equal((await request({op:'calls'})).length,callsBefore);assert.deepEqual(await request({op:'snapshot',session:sessionId}),recordsBefore);
}finally {await browser.close();}
