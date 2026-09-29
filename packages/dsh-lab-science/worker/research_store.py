"""Additive research-record schema, with real composite foreign keys and immutable payloads."""
import json,time,pathlib,jsonschema
from store import ScienceError,canonical,digest,identity

class ResearchStore:
 def __init__(self,store):
  self.store=store;self.db=store.db
  self.validator=jsonschema.Draft202012Validator(json.loads((pathlib.Path(__file__).resolve().parents[1]/'schemas/science-research-v3.1.schema.json').read_text()))
  version=self.db.execute('PRAGMA user_version').fetchone()[0]
  if version not in (2,3):raise ScienceError('SCIENCE_DATABASE_VERSION_UNSUPPORTED')
  self.db.executescript('''BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS research_records(project TEXT NOT NULL,id TEXT NOT NULL,kind TEXT NOT NULL,payload TEXT NOT NULL,sha256 TEXT NOT NULL,created REAL NOT NULL,PRIMARY KEY(project,id),FOREIGN KEY(project) REFERENCES projects(id));
CREATE TABLE IF NOT EXISTS research_links(project TEXT NOT NULL,source TEXT NOT NULL,target TEXT NOT NULL,relation TEXT NOT NULL,PRIMARY KEY(project,source,target,relation),FOREIGN KEY(project,source) REFERENCES research_records(project,id),FOREIGN KEY(project,target) REFERENCES research_records(project,id));
CREATE TABLE IF NOT EXISTS research_cache(project TEXT NOT NULL,cache_key TEXT NOT NULL,result TEXT NOT NULL,expires REAL NOT NULL,PRIMARY KEY(project,cache_key),FOREIGN KEY(project) REFERENCES projects(id));
PRAGMA user_version=3;
COMMIT;''')
 def put(self,project,kind,data,links=(),revision=None,ident=None,task_quota=None):
  payload={**data,'kind':kind,'schema_version':'3.1','project_id':project};ident=ident or identity(kind,{'project':project,**payload});payload['id']=ident;encoded=canonical(payload)
  self.validator.validate(payload)
  if len(encoded)>2*1024*1024:raise ScienceError('SCIENCE_RESEARCH_RECORD_TOO_LARGE')
  with self.store.transaction(project,revision):
   old=self.db.execute('SELECT payload FROM research_records WHERE project=? AND id=?',(project,ident)).fetchone()
   if old:
    if old[0]!=encoded:raise ScienceError('SCIENCE_IMMUTABLE_CONFLICT')
   else:
    if task_quota:
     task_id,limit=task_quota
     used=self.db.execute("SELECT COUNT(*) FROM research_records WHERE project=? AND kind=? AND json_extract(payload,'$.task_id')=?",(project,kind,task_id)).fetchone()[0]
     if used>=limit:raise ScienceError('SCIENCE_TASK_EVIDENCE_LIMIT')
    self.db.execute('INSERT INTO research_records VALUES(?,?,?,?,?,?)',(project,ident,kind,encoded,digest(encoded.encode()),time.time()));self.db.execute('UPDATE projects SET revision=revision+1 WHERE id=?',(project,))
   for target,relation in links:self.db.execute('INSERT OR IGNORE INTO research_links VALUES(?,?,?,?)',(project,ident,target,relation))
  return payload
 def get(self,project,ident,kind=None):
  row=self.db.execute('SELECT payload,sha256,kind FROM research_records WHERE project=? AND id=?',(project,ident)).fetchone()
  if not row or (kind and row[2]!=kind):raise ScienceError('SCIENCE_RESEARCH_NOT_FOUND')
  if digest(row[0].encode())!=row[1]:raise ScienceError('SCIENCE_RESEARCH_FACT_TAMPERED')
  return json.loads(row[0])
 def list(self,project,kind=None):
  rows=self.db.execute('SELECT id FROM research_records WHERE project=?'+(' AND kind=?' if kind else '')+' ORDER BY created,id',(project,kind) if kind else (project,)).fetchall()
  return [self.get(project,x[0]) for x in rows]
 def cache_get(self,project,key,now=None):
  row=self.db.execute('SELECT result,expires FROM research_cache WHERE project=? AND cache_key=?',(project,key)).fetchone()
  return json.loads(row[0]) if row and row[1]>(time.time() if now is None else now) else None
 def cache_put(self,project,key,result,ttl=3600):self.db.execute('INSERT INTO research_cache VALUES(?,?,?,?) ON CONFLICT(project,cache_key) DO UPDATE SET result=excluded.result,expires=excluded.expires',(project,key,canonical(result),time.time()+ttl))
 def source(self,project,record,query_id,body_sha):
  source=self.put(project,'SourceRecord',{'provider':record['provider'],'canonical_id':record['canonical_id']})
  # A refresh is a new acquisition/version even if public content bytes coincide.
  snapshot={'parser_version':'science-public-parsers/3.0.0','normalization':'XML itertext/JSON value; collapse Unicode whitespace; preserve locator and original response hash',**record}
  ref=self.store.blob(canonical(snapshot).encode())
  version=self.put(project,'SourceVersion',{'source_id':source['id'],'query_id':query_id,'retrieved_at':time.time(),'content':ref,'response_sha256':body_sha,'consumed_coverage':'NOT_CONSUMED_BY_REVIEWER',**snapshot},[(source['id'],'version_of'),(query_id,'acquired_by')]);return version
