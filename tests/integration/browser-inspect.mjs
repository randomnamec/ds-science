/** Inspect the actual DSH browser under a new ephemeral profile and loopback-only OS network policy. */
import { chromium } from '../../.phase1/upstream/apps/web/node_modules/playwright/index.mjs';
import { writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
const root=resolve(import.meta.dirname,'../..');
const response=await fetch('http://127.0.0.1:18971/phase1-control',{method:'POST',headers:{'x-phase1-test':'synthetic-local-only'},body:'{"op":"browser"}'});
const {url}=await response.json();
const browser=await chromium.launch({headless:true,executablePath:resolve(root,'.phase1/tools/bin/chrome-isolated'),args:['--disable-background-networking']});
try {
  const page=await browser.newPage({locale:'en-US',viewport:{width:1440,height:1080}});
  await page.route('**/*',route=>new URL(route.request().url()).hostname==='127.0.0.1'?route.continue():route.abort());
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto(url);await page.waitForTimeout(2500);
  if(await page.getByRole('button',{name:'Continue',exact:true}).isVisible()) await page.getByRole('button',{name:'Continue',exact:true}).click();
  console.log(await page.locator('a').evaluateAll(xs=>xs.map(x=>({text:x.textContent,href:x.getAttribute('href')}))));
  await writeFile(resolve(root,'audit/phase1/browser/initial.txt'),await page.locator('body').innerText());
  await page.screenshot({path:resolve(root,'audit/phase1/browser/initial.png')});
  console.log((await page.locator('body').innerText()).slice(0,12000));console.log('PAGE_ERRORS',errors);
}finally{await browser.close();}
