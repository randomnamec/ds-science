// Real native DSH discovery/loading and one upstream standard-library CSV tool.
// Synthetic local data only; no external provider, scientific API or paid model.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { createHash } from 'node:crypto';
import { setTimeout as pause } from 'node:timers/promises';
import { pollRecord } from './native_poll.mjs';

const layout = JSON.parse(readFileSync(process.env.SCIENCE_WORKBENCH_TEST_LAYOUT ?? '.science-workbench-test.json'));
const baseURL=()=>`http://127.0.0.1:${layout.port}`;
const expectedVersion = JSON.parse(readFileSync('packages/dsh-science-workbench/package.json')).version;
const audit = join(layout.auditRoot, 'kdense-native'), project = join(layout.area, 'project', 'kdense-' + Date.now());
mkdirSync(audit, { recursive: true });
mkdirSync(project, { recursive: true });
writeFileSync(join(project, 'data.csv'), 'group,value\ncontrol,1\ncontrol,2\ncontrol,3\ntreated,4\ntreated,5\ntreated,6\n');
const checks = []; let session;
const check = (name, pass, details = {}) => { assert.ok(pass, name + ': ' + JSON.stringify(details)); checks.push({ name, status: 'PASS', ...details }); };
const request = async input => {
  const response = await fetch(`http://127.0.0.1:${layout.port}/science-test`, { method: 'POST', headers: { 'x-science-test': 'owned-isolated-fixture' }, body: JSON.stringify(input) });
  const value = await response.json(); if (!response.ok) throw Error(JSON.stringify(value)); return value;
};
const call = async (session, name, args = {}) => {
  const response = await request({ op: 'call', session, name, args });
  if (response.isError) throw Error(JSON.stringify(response));
  return JSON.parse(response.content.filter(x => x.type === 'text').map(x => x.text).join('\n')).data;
};
const waitRun = (session, id) => pollRecord({
  read: () => call(session, 'science_record', { id }),
  maxPolls: 150,
  pause,
  timeoutError: 'RUN_TIMEOUT'
});

try {
  const ready = await request({ op: 'ready' });
  check('isolated fixture is the only configured model provider', ready.providers.length === 1 && ready.providers[0].id === 'science-fixture');
  session = (await request({ op: 'create', path: project })).sessionId;
  const catalog = await request({ op: 'skills', session });
  check('native registry discovers 162 namespaced K-Dense and 34 existing skills', catalog.filter(s => s.name.startsWith('kdense-')).length === 162 && catalog.filter(s => s.name.startsWith('science-')).length === 34);
  const status = await call(session, 'science_status');
  check('installed host reports the release version and distinguishes unprobed dependencies', status.version === expectedVersion && status.skills.total === 196 && status.skills.dependencies === 'NOT_PROBED');
  const found = await call(session, 'science_discover', { query: '单细胞 质控 聚类', limit: 1 });
  check('Chinese task discovers Scanpy through the native tool', found.skills[0].name === 'kdense-scanpy' && found.skills[0].commit === status.skills.commit);
  const filtered = await call(session, 'science_discover', { query: 'nf-core', source: 'workbench', limit: 4 });
  check('existing nf-core methods remain discoverable without third-party replacement', filtered.skills.length === 4 && filtered.skills.every(s => s.name.startsWith('science-nfcore')));
  const imported = catalog.filter(s => s.name.startsWith('kdense-'));
  for (const entry of imported) {
    const loaded = await request({ op: 'call', session, name: 'skill', args: { name: entry.name } });
    assert.ok(!loaded.isError && JSON.stringify(loaded).includes('Science Workbench integration'), entry.name);
  }
  check('all 162 imported bodies load through the installed native skill tool', true, { loaded: imported.length });
  const eda = imported.find(s => s.name === 'kdense-exploratory-data-analysis');
  const script = join(eda.resourceBase.path, 'scripts/tabular_profile.py');
  const installedRoot = resolve(eda.resourceBase.path, '../../../..');
  check('resource base belongs to the installed package rather than the source checkout', installedRoot.includes(layout.area) && readFileSync(script, 'utf8').includes('Bounded aggregate schema/profile'));
  const expectedScriptHash = createHash('sha256').update(readFileSync(script)).digest('hex');
  const input = await call(session, 'science_artifact', { path: 'data.csv' });
  const code = `import subprocess,sys,json,hashlib\nfrom pathlib import Path\nscript=Path(${JSON.stringify(script)})\nassert hashlib.sha256(script.read_bytes()).hexdigest()==${JSON.stringify(expectedScriptHash)}\ncompleted=subprocess.run([sys.executable,str(script),"data.csv","--root",str(Path.cwd()),"--max-rows","100","--output","kdense-profile.json"],capture_output=True,text=True,timeout=30)\nassert completed.returncode==0,completed.stderr\nprofile=json.loads(Path("kdense-profile.json").read_text())\nassert profile["analysis"]["rows_scanned"]==6\nassert profile["analysis"]["column_count"]==2\nPath("execution.json").write_text(json.dumps({"skill":"kdense-exploratory-data-analysis","commit":${JSON.stringify(status.skills.commit)},"script_sha256":${JSON.stringify(expectedScriptHash)},"rows":profile["analysis"]["rows_scanned"],"data":"SYNTHETIC_TEST_ONLY"},indent=2))\nprint("KDENSE_CSV_PROFILE_PASS")`;
  await request({op:'version-fixture'});
  let started = await call(session, 'science_run', { language: 'python', code, inputs: [input.id], outputs: ['kdense-profile.json', 'execution.json'] });
  if(started.status==='AWAITING_VERSION_DECISION'){
    const auth=await request({op:'browser',session,port:layout.port}),bootstrap=new URL(auth.url);bootstrap.pathname='/';bootstrap.searchParams.delete('session');const login=await fetch(bootstrap,{redirect:'manual'}),cookie=login.headers.get('set-cookie').split(';')[0],pageURL=baseURL()+'/science?session='+session,html=await(await fetch(pageURL,{headers:{Cookie:cookie}})).text(),csrf=html.match(/name="csrf" value="([^"]+)"/)[1],c=await call(session,'science_record',{id:started.checkId}),body=new URLSearchParams({action:'version-decide',id:started.checkId,csrf});for(let i=0;i<c.software.length;i++)body.set('choice-'+i,'KEEP');assert.equal((await fetch(pageURL,{method:'POST',redirect:'manual',headers:{Cookie:cookie,Origin:baseURL()},body})).status,303);started=await call(session,'science_run',{language:'python',code,inputs:[input.id],outputs:['kdense-profile.json','execution.json'],checkId:started.checkId});
  }
  const run = await waitRun(session, started.id);
  check('real upstream script executes in native Python and captures two outputs', run.status === 'COMPLETED' && run.outputs.length === 2 && run.stdout.includes('KDENSE_CSV_PROFILE_PASS'), { runId: run.id, error: run.error, stderr: run.stderr });
  const profile = JSON.parse(readFileSync(join(project, 'kdense-profile.json')));
  check('synthetic CSV report has six rows, two columns, mean 3.5 and no truncation', profile.analysis.rows_scanned === 6 && profile.analysis.column_count === 2 && profile.analysis.columns[1].numeric_aggregates.mean === 3.5 && !profile.analysis.row_limit_reached);
  const context = await call(session, 'science_artifact_context', { id: run.outputs[0] });
  check('output is linked to the input artifact, actual code and pinned script hash', JSON.stringify(context).includes(input.id) && JSON.stringify(context).includes(expectedScriptHash));
  const unified=await request({op:'schemas',session});check('single Science exposes computation and evidence capabilities',unified.some(s=>s.name==='science_run')&&unified.some(s=>s.name==='science_claim_register'));
  const modelCalls = await request({ op: 'calls' });
  check('host completion notifications use only the local fixture, never an external model', modelCalls.every(c => c.provider === 'science-fixture'), { localFixtureCalls: modelCalls.length });
  writeFileSync(join(audit, 'native-host.json'), JSON.stringify({ status: 'PASS', date: new Date().toISOString(), version: status.version, commit: status.skills.commit, session, project, checks, script, scriptSha256: expectedScriptHash, runId: run.id, data: 'SYNTHETIC_TEST_ONLY', localFixtureCalls: modelCalls.length, externalModel: 'NOT_RUN', scientificValidation: 'NOT_RUN' }, null, 2) + '\n');
  console.log(JSON.stringify({ status: 'PASS', checks: checks.length, evidence: join(audit, 'native-host.json') }));
} catch (error) {
  writeFileSync(join(audit, 'native-host-failure-' + Date.now() + '.json'), JSON.stringify({ session, project, checks, error: error.stack }, null, 2) + '\n');
  console.error(error.stack); process.exitCode = 1;
}
