import test from 'node:test';
import assert from 'node:assert/strict';
import { parseDistributions } from '../../packages/dsh-science-workbench/src/windows-runtime.mjs';
import { wslArgv } from '../../packages/dsh-science-workbench/src/compute/wsl.mjs';
import { schemas,validate } from '../../packages/dsh-science-workbench/src/contracts.mjs';

test('WSL discovery decodes UTF-16LE, BOM and CRLF without executing distro names',()=>{
  assert.deepEqual(parseDistributions(Buffer.from('\uFEFFUbuntu-24.04\r\nDebian\r\n','utf16le')),['Ubuntu-24.04','Debian']);
  assert.deepEqual(parseDistributions('Ubuntu-24.04\n--exec\nUbuntu;whoami\n'),['Ubuntu-24.04']);
});
test('WSL arguments select one distro and ordinary user without a shell',()=>{
  assert.deepEqual(wslArgv('Ubuntu-24.04','science'),['--distribution','Ubuntu-24.04','--user','science']);
  for(const name of ['--exec','Ubuntu 24.04','Ubuntu\n--exec','Ubuntu;id'])assert.throws(()=>wslArgv(name));
  for(const user of ['root','-root','user;id','a\nb'])assert.throws(()=>wslArgv('Ubuntu-24.04',user));
  validate(schemas['compute-backend-config'],{type:'wsl',paid:false,distribution:'Ubuntu-24.04',wsl_user:'science'});
});
