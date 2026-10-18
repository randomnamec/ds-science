import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { terminalArgv, nativeEnvironment, portableRelative, pythonExecutable, localRuntimeDefaults, windows } from '../../packages/dsh-science-workbench/src/platform.mjs';
import { relativePath } from '../../packages/dsh-science-workbench/src/workspace/service.mjs';
import { safeOutput, workspaceBoundary } from '../../packages/dsh-science-workbench/src/compute/policy.mjs';
import { kdenseSummaries } from '../../packages/dsh-science-workbench/src/kdense.mjs';

test('portable paths accept Unicode and spaces and reject drive/device/ADS traversal',()=>{
  for(const path of ['结果/分析 1.json','data/file.tsv']) {assert.equal(relativePath(path),path);assert.equal(safeOutput(path),path);}
  for(const path of ['C:/outside','C:outside','//server/share','../outside','a/../b','a\\..\\b','a:file','NUL','con.txt','a/b.','a/b ','a\0b']) {
    assert.equal(portableRelative(path),false,path);assert.throws(()=>relativePath(path));assert.throws(()=>safeOutput(path));
  }
  assert.equal(relativePath(''),'');
});
test('policy data stays outside projects with native separators',()=>{
  const root=mkdtempSync(join(tmpdir(),'science 中文 '));
  try {const project=join(root,'project');mkdirSync(project);const state=join(root,'state');mkdirSync(state);
    workspaceBoundary(state,project);assert.throws(()=>workspaceBoundary(project,root));
  } finally {rmSync(root,{recursive:true,force:true});}
});
test('native executable selection and RPC environment exclude secrets',async()=>{
  process.env.SCIENCE_TEST_SECRET='excluded';assert.equal(nativeEnvironment().SCIENCE_TEST_SECRET,undefined);
  const argv=await terminalArgv(async name=>name);
  assert.ok(windows?argv[0].endsWith('pwsh.exe'):argv[0]==='/bin/bash');
  if(windows)assert.ok(localRuntimeDefaults().executables.includes(pythonExecutable()));
});
test('skill library resolves on native filesystem paths',()=>assert.equal(kdenseSummaries().length,162));
