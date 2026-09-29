"""Broker-owned transactional facts and independently copied, hash-checked byte versions."""
import hashlib,json,os,pathlib,sqlite3,stat,time,uuid
from contextlib import contextmanager

def canonical(x): return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
def digest(b): return hashlib.sha256(b).hexdigest()
def identity(kind,x): return kind+'-'+digest(canonical(x).encode())[:32]
def uid(kind): return kind+'-'+str(uuid.uuid4())
class ScienceError(Exception): pass

def bounded_read(root,relative,limit=16777216):
 """No symlinks/hardlinks/special files; descriptor-relative traversal and post-read identity."""
 if not isinstance(relative,str) or not relative or '\\' in relative or '\x00' in relative or relative.startswith('/') or any(p in ('','..','.') for p in relative.split('/')):raise ScienceError('SCIENCE_PATH_DENIED')
 parts=relative.split('/');fds=[]
 try:
  d=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW);fds.append(d)
  for part in parts[:-1]:d=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=d);fds.append(d)
  fd=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=d);fds.append(fd);s=os.fstat(fd)
  if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1:raise ScienceError('SCIENCE_FILE_IDENTITY_DENIED')
  if s.st_size>limit:raise ScienceError('SCIENCE_TOO_LARGE')
  chunks=[];count=0
  while True:
   b=os.read(fd,min(65536,limit+1-count))
   if not b:break
   chunks.append(b);count+=len(b)
   if count>limit:raise ScienceError('SCIENCE_TOO_LARGE')
  after=os.fstat(fd);atpath=os.stat(parts[-1],dir_fd=d,follow_symlinks=False)
  fields=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns,x.st_nlink)
  if fields(s)!=fields(after) or fields(s)!=fields(atpath) or count!=s.st_size:raise ScienceError('SCIENCE_FILE_CHANGED')
  return b''.join(chunks)
 except OSError as e:raise ScienceError('SCIENCE_FILE_DENIED:'+str(e.errno)) from e
 finally:
  for fd in reversed(fds):os.close(fd)

def durable(path,data):
 path=pathlib.Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 with path.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())

def syncdir(path):
 fd=os.open(path,os.O_RDONLY)
 try:os.fsync(fd)
 finally:os.close(fd)

class Store:
 def __init__(self,root):
  self.root=pathlib.Path(root);self.root.mkdir(parents=True,exist_ok=True)
  for name in ['objects','staging','sealed','incomplete']: (self.root/name).mkdir(exist_ok=True)
  self.db=sqlite3.connect(self.root/'facts.sqlite',isolation_level=None);self.db.execute('PRAGMA journal_mode=WAL');self.db.execute('PRAGMA synchronous=FULL');self.db.execute('PRAGMA foreign_keys=ON');self.db.execute('PRAGMA busy_timeout=5000')
  self.db.executescript('CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY,revision INTEGER NOT NULL); CREATE TABLE IF NOT EXISTS facts(id TEXT PRIMARY KEY,project TEXT NOT NULL,kind TEXT NOT NULL,payload TEXT NOT NULL); CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY,project TEXT NOT NULL,agent TEXT NOT NULL,request_key TEXT NOT NULL,state TEXT NOT NULL,payload TEXT NOT NULL,UNIQUE(project,agent,request_key)); CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY,event TEXT NOT NULL);')
  if self.db.execute('PRAGMA user_version').fetchone()[0]<2:self.db.execute('PRAGMA user_version=2')
 def event(self,x):self.db.execute('INSERT INTO audit(event) VALUES(?)',(canonical({'time':time.time(),**x}),))
 def project(self,p):self.db.execute('INSERT OR IGNORE INTO projects VALUES(?,0)',(p,));return self.db.execute('SELECT revision FROM projects WHERE id=?',(p,)).fetchone()[0]
 @contextmanager
 def transaction(self,project,revision=None):
  self.db.execute('BEGIN IMMEDIATE')
  try:
   current=self.project(project)
   if revision is not None and current!=revision:raise ScienceError('SCIENCE_REVISION_CONFLICT')
   yield
   self.db.execute('COMMIT')
  except BaseException:self.db.execute('ROLLBACK');raise
 def put(self,project,kind,payload,revision=None):
  ident=payload.get('id') or identity(kind,{'project':project,**payload});payload={**payload,'id':ident,'project_id':project,'schema_version':'2.0'}
  owned=not self.db.in_transaction
  if owned:self.db.execute('BEGIN IMMEDIATE')
  try:
   current=self.project(project)
   if revision is not None and revision!=current:raise ScienceError('SCIENCE_REVISION_CONFLICT')
   existing=self.db.execute('SELECT project,payload FROM facts WHERE id=?',(ident,)).fetchone()
   if existing:
    if existing!=(project,canonical(payload)):raise ScienceError('SCIENCE_IMMUTABLE_CONFLICT')
   else:self.db.execute('INSERT INTO facts VALUES(?,?,?,?)',(ident,project,kind,canonical(payload)));self.db.execute('UPDATE projects SET revision=revision+1 WHERE id=?',(project,))
   if owned:self.db.execute('COMMIT')
   return payload
  except BaseException:
   if owned:self.db.execute('ROLLBACK')
   raise
 def get(self,project,ident,kind=None):
  row=self.db.execute('SELECT project,kind,payload FROM facts WHERE id=?',(ident,)).fetchone()
  if not row or row[0]!=project or (kind and row[1]!=kind):raise ScienceError('SCIENCE_RECORD_NOT_FOUND')
  return json.loads(row[2])
 def list(self,project):return [json.loads(x[0]) for x in self.db.execute('SELECT payload FROM facts WHERE project=? ORDER BY rowid',(project,))]
 def blob(self,data):
  h=digest(data);p=self.root/'objects'/h
  if p.exists():
   if digest(p.read_bytes())!=h:raise ScienceError('SCIENCE_OBJECT_TAMPERED')
  else:durable(p,data);p.chmod(0o444);syncdir(p.parent)
  return {'sha256':h,'bytes':len(data)}
 def bytes(self,ref):
  data=bounded_read(self.root/'objects',ref['sha256'],67108864)
  if digest(data)!=ref['sha256'] or len(data)!=ref['bytes']:raise ScienceError('SCIENCE_OBJECT_TAMPERED')
  return data
 def reserve(self,project,agent,key,receipt):
  self.db.execute('BEGIN IMMEDIATE')
  try:
   row=self.db.execute('SELECT payload FROM runs WHERE project=? AND agent=? AND request_key=?',(project,agent,key)).fetchone()
   if row:self.db.execute('COMMIT');return json.loads(row[0]),False
   self.db.execute('INSERT INTO runs VALUES(?,?,?,?,?,?)',(receipt['run_id'],project,agent,key,receipt['request_status'],canonical(receipt)));self.db.execute('COMMIT');return receipt,True
  except BaseException:self.db.execute('ROLLBACK');raise
 def run(self,project,ident):
  row=self.db.execute('SELECT payload FROM runs WHERE id=? AND project=?',(ident,project)).fetchone()
  if not row:raise ScienceError('SCIENCE_RUN_NOT_FOUND')
  return json.loads(row[0])
 def update_run(self,receipt):
  old=self.run(receipt['project_id'],receipt['run_id'])
  if old['request_status'] not in ('queued','running'):raise ScienceError('SCIENCE_TERMINAL_IMMUTABLE')
  self.db.execute('UPDATE runs SET state=?,payload=? WHERE id=?',(receipt['request_status'],canonical(receipt),receipt['run_id']))
 def recover(self):
  rows=list(self.db.execute("SELECT payload FROM runs WHERE state IN ('queued','running')"));fixed=[]
  for row in rows:
   x=json.loads(row[0]);x.update(request_status='unknown',termination_reason='BROKER_RESTART_INCOMPLETE',artifact_commit='incomplete',ended_at=time.time());self.update_run(x);fixed.append(x['run_id'])
  registered={json.loads(x[0]).get('run_id') for x in self.db.execute("SELECT payload FROM facts WHERE kind='ArtifactVersion'")}
  registered.update(json.loads(x[0])['run_id'] for x in self.db.execute("SELECT payload FROM runs WHERE state='succeeded'"))
  orphans=[p.name for p in (self.root/'sealed').iterdir() if p.is_dir() and p.name not in registered]
  record={'recovered_unknown':fixed,'orphan_seals':orphans,'incomplete_staging':[p.name for p in (self.root/'staging').iterdir()],'auto_executed':False};self.event({'reconcile':record});return record
 def seal(self,project,run_id,work,expected,fault=None):
  permitted=set(expected)|{'data.csv','parameters.json'}
  actual=set(x.name for x in pathlib.Path(work).iterdir())
  if actual-permitted:raise ScienceError('SCIENCE_UNREGISTERED_OUTPUT')
  stage=self.root/'staging'/run_id;stage.mkdir();entries=[];total=0
  for name in expected:
   data=bounded_read(work,name,67108864);total+=len(data)
   if total>67108864:raise ScienceError('SCIENCE_OUTPUT_LIMIT')
   ref={'name':name,'sha256':digest(data),'bytes':len(data)};entries.append(ref);durable(stage/name,data)
  # Reject changes during the complete multi-file copy. Reviewed writers must already be quiescent.
  for ref in entries:
   if digest(bounded_read(work,ref['name'],67108864))!=ref['sha256']:raise ScienceError('SCIENCE_OUTPUT_CHANGED')
  manifest={'run_id':run_id,'project_id':project,'entries':entries};durable(stage/'manifest.json',canonical(manifest).encode());syncdir(stage)
  if fault=='after_stage':os._exit(81)
  sealed=self.root/'sealed'/run_id;os.rename(stage,sealed);syncdir(sealed.parent)
  for f in sealed.iterdir():f.chmod(0o444)
  if fault=='after_seal':os._exit(82)
  versions=[]
  self.db.execute('BEGIN IMMEDIATE')
  try:
   for ref in entries:
    value={'schema_version':'2.0','id':identity('artifact',{'project':project,'run':run_id,**ref}),'project_id':project,'run_id':run_id,**ref,'synthetic':True}
    self.db.execute('INSERT INTO facts VALUES(?,?,?,?)',(value['id'],project,'ArtifactVersion',canonical(value)));versions.append(value)
   self.db.execute('UPDATE projects SET revision=revision+1 WHERE id=?',(project,))
   if fault=='before_commit':os._exit(83)
   self.db.execute('COMMIT')
  except BaseException:self.db.execute('ROLLBACK');raise
  if fault=='after_commit':os._exit(84)
  return versions
 def artifact_bytes(self,project,ident):
  v=self.get(project,ident,'ArtifactVersion');b=bounded_read(self.root/'sealed'/v['run_id'],v['name'],67108864)
  if digest(b)!=v['sha256'] or len(b)!=v['bytes']:raise ScienceError('SCIENCE_ARTIFACT_TAMPERED')
  return b
