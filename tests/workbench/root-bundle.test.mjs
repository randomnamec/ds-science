import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const repository = JSON.parse(readFileSync(resolve(root, 'package.json'), 'utf8'));
const productRoot = resolve(root, 'packages/dsh-science-workbench');
const product = JSON.parse(readFileSync(resolve(productRoot, 'package.json'), 'utf8'));

test('repository root is an installable DSH bundle for the current product', () => {
  assert.equal(repository.name, product.name);
  assert.equal(repository.version, product.version);
  assert.equal(repository.description, product.description);
  assert.deepEqual(repository.peerDependencies, product.peerDependencies);
  assert.equal(
    repository.dsh?.bundle?.patch,
    './packages/dsh-science-workbench/cordis.patch.yml',
  );
  assert.ok(existsSync(resolve(root, repository.dsh.bundle.patch)));
  assert.ok(repository.files.includes('packages/dsh-science-workbench'));
});

test('repository bundle exposes the same runtime entrypoints as the release package', () => {
  assert.ok(repository.exports, 'repository exports are required');
  assert.ok(repository.bin, 'repository bins are required');
  for (const [name, target] of Object.entries(product.exports)) {
    const expected = name === './package.json'
      ? './package.json'
      : `./packages/dsh-science-workbench/${target.slice(2)}`;
    assert.equal(repository.exports[name], expected, `export ${name}`);
    assert.ok(existsSync(resolve(root, repository.exports[name])), `export target ${name}`);
  }
  for (const [name, target] of Object.entries(product.bin)) {
    const expected = `./packages/dsh-science-workbench/${target.slice(2)}`;
    assert.equal(repository.bin[name], expected, `bin ${name}`);
    assert.ok(existsSync(resolve(root, repository.bin[name])), `bin target ${name}`);
  }
});
