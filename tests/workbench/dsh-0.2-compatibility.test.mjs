import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const readJson = path => JSON.parse(readFileSync(resolve(root, path), 'utf8'));
const repository = readJson('package.json');
const product = readJson('packages/dsh-science-workbench/package.json');
const driver = readJson('tests/workbench/driver/package.json');

const hostVersion = '0.2.1-rc.3';
const dshPeers = [
  '@deepseek-ai/dsh-agent-preset',
  '@deepseek-ai/dsh-persona',
  '@deepseek-ai/dsh-llm',
  '@deepseek-ai/dsh-mcp-client',
];

test('current candidate targets DSH 0.2.1-rc.3 without a compatibility exemption', () => {
  assert.equal(product.version, repository.version);
  assert.match(product.version, /^0\.10\.0-dev\.\d+$/);
  assert.equal(product.engines?.dsh, hostVersion);
  assert.equal(repository.engines?.dsh, hostVersion);
  for (const name of dshPeers) {
    assert.equal(product.peerDependencies?.[name], hostVersion, name);
    assert.equal(repository.peerDependencies?.[name], hostVersion, name);
  }
  assert.equal(product.peerDependencies?.['@deepseek-ai/cordis'], '4.0.5');
  assert.equal(repository.peerDependencies?.['@deepseek-ai/cordis'], '4.0.5');
});

test('credential-free native test driver targets the same DSH runtime', () => {
  assert.equal(driver.peerDependencies?.['@deepseek-ai/dsh-llm'], hostVersion);
  assert.equal(driver.peerDependencies?.['@deepseek-ai/cordis'], '4.0.5');
});
