"""Narrow anonymous HTTPS transport. Only connector-built requests are accepted.

No proxy, cookies, credentials, arbitrary URLs, unbounded decompression or automatic redirects.
The trusted broker remains SYNTHETIC_DEV_ONLY; this is not a general hostile-code sandbox.
"""
import asyncio,base64,contextvars,email.utils,fcntl,http.client,ipaddress,json,os,pathlib,re,socket,sqlite3,ssl,sys,threading,time,uuid,zlib
from urllib.parse import urlencode,urlsplit,parse_qs,urljoin

VERIFIED_DESTINATIONS=contextvars.ContextVar('science_public_destinations',default=frozenset())
DEFAULT_LIMITS={'requests':200,'total_bytes':60*1024*1024,'response_bytes':5*1024*1024,'fulltexts':5,'interval':1.0,'timeout':30.0,'retries':2}
ENDPOINTS={
 'dns.resolve':('dns.google','/resolve',{'name','type'}),
 'pubmed.search':('eutils.ncbi.nlm.nih.gov','/entrez/eutils/esearch.fcgi',{'db','term','retmode','retmax','retstart','sort','tool','email'}),
 'pubmed.fetch':('eutils.ncbi.nlm.nih.gov','/entrez/eutils/efetch.fcgi',{'db','id','retmode','rettype','tool','email'}),
 'pmc.map':('pmc.ncbi.nlm.nih.gov','/tools/idconv/api/v1/articles/',{'ids','format','versions','tool','email'}),
 'pmc.metadata':('pmc.ncbi.nlm.nih.gov','/api/oai/v1/mh/',{'verb','identifier','metadataPrefix'}),
 'pmc.fulltext':('pmc.ncbi.nlm.nih.gov','/api/oai/v1/mh/',{'verb','identifier','metadataPrefix'}),
 'uniprot.search':('rest.uniprot.org','/uniprotkb/search',{'query','format','size','fields','cursor'}),
 'uniprot.fetch':('rest.uniprot.org',r'/uniprotkb/[A-Z0-9]{6,10}(?:-[0-9]{1,3})?\.json',set()),
}

class PublicError(Exception):
 def __init__(self,status,detail):super().__init__(detail);self.status=status;self.detail=detail

def check_url(operation,url):
 if operation not in ENDPOINTS:raise PublicError('POLICY_DENIED','operation not registered')
 u=urlsplit(url);host,path,allowed=ENDPOINTS[operation]
 if u.scheme!='https' or u.hostname!=host or u.port not in (None,443) or u.username or u.password or u.fragment or '\\' in url:raise PublicError('POLICY_DENIED','unapproved HTTPS origin')
 if (not re.fullmatch(path,u.path) if operation=='uniprot.fetch' else path!=u.path) or '%' in u.path:raise PublicError('POLICY_DENIED','unapproved path')
 q=parse_qs(u.query,keep_blank_values=True)
 if operation=='dns.resolve' and (q.get('name',[None])[0] not in {'eutils.ncbi.nlm.nih.gov','pmc.ncbi.nlm.nih.gov','rest.uniprot.org'} or q.get('type')!=['A']):raise PublicError('POLICY_DENIED','DNS limited to registered public source origins')
 if set(q)-allowed or any(len(v)!=1 or len(v[0])>2048 or '\x00' in v[0] for v in q.values()):raise PublicError('POLICY_DENIED','unapproved query parameters')
 if operation.startswith('pubmed.') and (q.get('db')!=['pubmed'] or q.get('retmode')!=(['json'] if operation.endswith('search') else ['xml'])):raise PublicError('POLICY_DENIED','database/format denied')
 if operation=='pubmed.search':
  if not 1<=int(q.get('retmax',['10'])[0])<=20 or not 0<=int(q.get('retstart',['0'])[0])<60:raise PublicError('LIMIT_REACHED','page boundary')
 if operation=='pubmed.fetch' and not re.fullmatch(r'\d{1,10}(?:,\d{1,10}){0,19}',q.get('id',[''])[0]):raise PublicError('POLICY_DENIED','identifier list denied')
 if operation in ('pmc.metadata','pmc.fulltext'):
  expected='pmc_fm' if operation=='pmc.metadata' else 'pmc'
  if q.get('verb')!=['GetRecord'] or q.get('metadataPrefix')!=[expected] or not re.fullmatch(r'oai:pubmedcentral.nih.gov:\d{1,10}',q.get('identifier',[''])[0]):raise PublicError('POLICY_DENIED','OAI operation denied')
 if operation=='pmc.map' and (q.get('format')!=['json'] or not q.get('ids') or ',' in q['ids'][0]):raise PublicError('POLICY_DENIED','single ID mapping only')
 if operation=='uniprot.search' and (q.get('format')!=['json'] or not 1<=int(q.get('size',['10'])[0])<=20):raise PublicError('LIMIT_REACHED','UniProt page boundary')
 return u

def public_ips(host):
 values=sorted({x[4][0] for x in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)})
 if not values:raise PublicError('NETWORK_ERROR','no DNS address')
 for value in values:
  ip=ipaddress.ip_address(value)
  if not ip.is_global or ip.is_multicast or ip.is_unspecified or ip.is_reserved:raise PublicError('POLICY_DENIED','DNS resolved non-public address')
 return values

def install_socket_guard():
 original=socket.socket.connect
 def guarded(sock,address):
  if sock.family in (socket.AF_INET,socket.AF_INET6):
   try:ip=ipaddress.ip_address(address[0])
   except ValueError:raise PermissionError('SCIENCE_BROKER_HOSTNAME_CONNECT_DENIED')
   if not ip.is_loopback and (str(ip),int(address[1])) not in VERIFIED_DESTINATIONS.get():raise PermissionError('SCIENCE_BROKER_EGRESS_DENIED')
  return original(sock,address)
 socket.socket.connect=guarded

class Budget:
 """Persistent stage-wide accounting, including retries and uncertain interrupted attempts."""
 def __init__(self,path,limits=None):
  self.path=pathlib.Path(path);self.path.parent.mkdir(parents=True,exist_ok=True);self.limits=dict(DEFAULT_LIMITS)
  self.lease=(self.path.parent/(self.path.name+'.lease')).open('a')
  try:fcntl.flock(self.lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except OSError:self.lease.close();raise PublicError('POLICY_DENIED','budget already owned by another broker')
  for k,v in (limits or {}).items():
   if k not in self.limits or v>self.limits[k] or v<0:raise PublicError('POLICY_DENIED','cannot increase public budget')
   self.limits[k]=v
  self.db=sqlite3.connect(self.path,isolation_level=None);self.db.execute('PRAGMA journal_mode=WAL');self.db.execute('PRAGMA busy_timeout=5000')
  self.db.executescript('CREATE TABLE IF NOT EXISTS attempts(id TEXT PRIMARY KEY, operation TEXT, url TEXT, started REAL, ended REAL, reserved INTEGER, bytes INTEGER, status TEXT, sent INTEGER, payload TEXT);')
  # A terminated in-flight transfer may have consumed its entire reservation.
  self.db.execute("UPDATE attempts SET bytes=reserved,reserved=0,sent=-1,status='UNKNOWN_INTERRUPTED',ended=? WHERE status='IN_FLIGHT'",(time.time(),))
 def summary(self):
  row=self.db.execute('SELECT count(*),coalesce(sum(bytes+reserved),0),coalesce(sum(sent=1),0),coalesce(sum(sent<0),0) FROM attempts').fetchone()
  return {'attempts':row[0],'decompressed_bytes_accounted':row[1],'http_requests_sent':row[2],'http_requests_send_state_unknown':row[3],'fulltext_attempts':self.db.execute("SELECT count(*) FROM attempts WHERE operation='pmc.fulltext'").fetchone()[0],'limits':self.limits,'unknown_attempts_charge_reserved_max':True}
 def reserve(self,operation,url):
  self.db.execute('BEGIN IMMEDIATE')
  try:
   s=self.summary()
   if s['attempts']>=self.limits['requests'] or s['decompressed_bytes_accounted']+self.limits['response_bytes']>self.limits['total_bytes'] or (operation=='pmc.fulltext' and s['fulltext_attempts']>=self.limits['fulltexts']):raise PublicError('LIMIT_REACHED','stage-wide API quota')
   ident='http-'+str(uuid.uuid4());self.db.execute('INSERT INTO attempts VALUES(?,?,?,?,NULL,?,0,?,0,NULL)',(ident,operation,url,time.time(),self.limits['response_bytes'],'IN_FLIGHT'));self.db.execute('COMMIT');return ident
  except BaseException:self.db.execute('ROLLBACK');raise
 def finish(self,ident,result):
  self.db.execute('UPDATE attempts SET ended=?,reserved=0,bytes=?,status=?,sent=?,payload=? WHERE id=?',(time.time(),result.get('bytes',0),result['status'],-1 if result.get('sent') is None else int(result['sent']),json.dumps({k:v for k,v in result.items() if k!='body'},sort_keys=True),ident))
 def close(self):self.db.close();fcntl.flock(self.lease,fcntl.LOCK_UN);self.lease.close()

class PinnedHTTPS(http.client.HTTPConnection):
 def __init__(self,host,ip,timeout,certfile=None):super().__init__(host,443,timeout=timeout);self.ip=ip;self.certfile=certfile
 def connect(self):
  raw=socket.create_connection((self.ip,443),self.timeout)
  self.sock=ssl.create_default_context(cafile=self.certfile).wrap_socket(raw,server_hostname=self.host)

def transfer(operation,url,maximum,timeout,stop,certfile=None,addresses=None):
 """Runs in a worker thread; stop closes requests between bounded read chunks."""
 result={'status':'NETWORK_ERROR','bytes':0,'sent':False,'body':b'','http_status':None};connection=None;token=None;started=time.monotonic()
 try:
  u=check_url(operation,url);ips=addresses or (['8.8.8.8'] if operation=='dns.resolve' else public_ips(u.hostname))
  if not ips or any(not ipaddress.ip_address(ip).is_global or ipaddress.ip_address(ip).is_multicast for ip in ips):raise PublicError('POLICY_DENIED','non-public pinned address')
  if stop.is_set():raise PublicError('CANCELLED','cancelled before connect')
  token=VERIFIED_DESTINATIONS.set(frozenset((ip,443) for ip in ips))
  connection=PinnedHTTPS(u.hostname,ips[0],min(timeout,5),certfile);connection.request('GET',u.path+('?' +u.query if u.query else ''),headers={'Accept':'application/json, application/xml, text/xml','Accept-Encoding':'gzip, deflate','User-Agent':'dsh-lab-science/0.3 (bounded-public-research; no-auth)','Connection':'close'});result['sent']=True
  response=connection.getresponse();headers={k.lower():v for k,v in response.getheaders()};result.update(http_status=response.status,headers={k:v for k,v in headers.items() if k in ['content-type','content-encoding','retry-after','location','link','x-total-results','x-uniprot-release','x-uniprot-release-date','etag','last-modified']},resolved_public_ips=ips)
  encoding=headers.get('content-encoding','identity').lower()
  if encoding not in ('identity','gzip','deflate'):raise PublicError('SCHEMA_CHANGED','unsupported response encoding')
  decoder=zlib.decompressobj(31 if encoding=='gzip' else zlib.MAX_WBITS) if encoding!='identity' else None
  out=[];wire=0
  while True:
   if stop.is_set():raise PublicError('CANCELLED','cancelled during transfer')
   if time.monotonic()-started>timeout:raise PublicError('TIMEOUT','request deadline')
   if wire>=maximum:raise PublicError('LIMIT_REACHED','wire byte bound reached')
   raw=response.read1(min(65536,maximum-wire));wire+=len(raw)
   if wire>maximum:raise PublicError('LIMIT_REACHED','compressed/wire byte limit')
   if not raw:break
   remaining=maximum-result['bytes']
   if not remaining:raise PublicError('LIMIT_REACHED','decompressed byte limit')
   data=decoder.decompress(raw,remaining) if decoder else raw[:remaining]
   result['bytes']+=len(data)
   if (not decoder and len(raw)>remaining) or (decoder and decoder.unconsumed_tail):raise PublicError('LIMIT_REACHED','decompressed byte limit')
   out.append(data)
  if decoder:
   tail=decoder.flush(max(1,maximum-result['bytes']))
   if len(tail)>maximum-result['bytes']:raise PublicError('LIMIT_REACHED','decompressed byte limit')
   result['bytes']+=len(tail)
   if not decoder.eof:raise PublicError('SCHEMA_CHANGED','incomplete compressed response')
   out.append(tail)
  result['body']=b''.join(out);result['wire_bytes']=wire
  status=response.status
  result['status']='OK' if status==200 else 'NOT_FOUND' if status==404 else 'AUTH_REQUIRED' if status==401 else 'POLICY_DENIED' if status==403 else 'RATE_LIMITED' if status==429 else 'REDIRECT' if status in (301,302,303,307,308) else 'NETWORK_ERROR'
  if status==200 and not any(x in headers.get('content-type','').lower() for x in ['json','xml']):raise PublicError('SCHEMA_CHANGED','unexpected Content-Type')
 except PublicError as e:result.update(status=e.status,error=e.detail,body=b'')
 except (TimeoutError,socket.timeout):result.update(status='CANCELLED' if stop.is_set() else 'TIMEOUT',error='bounded socket timeout',body=b'')
 except Exception as e:result.update(status='CANCELLED' if stop.is_set() else 'NETWORK_ERROR',error=type(e).__name__+': '+str(e)[:200],body=b'')
 finally:
  if connection:connection.close()
  if token is not None:VERIFIED_DESTINATIONS.reset(token)
 result['elapsed_s']=time.monotonic()-started
 result['bytes']=min(maximum,result['bytes']);return result

async def owned_transfer(operation,url,maximum,timeout,cancel,certfile,addresses=None):
 """An owned child bounds DNS, TLS and decompression as well as socket reads."""
 allowed=['PATH','HOME','TMPDIR','LANG','TZ','PYTHONNOUSERSITE','PYTHONDONTWRITEBYTECODE']
 env={k:v for k,v in os.environ.items() if k in allowed};env['PYTHONDONTWRITEBYTECODE']='1'
 proc=await asyncio.create_subprocess_exec(sys.executable,'-s',__file__,'--transfer',stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE,env=env)
 communication=asyncio.create_task(proc.communicate(json.dumps([operation,url,maximum,timeout,certfile,addresses]).encode()));cancelled=asyncio.create_task(cancel.wait())
 try:
  done,_=await asyncio.wait([communication,cancelled],timeout=timeout,return_when=asyncio.FIRST_COMPLETED)
  if communication not in done or cancel.is_set():
   if proc.returncode is None:proc.kill()
   await communication
   return {'status':'CANCELLED' if cancel.is_set() else 'TIMEOUT','body':b'','bytes':maximum,'sent':None,'http_status':None,'accounting':'uncertain transfer charged full reserved bytes/request','worker_reaped':True}
  out,err=communication.result()
  if proc.returncode or len(out)>maximum*2+65536:raise PublicError('NETWORK_ERROR','owned HTTP worker failed')
  result=json.loads(out);result['body']=base64.b64decode(result.pop('body_base64'));result['worker_reaped']=True;return result
 finally:
  cancelled.cancel()
  if proc.returncode is None:proc.kill();await proc.wait()

class PublicHTTP:
 def __init__(self,budget,enabled=False,certfile=None,transport=None):
  self.budget=budget;self.enabled=enabled;self.certfile=certfile;self.transport=transport;self.lock=asyncio.Lock();self.last=0;self.dns_cache={}
 async def pause(self,seconds,cancel):
  if seconds<=0:return
  try:await asyncio.wait_for(cancel.wait(),timeout=seconds);raise PublicError('CANCELLED','cancelled while waiting')
  except asyncio.TimeoutError:pass
 async def request(self,operation,url,cancel):
  check_url(operation,url)
  if not self.enabled:raise PublicError('POLICY_DENIED','public knowledge access disabled')
  attempts=[];addresses=None
  if not self.transport and operation!='dns.resolve':
   host=urlsplit(url).hostname;cached=self.dns_cache.get(host)
   if cached and cached['expires']>time.time():addresses=cached['ips']
   else:
    # Encrypted DNS with a fixed public bootstrap, validated TLS name, and the same budget.
    # Do not grant any exception for local proxy/fake-IP ranges.
    dns=await self.request('dns.resolve',build_url('dns.resolve',{'name':host,'type':'A'}),cancel);attempts+=dns['attempts']
    if dns['status']!='OK':return {**dns,'status':'NETWORK_ERROR','error':'public DNS unavailable'}
    try:
     value=json.loads(dns['body']);addresses=sorted({x['data'] for x in value.get('Answer',[]) if x.get('type')==1})
     if value.get('Status')!=0 or not addresses or any(not ipaddress.ip_address(x).is_global or ipaddress.ip_address(x).is_multicast for x in addresses):raise ValueError('public DNS address rejected')
    except (ValueError,KeyError,TypeError):return {**dns,'status':'POLICY_DENIED','body':b'','error':'public DNS answer is invalid or non-public'}
    self.dns_cache[host]={'ips':addresses,'expires':time.time()+min(300,max(0,min(x.get('TTL',0) for x in value['Answer'] if x.get('type')==1)))}
  async with self.lock:  # Also honors PMC OAI's stricter no-concurrent-request policy.
   for attempt in range(self.budget.limits['retries']+1):
    if cancel.is_set():raise PublicError('CANCELLED','cancelled before HTTP')
    await self.pause(max(0,self.last+self.budget.limits['interval']-time.monotonic()),cancel)
    ident=self.budget.reserve(operation,url);self.last=time.monotonic();stop=threading.Event()
    async def observe_cancel():await cancel.wait();stop.set()
    observer=asyncio.create_task(observe_cancel())
    try:
     if self.transport:result=await self.transport(operation,url,self.budget.limits['response_bytes'],self.budget.limits['timeout'],stop)
     else:result=await owned_transfer(operation,url,self.budget.limits['response_bytes'],self.budget.limits['timeout'],cancel,self.certfile,addresses)
     if cancel.is_set():result={**result,'status':'CANCELLED','body':b''}
    except Exception as e:result={'status':getattr(e,'status','NETWORK_ERROR'),'error':str(e)[:200],'body':b'','bytes':self.budget.limits['response_bytes'],'sent':None,'http_status':None,'accounting':'uncertain transfer charged full reservation'}
    finally:observer.cancel()
    self.budget.finish(ident,result);attempts.append({'id':ident,'url':url,**{k:v for k,v in result.items() if k!='body'}})
    if result['status']=='REDIRECT':
     target=urljoin(url,result.get('headers',{}).get('location',''));check_url(operation,target);url=target
     if attempt==self.budget.limits['retries']:return {**result,'status':'LIMIT_REACHED','attempts':attempts}
     continue
    if result['status'] not in ('RATE_LIMITED','TIMEOUT','NETWORK_ERROR') or attempt==self.budget.limits['retries']:return {**result,'attempts':attempts}
    if result.get('http_status') not in (None,429,502,503,504):return {**result,'attempts':attempts}
    value=result.get('headers',{}).get('retry-after');delay=2**attempt
    if value:
     try:delay=float(value)
     except ValueError:
      try:delay=max(0,email.utils.parsedate_to_datetime(value).timestamp()-time.time())
      except Exception:return {**result,'attempts':attempts}
    if delay>self.budget.limits['timeout']:return {**result,'retry_deferred_seconds':delay,'attempts':attempts}
    await self.pause(max(0,delay),cancel)

def build_url(operation,params=None,accession=None):
 host,path,_=ENDPOINTS[operation]
 if operation=='uniprot.fetch':
  if not isinstance(accession,str) or not re.fullmatch(r'[A-Z0-9]{6,10}(?:-[0-9]{1,3})?',accession):raise PublicError('POLICY_DENIED','accession denied')
  path='/uniprotkb/'+accession+'.json'
 url='https://'+host+path+('?' +urlencode(params) if params else '');check_url(operation,url);return url

if __name__=='__main__':
 if sys.argv[1:]!=['--transfer']:raise SystemExit('private transfer worker only')
 operation,url,maximum,timeout,certfile,addresses=json.loads(sys.stdin.buffer.read(16384));install_socket_guard()
 result=transfer(operation,url,maximum,timeout,threading.Event(),certfile,addresses);result['body_base64']=base64.b64encode(result.pop('body')).decode();print(json.dumps(result))
