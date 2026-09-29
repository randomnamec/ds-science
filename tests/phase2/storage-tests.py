"""Real local SQLite/filesystem fault tests; never presented as scientific kernel runs."""
import pathlib,json,sys,tempfile,os,subprocess,hashlib,time,concurrent.futures
R=pathlib.Path(__file__).resolve().parents[2];A=pathlib.Path(json.loads((R/'.phase2/layout.json').read_text())['area']);sys.path.insert(0,str(R/'packages/dsh-lab-science/worker'));from store import Store,ScienceError,bounded_read,digest
out=R/'audit/phase2/runs'/('storage-'+str(time.time_ns()));out.mkdir();work=pathlib.Path(tempfile.mkdtemp(dir=A/'tmp',prefix='store-test-'));results=[]
def test(name,fn):
 try:value=fn();results.append({'name':name,'status':'PASS','value':value})
 except Exception as e:results.append({'name':name,'status':'FAIL','error':repr(e)})
def rejects(fn):
 try:fn()
 except (ScienceError,OSError):return True
 raise AssertionError('operation unexpectedly accepted')
s=Store(work/'authority');p='synthetic-project';source=work/'inputs';source.mkdir();(source/'x').write_text('abc')
def snapshot():
 ref=s.blob(bounded_read(source,'x'));(source/'x').write_text('changed');assert s.bytes(ref)==b'abc';(source/'x').unlink();assert s.bytes(ref)==b'abc';return ref
test('P2-07 snapshot survives change/delete',snapshot)
def boundaries():
 (source/'regular').write_text('abc');(source/'link').symlink_to(source/'regular');os.link(source/'regular',source/'hard');os.mkfifo(source/'fifo');(source/'large').write_bytes(b'x'*100)
 for name in ['../authority/facts.sqlite',str(source/'regular'),'link','hard','fifo','missing']:rejects(lambda:bounded_read(source,name))
 rejects(lambda:bounded_read(source,'large',10));return ['traversal','absolute','symlink','hardlink','fifo','missing','size']
test('P2-08 path and identity boundary',boundaries)
def racing():
 (source/'race').write_bytes(b'a'*131072);original=os.read;done=False
 def change(fd,n):
  nonlocal done
  b=original(fd,n)
  if b and not done:done=True;(source/'race').write_bytes(b'b'*131072)
  return b
 os.read=change
 try:rejects(lambda:bounded_read(source,'race'))
 finally:os.read=original
 return 'real concurrent file write scheduled after first read; test-only timing hook'
test('P2-07 file changes during read',racing)
def revisions():
 revision=s.project(p);s.put(p,'TestFact',{'value':1},revision);rejects(lambda:s.put(p,'TestFact',{'value':2},revision));v=s.put(p,'TestFact',{'id':'explicit','value':3});assert s.put(p,'TestFact',{'id':'explicit','value':3})==v;rejects(lambda:s.put(p,'TestFact',{'id':'explicit','value':4}));rejects(lambda:s.get('other-project',v['id']));return 'optimistic revision and immutable payload enforced'
test('P2-10 revision/idempotence/cross-project',revisions)
def concurrent():
 root=work/'concurrent';Store(root).db.close()
 def put(i):
  st=Store(root)
  try:return st.put(p,'Concurrent',{'value':i})['id']
  finally:st.db.close()
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:ids=list(pool.map(put,range(12)))
 st=Store(root);assert len(st.list(p))==12 and len(set(ids))==12;st.db.close();return len(ids)
# avoid shadowing imported module
concurrency_test=concurrent
import concurrent.futures as futures
concurrency_test.__globals__['concurrent']=__import__('concurrent')
test('P2-10 concurrent SQLite writers',concurrency_test)
def sealing():
 w=work/'outputs';w.mkdir();(w/'table.csv').write_text('a,b\n1,2\n');versions=s.seal(p,'real-file-seal',w,['table.csv']);v=versions[0];(w/'table.csv').write_text('new');assert s.artifact_bytes(p,v['id'])==b'a,b\n1,2\n';sealed=s.root/'sealed/real-file-seal/table.csv';sealed.chmod(0o644);sealed.write_text('tampered');rejects(lambda:s.artifact_bytes(p,v['id']));assert s.get(p,v['id'])['sha256']==v['sha256'];rejects(lambda:s.seal(p,'missing-artifact',w,['missing.csv']));return 'independent bytes; unchanged registered hash after tampering'
test('P2-09 sealing independent copies/tamper/missing',sealing)
def crashes():
 evidence=[]
 for fault,exitcode in [('after_stage',81),('after_seal',82),('before_commit',83),('after_commit',84)]:
  root=work/fault;w=work/('output-'+fault);w.mkdir();(w/'x').write_text('synthetic')
  code='from store import Store;import pathlib;s=Store('+repr(str(root))+');s.reserve("p","a","request",{"run_id":"interrupted","project_id":"p","request_status":"running"});s.seal("p","interrupted",pathlib.Path('+repr(str(w))+'),["x"],'+repr(fault)+')'
  e={'PATH':str(A/'env1/bin')+':/usr/bin:/bin','HOME':str(A/'home'),'PYTHONPATH':str(R/'packages/dsh-lab-science/worker'),'PYTHONNOUSERSITE':'1'};proc=subprocess.run([str(A/'env1/bin/python'),'-c',code],env=e,capture_output=True);assert proc.returncode==exitcode
  st=Store(root);recovery=st.recover();assert st.run('p','interrupted')['request_status']=='unknown' and recovery['auto_executed'] is False
  if fault in ['after_seal','before_commit']:assert recovery['orphan_seals']==['interrupted']
  if fault=='after_commit':assert len(st.list('p'))==1
  evidence.append({'fault':fault,'actual_exit_code':proc.returncode,'recovery':recovery});st.db.close()
 return evidence
test('P2-10 crash windows and reconcile',crashes)
s.db.close();(out/'results.json').write_text(json.dumps({'mode':'REAL_SQLITE_FILESYSTEM_CONTROLLED_FAULTS','scientific_execution_claim':False,'results':results},indent=2)+'\n');print(json.dumps(results,indent=2));sys.exit(any(x['status']=='FAIL' for x in results))
