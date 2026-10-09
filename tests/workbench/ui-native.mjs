// Run against an installed DSH: node tests/workbench/ui-native.mjs /absolute/path/to/dsh/package.json
import assert from 'node:assert/strict';
import { realpathSync } from 'node:fs';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import * as ui from '../../packages/dsh-science-workbench/src/ui.mjs';

const require = createRequire(import.meta.url);
const runtime = createRequire(realpathSync(process.argv[2] ?? require.resolve('@deepseek-ai/dsh/package.json')));
const { Context } = await import(pathToFileURL(runtime.resolve('@deepseek-ai/cordis')));
const { default: WebServer } = await import(pathToFileURL(runtime.resolve('@deepseek-ai/dsh-host-webserver')));
const ctx = new Context();
const checks = [];
const record = name => checks.push({ name, status: 'PASS' });
let proxyCalls = 0;
for (const name of ui.inject.filter(name => name !== 'webServer')) {
  const value = name === 'connection'
    ? { authorizeIndex(req, res) {
      if (req.headers['x-science-ui-test'] === 'owned-fixture') return true;
      res.writeHead(401).end();
      return false;
    } }
    : name === 'scienceWorkbench'
      ? { plots: { shiny: { proxy(req, res) { proxyCalls++; res.end('PLOT_PROXY'); } } } }
      : {};
  ctx.provide(name, value);
}
try {
  await ctx.plugin(WebServer, { host: '127.0.0.1', port: 0 }).await();
  const base = `http://127.0.0.1:${ctx.webServer.port}`;
  const request = path => fetch(base + path, { headers: { 'x-science-ui-test': 'owned-fixture' } });
  const enabled = async () => {
    const page = await request('/science');
    assert.equal(page.status, 200);
    assert.match(await page.text(), /Science 研究工作区/);
    const plot = await request('/science/plots/test/');
    assert.equal(plot.status, 200);
    assert.equal(await plot.text(), 'PLOT_PROXY');
    const asset = await request('/science/workspace/client.js');
    assert.equal(asset.status, 200);
    assert.match(await asset.text(), /terminal-open/);
  };
  const disabled = async () => {
    assert.equal((await request('/science')).status, 404);
    assert.equal((await request('/science/plots/test/')).status, 404);
    assert.equal((await request('/science/workspace/client.js')).status, 404);
  };
  for (let cycle = 0; cycle < 3; cycle++) {
    const fiber = ctx.plugin(ui).ctx.fiber;
    await fiber.await();
    await enabled();
    assert.equal((await fetch(base + '/science')).status, 401);
    assert.equal((await fetch(base + '/science/workspace/client.js')).status, 401);
    await fiber.restart();
    await enabled();
    await fiber.dispose();
    await disabled();
  }
  assert.equal(proxyCalls, 6);
  record('three real Cordis enable/restart/disable cycles release all HTTP routes and retain authentication');

  const existing = ctx.webServer.register({ kind: 'exact', path: '/science', handler(req, res) { res.end('EXISTING_OWNER'); } });
  const failed = ctx.plugin(ui).ctx.fiber;
  await assert.rejects(failed.await(), /duplicate exact route "\/science"/);
  assert.equal(await (await request('/science')).text(), 'EXISTING_OWNER');
  assert.equal((await request('/science/plots/test/')).status, 404);
  assert.equal((await request('/science/workspace/client.js')).status, 404);
  record('failed activation rolls back the plot route and preserves the existing exact route');
  existing();
  await failed.restart();
  await enabled();
  await failed.dispose();
  await disabled();
  record('failed UI recovers after the conflicting owner releases its route');

  const plugin = {
    name: 'science-ui-failure-fixture', inject: ui.inject,
    apply(ctx) { ui.apply(ctx); throw new Error('OWNED_ACTIVATION_FAILURE'); },
  };
  const partial = ctx.plugin(plugin).ctx.fiber;
  await assert.rejects(partial.await(), /OWNED_ACTIVATION_FAILURE/);
  await disabled();
  await partial.dispose();
  record('failure after registration leaves no route registered');
} catch (error) {
  console.error('UI native regression failed:', error);
  throw error;
} finally {
  await ctx.fiber.dispose();
}
console.log(JSON.stringify({ runtime: 'DSH 0.2.0-rc.2 / Cordis 4.0.4', checks }, null, 2));
