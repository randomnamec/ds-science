"""Real Jupyter kernels, request correlation, bounded outputs, owned process lifecycle."""
import asyncio,json,os,pathlib,signal,time,uuid,resource
import psutil
from jupyter_client import AsyncKernelManager
from jupyter_client.kernelspec import KernelSpecManager
from store import ScienceError,canonical,durable,uid

class Kernels:
 def __init__(self,root,prefix,store,limits):
  self.root=pathlib.Path(root);self.prefix=pathlib.Path(prefix);self.store=store;self.limits=limits;self.live={};self.start_lock=asyncio.Lock();self.root.mkdir(exist_ok=True,parents=True);self.reap_owned()
 def reap_owned(self):
  cleaned=[]
  for f in self.root.glob('*/identity.json'):
   x=json.loads(f.read_text())
   try:
    p=psutil.Process(x['pid'])
    if p.create_time()==x['create_time'] and str(f.parent) in ' '.join(p.cmdline()):
     if os.getpgid(p.pid)==p.pid:os.killpg(p.pid,signal.SIGKILL)
     else:p.kill()
     cleaned.append(x['kernel_id'])
   except (psutil.NoSuchProcess,ProcessLookupError):pass
   for connection in f.parent.glob('connection-*.json'):connection.unlink(missing_ok=True)
  self.store.event({'owned_orphan_cleanup':cleaned})
 def environment(self,folder):
  p=self.prefix;h=folder/'home';h.mkdir(exist_ok=True)
  return {'PATH':str(p/'bin')+':/usr/bin:/bin','HOME':str(h),'TMPDIR':str(folder/'tmp'),'XDG_CONFIG_HOME':str(h/'config'),'XDG_CACHE_HOME':str(h/'cache'),'XDG_DATA_HOME':str(h/'data'),'PYTHONNOUSERSITE':'1','PYTHONUNBUFFERED':'1','JUPYTER_CONFIG_DIR':str(folder/'config'),'JUPYTER_DATA_DIR':str(folder/'data'),'JUPYTER_RUNTIME_DIR':str(folder),'IPYTHONDIR':str(folder/'ipython'),'MPLCONFIGDIR':str(folder/'mpl'),'R_ENVIRON_USER':'/dev/null','R_PROFILE_USER':'/dev/null','R_LIBS_USER':str(p/'lib/R/library'),'R_LIBS_SITE':str(p/'lib/R/library'),'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','TZ':'UTC','LANG':'en_US.UTF-8','LC_ALL':'en_US.UTF-8'}
 def policy(self,folder,ports):
  read=[str(self.prefix),str(folder),'/System','/usr','/Library','/private/etc','/private/var/db','/bin','/sbin','/dev']
  return '(version 1)\n(allow default)\n(deny file-read-data)\n(deny file-write*)\n(deny network*)\n(allow file-read-metadata file-map-executable)\n(allow file-read-data (vnode-type DIRECTORY) '+''.join('(subpath '+json.dumps(p)+')' for p in read)+')\n(allow file-write* (subpath '+json.dumps(str(folder))+') (subpath "/dev"))\n'+''.join('(allow network-bind (local ip "localhost:'+str(port)+'"))\n(allow network-inbound (local ip "localhost:'+str(port)+'"))\n(allow network-outbound (remote ip "localhost:'+str(port)+'"))\n' for port in ports)
 async def get(self,project,agent,environment,language,fresh=False):
  key=(project,agent,environment,language)
  async with self.start_lock:
   if key in self.live:
    k=self.live[key]
    if fresh:
     if k['lock'].locked():raise ScienceError('SCIENCE_KERNEL_BUSY')
     await self.stop(k)
    elif await k['manager'].is_alive() and not k['tainted']:return k
    else:await self.stop(k)
   if len(self.live)>=self.limits['max_kernels']:
    idle=[k for k in self.live.values() if not k['lock'].locked()]
    if not idle:raise ScienceError('SCIENCE_KERNEL_LIMIT')
    await self.stop(min(idle,key=lambda k:k['last_used']))
   kid=uid('kernel');folder=self.root/kid;folder.mkdir();(folder/'tmp').mkdir();(folder/'work').mkdir();policy=folder/'kernel.sb';specs=folder/'specs';specname='science-'+language;spec=specs/specname;spec.mkdir(parents=True)
   if language=='python':argv=[str(self.prefix/'bin/python'),'-m','ipykernel_launcher','-f','{connection_file}']
   elif language=='r':argv=[str(self.prefix/'bin/R'),'--slave','--vanilla','-e','IRkernel::main()','--args','{connection_file}']
   else:raise ScienceError('SCIENCE_LANGUAGE_INVALID')
   argv=['/usr/bin/sandbox-exec','-f',str(policy),*argv]
   (spec/'kernel.json').write_text(canonical({'argv':argv,'display_name':'Science synthetic '+language,'language':language}))
   km=AsyncKernelManager(cache_ports=False,kernel_name=specname,kernel_spec_manager=KernelSpecManager(kernel_dirs=[str(specs)],ensure_native_kernel=False),connection_file=str(folder/('connection-'+str(uuid.uuid4())+'.json')))
   km.write_connection_file();ports=[getattr(km,x+'_port') for x in ['shell','iopub','stdin','hb','control']];policy.write_text(self.policy(folder,ports))
   def limits():resource.setrlimit(resource.RLIMIT_FSIZE,(self.limits['output_bytes'],self.limits['output_bytes']))
   output=(folder/'process.log').open('wb');env=self.environment(folder)
   try:
    await km.start_kernel(cwd=str(folder/'work'),env=env,stdout=output,stderr=output,start_new_session=True,preexec_fn=limits)
    pid=km.provisioner.pid;creation=psutil.Process(pid).create_time();identity={'kernel_id':kid,'pid':pid,'create_time':creation,'generation':str(uuid.uuid4()),'scope':list(key),'loopback_ports':ports,'owned_root':str(folder)};durable(folder/'identity.json',canonical(identity).encode())
    client=km.client();client.start_channels();await client.wait_for_ready(timeout=self.limits['startup_seconds'])
   except BaseException:
    try:await km.shutdown_kernel(now=True)
    except Exception:pass
    output.close();raise
   k={**identity,'key':key,'manager':km,'client':client,'folder':folder,'lock':asyncio.Lock(),'tainted':False,'last_used':time.monotonic(),'output':output,'ready':True,'language':language};self.live[key]=k;self.store.event({'kernel_ready':identity});return k
 def status(self,k):return {x:k[x] for x in ['kernel_id','pid','create_time','generation','scope','tainted','ready','language']}
 async def stop(self,k):
  k['tainted']=True;k['ready']=False
  try:await asyncio.wait_for(k['manager'].shutdown_kernel(now=True),timeout=5)
  except Exception:
   try:
    p=psutil.Process(k['pid'])
    if p.create_time()==k['create_time']:
     if os.getpgid(p.pid)==p.pid:os.killpg(p.pid,signal.SIGKILL)
     else:p.kill()
   except (psutil.NoSuchProcess,ProcessLookupError):pass
  k['client'].stop_channels();k['output'].close()
  for f in k['folder'].glob('connection-*.json'):f.unlink(missing_ok=True)
  self.live.pop(k['key'],None);self.store.event({'kernel_stopped':k['kernel_id'],'generation':k['generation']})
 async def stop_all(self):
  for k in list(self.live.values()):await self.stop(k)
 async def execute(self,k,code,cancel,timeout):
  client=k['client'];msg=client.execute(code,silent=False,store_history=False,allow_stdin=False,stop_on_error=True);start=time.monotonic();obs={'reply_ok':False,'idle':False,'error':False};logs=[];log_bytes=0;rich_bytes=0;truncated=False;error=None;reason=None;exit_code=None;reply_seen=False;rejected=[]
  async def channel(which):
   try:return await getattr(client,'get_'+which+'_msg')(timeout=.04)
   except asyncio.TimeoutError:return None
   except Exception as e:
    if type(e).__name__=='Empty':return None
    raise
  while True:
   if cancel.is_set():reason='CANCELLED';break
   if time.monotonic()-start>timeout:reason='TIMEOUT';break
   if not await k['manager'].is_alive():reason='KERNEL_EXIT';exit_code=await k['manager'].provisioner.poll();break
   for channel_name in ['iopub','shell']:
    m=await channel(channel_name)
    if m is None:continue
    if m.get('parent_header',{}).get('msg_id')!=msg:
     self.store.event({'late_or_unmatched_message':{'kernel_id':k['kernel_id'],'generation':k['generation'],'msg_type':m['header']['msg_type'],'parent_id':m.get('parent_header',{}).get('msg_id'),'expected':msg}});continue
    typ=m['header']['msg_type'];c=m['content']
    if typ=='execute_reply':reply_seen=True;obs['reply_ok']=c.get('status')=='ok';obs['error']|=c.get('status')=='error';error=error or (c.get('ename')+': '+c.get('evalue','') if c.get('ename') else None)
    elif typ=='status' and c['execution_state']=='idle':obs['idle']=True
    elif typ=='error':obs['error']=True;error=c.get('ename','Error')+': '+c.get('evalue','')
    elif typ=='stream':
     raw=c.get('text','').encode();remaining=max(0,self.limits['log_bytes']-log_bytes);text=raw[:remaining].decode(errors='replace');logs.append({'stream':c.get('name'),'text':text});log_bytes+=len(raw)
     if log_bytes>self.limits['log_bytes']:truncated=True;reason='LOG_LIMIT';break
    elif typ in ('display_data','execute_result','update_display_data'):
     size=len(canonical(c).encode());rich_bytes+=size;rejected.extend(c.get('data',{}).keys())
     self.store.event({'rich_output_rejected':{'kernel_id':k['kernel_id'],'msg_id':msg,'mime_types':list(c.get('data',{})),'bytes':size}})
     if rich_bytes>self.limits['rich_output_bytes']:reason='RICH_OUTPUT_LIMIT';break
   if reason or (reply_seen and obs['idle']):break
  if reason in ('CANCELLED','TIMEOUT','LOG_LIMIT','RICH_OUTPUT_LIMIT'):
   k['tainted']=True
   try:await k['manager'].interrupt_kernel()
   except Exception:pass
   deadline=time.monotonic()+self.limits['cancel_grace_seconds']
   while time.monotonic()<deadline and await k['manager'].is_alive():
    m=await channel('iopub')
    if m and m.get('parent_header',{}).get('msg_id')==msg and m['header']['msg_type']=='status' and m['content'].get('execution_state')=='idle':break
   await self.stop(k)
  elif reason=='KERNEL_EXIT':await self.stop(k)
  k['last_used']=time.monotonic()
  return {'msg_id':msg,'completion_observed':obs,'error':error,'termination_reason':reason,'kernel_process_exit_code':exit_code,'logs':logs,'logs_truncated':truncated,'rich_output_rejected':sorted(set(rejected)),'elapsed_monotonic_s':time.monotonic()-start,'request_status':('cancelled' if reason=='CANCELLED' else 'timeout' if reason=='TIMEOUT' else 'failed' if reason or obs['error'] or not obs['reply_ok'] or not obs['idle'] else 'succeeded')}
