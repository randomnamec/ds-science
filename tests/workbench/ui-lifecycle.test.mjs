import test from 'node:test';
import assert from 'node:assert/strict';
import { apply } from '../../packages/dsh-science-workbench/src/ui.mjs';

function host() {
  const routes = new Map();
  const key = ({ kind, path }) => `${kind}:${path}`;
  const webServer = {
    register(route) {
      const id = key(route);
      if (routes.has(id)) throw new Error(`webserver: duplicate ${route.kind} route "${route.path}"`);
      routes.set(id, route);
      return () => routes.delete(id);
    },
  };
  function enable(scienceWorkbench) {
    const disposers = [];
    const dispose = () => { for (const release of disposers.splice(0).reverse()) release(); };
    const ctx = {
      webServer, scienceWorkbench,
      connection: { authorizeIndex: () => true },
      effect(setup) { disposers.push(setup()); },
    };
    try { apply(ctx); } catch (error) { dispose(); throw error; }
    return dispose;
  }
  return { routes, webServer, enable };
}

test('UI disable and re-enable release all routes and use the current plot service', async () => {
  const { routes, enable } = host();
  const proxies = [];
  for (let generation = 0; generation < 3; generation++) {
    const dispose = enable({ plots: { shiny: { proxy: () => proxies.push(generation) } } });
    assert.equal(routes.size, 4);
    const headers = {};
    let html;
    await routes.get('exact:/science').handler({ url: '/science' }, {
      setHeader(name, value) { headers[name] = value; },
      end(value) { html = value; },
    });
    assert.match(html, /Science 研究工作区/);
    assert.equal(headers['Cache-Control'], 'no-store');
    await routes.get('prefix:/science/plots').handler({}, {});
    dispose();
    assert.equal(routes.size, 0, 'disabled UI must leave no routes behind');
  }
  assert.deepEqual(proxies, [0, 1, 2]);
});

test('failed exact route activation releases the plot route and preserves its existing owner', () => {
  const { routes, webServer, enable } = host();
  const existing = { kind: 'exact', path: '/science', handler() {} };
  const releaseExisting = webServer.register(existing);
  assert.throws(() => enable({}), /duplicate exact route "\/science"/);
  assert.equal(routes.size, 1);
  assert.equal(routes.get('exact:/science'), existing);
  releaseExisting();
  const dispose = enable({});
  assert.equal(routes.size, 4, 'activation must succeed after the conflict is removed');
  dispose();
  assert.equal(routes.size, 0);
});

test('failed plot route activation preserves its existing owner without registering the workbench', () => {
  const { routes, webServer, enable } = host();
  const existing = { kind: 'prefix', path: '/science/plots', handler() {} };
  const releaseExisting = webServer.register(existing);
  assert.throws(() => enable({}), /duplicate prefix route "\/science\/plots"/);
  assert.equal(routes.size, 1);
  assert.equal(routes.get('prefix:/science/plots'), existing);
  releaseExisting();
  const dispose = enable({});
  dispose();
  assert.equal(routes.size, 0);
});

test('runtime route follows UI lifecycle and a conflicting runtime owner survives failed activation', () => {
  const {routes,webServer,enable}=host();
  for(let generation=0;generation<2;generation++){
    const dispose=enable({runtime:{}});
    assert.equal(routes.size,5);
    assert.ok(routes.has('prefix:/science/runtime'));
    assert.ok(routes.has('prefix:/science/canvas'));
    dispose();assert.equal(routes.size,0);
  }
  const existing={kind:'prefix',path:'/science/runtime',handler(){}};
  const release=webServer.register(existing);
  assert.throws(()=>enable({runtime:{}}),/duplicate prefix route/);
  assert.equal(routes.size,1);assert.equal(routes.get('prefix:/science/runtime'),existing);
  release();
});
