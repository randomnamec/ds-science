"""Private JSON-lines executor. Only registered, reviewed fixture code may enter real kernels."""
import asyncio,base64,csv,io,json,math,os,pathlib,platform,signal,subprocess,sys,time,traceback
from PIL import Image,ImageStat
import jsonschema,jupyter_client,ipykernel,matplotlib
from store import Store,ScienceError,bounded_read,canonical,digest,identity,uid,durable
from kernels import Kernels
from research import Research

class Broker:
 def __init__(self,config):
  self.config=config;self.prefix=pathlib.Path(config['prefix']);self.state=pathlib.Path(config['state_root']);self.resources=pathlib.Path(__file__).resolve().parent.parent;self.store=Store(self.state/'authority');self.recovery=self.store.recover();self.pending={};self.tasks={}
  self.limits={'input_file_bytes':16777216,'input_total_bytes':67108864,'output_bytes':67108864,'log_bytes':65536,'rich_output_bytes':262144,'execution_seconds':120,'startup_seconds':120,'cancel_grace_seconds':5,'max_kernels':2,**config.get('limits',{})}
  self.kernels=Kernels(self.state/'kernels',self.prefix,self.store,self.limits);self.catalog=json.loads((self.resources/'examples/catalog.json').read_text());self.schema=json.loads((self.resources/'schemas/science-execution-v2.schema.json').read_text());self.environ=self.observe_environment();self.research=Research(self)
 def observe_environment(self):
  if not (self.prefix/'bin/R').exists() or pathlib.Path(sys.prefix).resolve()!=self.prefix.resolve():raise ScienceError('SCIENCE_ENVIRONMENT_INVALID')
  env=self.kernels.environment(self.state);probe=subprocess.run([str(self.prefix/'bin/R'),'--vanilla','--slave','-e','cat(jsonlite::toJSON(list(version=R.version.string,IRkernel=as.character(packageVersion("IRkernel")),libraries=.libPaths(),png=capabilities("png")),auto_unbox=TRUE))'],capture_output=True,text=True,env=env,timeout=30)
  if probe.returncode:raise ScienceError('SCIENCE_R_ENVIRONMENT_UNAVAILABLE')
  r=json.loads(probe.stdout);lock=json.loads((self.prefix/'science-lock.json').read_text());packages=[{k:p[k] for k in ['name','version','build','sha256','license']} for p in lock['packages']]
  observed=[json.loads(f.read_text()) for f in (self.prefix/'conda-meta').glob('*.json')]
  installed={x['name']:(x['version'],x['build'],x.get('sha256')) for x in observed}
  for package in packages:
   if installed.get(package['name'])!=(package['version'],package['build'],package['sha256']):raise ScienceError('SCIENCE_LOCK_METADATA_MISMATCH')
  if len(installed)!=len(packages):raise ScienceError('SCIENCE_UNDECLARED_ENVIRONMENT_PACKAGE')
  stable={'python':platform.python_version(),'r':r['version'],'jupyter_client':jupyter_client.__version__,'ipykernel':ipykernel.__version__,'IRkernel':r['IRkernel'],'matplotlib':matplotlib.__version__,'packages':packages,'platform':platform.machine(),'timezone':'UTC','locale':'en_US.UTF-8','threads':1,'policy':'SYNTHETIC_DEV_ONLY'}
  observed_paths={'python':sys.executable,'prefix':str(self.prefix),'r_libraries':r['libraries']}
  return {'id':identity('environment-instance',{'spec':stable,'paths':observed_paths}),'environment_spec_id':identity('environment-spec',stable),**stable,'observed_paths':observed_paths,'r_png':r['png']}
 def context(self,c):
  p=c.get('project_id');agent=c.get('agent_scope');root=c.get('project_root')
  if not isinstance(p,str) or not isinstance(agent,str) or root not in self.config['project_roots']:raise ScienceError('SCIENCE_CONTEXT_DENIED')
  self.store.project(p);return p,agent,pathlib.Path(root)
 def snapshot(self,c,args):
  p,agent,root=self.context(c);b=bounded_read(root,args['relative_path'],self.limits['input_file_bytes']);ref=self.store.blob(b)
  return self.store.put(p,'DatasetSnapshot',{'kind':'DatasetSnapshot','source_relative_path':args['relative_path'],'materialized_name':'data.csv','content':ref,'synthetic':True,'snapshot_consistency':'single descriptor; source must be quiescent'},args.get('revision'))
 def recipe(self,c,args):
  p,agent,root=self.context(c);snapshot=self.store.get(p,args['snapshot_id'],'DatasetSnapshot');self.store.bytes(snapshot['content']);key=args['language']+':'+args['code_id'];item=self.catalog.get(key)
  if not item:raise ScienceError('SCIENCE_CODE_NOT_REVIEWED')
  source=bounded_read(self.resources/'examples',item['file'])
  if digest(source)!=item['sha256']:raise ScienceError('SCIENCE_REVIEWED_CODE_CHANGED')
  params=args.get('parameters',{})
  if not isinstance(params,dict) or set(params)-{'seed','scale','probe_path'} or len(canonical(params))>1024:raise ScienceError('SCIENCE_PARAMETERS_DENIED')
  if 'scale' in params and (type(params['scale']) not in (int,float) or not math.isfinite(params['scale']) or abs(params['scale'])>100):raise ScienceError('SCIENCE_PARAMETERS_DENIED')
  if 'seed' in params and (type(params['seed']) is not int or not 0<=params['seed']<2**32):raise ScienceError('SCIENCE_PARAMETERS_DENIED')
  if 'probe_path' in params and (not isinstance(params['probe_path'],str) or len(params['probe_path'])>1024 or '\x00' in params['probe_path']):raise ScienceError('SCIENCE_PARAMETERS_DENIED')
  if 'probe_path' in params and (args['code_id']!='file_probe' or not any(pathlib.Path(params['probe_path']).is_relative_to(pathlib.Path(x)) for x in self.config['project_roots'])):raise ScienceError('SCIENCE_PROBE_SCOPE_DENIED')
  with self.store.transaction(p,args.get('revision')):
   code=self.store.put(p,'CodeSnapshot',{'kind':'CodeSnapshot','language':item['language'],'reviewed_id':key,'content':self.store.blob(source)})
   env=self.store.put(p,'EnvironmentRecord',{**self.environ,'id':identity('environment',{'project':p,'environment':self.environ['id']}),'kind':'EnvironmentRecord'})
   value={'kind':'AnalysisRecipe','snapshot_id':snapshot['id'],'code_id':code['id'],'environment_id':env['id'],'language':item['language'],'parameters':params,'seed':params.get('seed',7),'ordered_units':[code['id']],'expected_outputs':item['expected_outputs'],'checks':{'atol':1e-10,'rtol':1e-8,'synthetic_oracle':'group CSV 12 rows; control n6 mean100; treated n6 mean70; difference -30','plot':'decoded PNG >=320x240, nonuniform; numeric plotting data; no byte equality'},'cwd_rule':'fresh broker work directory; registered data.csv and parameters.json only','reviewed_code_id':key}
   return self.store.put(p,'AnalysisRecipe',value)
 async def run(self,c,args,cancel):
  p,agent,root=self.context(c);recipe=self.store.get(p,args['recipe_id'],'AnalysisRecipe');code=self.store.get(p,recipe['code_id'],'CodeSnapshot');snapshot=self.store.get(p,recipe['snapshot_id'],'DatasetSnapshot');env=self.store.get(p,recipe['environment_id'],'EnvironmentRecord')
  if env['packages']!=self.environ['packages']:raise ScienceError('SCIENCE_ENVIRONMENT_MISMATCH')
  recipe_environment_id=env['id'];env=self.store.put(p,'EnvironmentRecord',{**self.environ,'id':identity('environment',{'project':p,'environment':self.environ['id']}),'kind':'EnvironmentRecord'})
  timeout=args.get('timeout_s',self.limits['execution_seconds'])
  if not isinstance(timeout,(int,float)) or not 0<timeout<=self.limits['execution_seconds']:raise ScienceError('SCIENCE_TIMEOUT_INVALID')
  receipt={'schema_version':'2.0','run_id':uid('run'),'project_id':p,'agent_scope':agent,'request_id':c['request_id'],'host_session':agent,'tool_call_id':c.get('tool_call_id'),'request_key':args['request_key'],'execution_backend':'JUPYTER_KERNEL','language':recipe['language'],'request_status':'queued','kernel_process_exit_code':None,'kernel_process_exit_semantics':'null unless actual process exit observed; request is not a subprocess','completion_observed':{'reply_ok':False,'idle':False,'error':False},'artifact_commit':'NOT_RUN','artifacts':[],'reproduction':'NOT_RUN','test_mode':'SYNTHETIC_DEV_ONLY','snapshot_id':snapshot['id'],'code_id':code['id'],'recipe_id':recipe['id'],'environment_id':env['id'],'recipe_environment_id':recipe_environment_id,'environment_spec_id':self.environ['environment_spec_id'],'observed_prefix':str(self.prefix),'parameters':recipe['parameters'],'seed':recipe['seed'],'started_at':time.time(),'resource_policy':self.limits,'resource_enforcement':{'wall_time':'broker deadline','file_size':'RLIMIT_FSIZE + total output validation','log_bytes':'broker bound','memory':'NOT_ENFORCED; OOM NOT_RUN','network':'macOS sandbox loopback only','filesystem':'per-kernel read/write allowlist; same-user hostile process assurance NOT_CLAIMED'},'termination_reason':None,'error':None,'logs':[],'logs_truncated':False}
  receipt,new=self.store.reserve(p,agent,args['request_key'],receipt)
  if not new:
   if receipt['recipe_id']!=recipe['id']:raise ScienceError('SCIENCE_REQUEST_KEY_CONFLICT')
   return receipt
  k=None;started=time.monotonic();self.pending[receipt['run_id']]=cancel
  try:
   if cancel.is_set():receipt.update(request_status='cancelled',termination_reason='CANCELLED_BEFORE_START');return receipt
   data=self.store.bytes(snapshot['content']);source=self.store.bytes(code['content']).decode()
   k=await self.kernels.get(p,agent,env['id'],recipe['language'],fresh=args.get('fresh',False))
   receipt.update(kernel_id=k['kernel_id'],kernel_generation=k['generation'],process_identity={'pid':k['pid'],'create_time':k['create_time']})
   async with k['lock']:
    if cancel.is_set():receipt.update(request_status='cancelled',termination_reason='CANCELLED_WHILE_QUEUED');return receipt
    if k['tainted']:raise ScienceError('SCIENCE_KERNEL_TAINTED')
    work=k['folder']/'work'/receipt['run_id'];work.mkdir();durable(work/'data.csv',data);durable(work/'parameters.json',canonical(recipe['parameters']).encode());(work/'data.csv').chmod(0o444)
    receipt.update(request_status='running',working_directory=str(work));self.store.update_run(receipt)
    if recipe['language']=='python':init='import os,json\nos.chdir('+repr(str(work))+')\nparameters=json.load(open("parameters.json"))\n'
    else:init='setwd('+json.dumps(str(work))+');parameters <- jsonlite::fromJSON("parameters.json");\n'
    result=await self.kernels.execute(k,init+source,cancel,timeout);receipt.update(result)
    if receipt['request_status']=='succeeded':
     try:
      receipt['artifacts']=self.store.seal(p,receipt['run_id'],work,recipe['expected_outputs']);receipt['artifact_commit']='committed'
     except Exception as e:receipt.update(request_status='failed',artifact_commit='incomplete',error=str(e),termination_reason='ARTIFACT_VALIDATION_FAILED')
    else:receipt['artifact_commit']='incomplete'
    return receipt
  except Exception as e:receipt.update(request_status='failed',error=str(e),termination_reason='EXECUTOR_ERROR',artifact_commit='incomplete');return receipt
  finally:
   self.pending.pop(receipt['run_id'],None);receipt['ended_at']=time.time();receipt['elapsed_monotonic_s']=time.monotonic()-started;jsonschema.validate(receipt,self.schema);self.store.update_run(receipt);self.store.event({'run_settled':receipt['run_id'],'request_status':receipt['request_status']})
 def check(self,c,args):
  p,agent,root=self.context(c);run=self.store.run(p,args['run_id']);checks=[];detail={};error=None
  try:
   if run['request_status']!='succeeded' or run['artifact_commit']!='committed':raise ScienceError('SCIENCE_NO_SUCCESSFUL_EXECUTION')
   artifacts={a['name']:self.store.artifact_bytes(p,a['id']) for a in run['artifacts']}
   recipe=self.store.get(p,run['recipe_id'],'AnalysisRecipe')
   if not all(n in artifacts for n in ['summary.csv','plotdata.csv','plot.png']):raise ScienceError('SCIENCE_EXPECTED_OUTPUT_MISSING')
   rows=list(csv.DictReader(io.StringIO(artifacts['summary.csv'].decode())));plots=list(csv.DictReader(io.StringIO(artifacts['plotdata.csv'].decode())))
   if len(rows)!=2 or len(plots)!=12 or set(rows[0])!={'group','n','mean','unit'} or set(plots[0])!={'sample_id','group','value','unit'}:raise ScienceError('SCIENCE_TABLE_SHAPE')
   expected={'control':100.0,'treated':70.0};scale=recipe['parameters'].get('scale',1)
   def close(a,b):return math.isfinite(a) and abs(a-b)<=1e-10+1e-8*abs(b)
   if [x['group'] for x in rows]!=['control','treated']:raise ScienceError('SCIENCE_GROUP_ORDER')
   for x in rows:
    if int(x['n'])!=6 or not close(float(x['mean']),expected[x['group']]*scale) or x['unit']!='synthetic_units':raise ScienceError('SCIENCE_ORACLE_MISMATCH')
   ids=[f'C{i:02d}' for i in range(1,7)]+[f'T{i:02d}' for i in range(1,7)];vals=[100,105,110,95,90,100,65,70,75,70,60,80]
   if [x['sample_id'] for x in plots]!=ids:raise ScienceError('SCIENCE_SAMPLE_ID_MISMATCH')
   for i,x in enumerate(plots):
    if x['group']!=('control' if i<6 else 'treated') or x['unit']!='synthetic_units' or not close(float(x['value']),vals[i]*scale):raise ScienceError('SCIENCE_PLOTDATA_MISMATCH')
   with Image.open(io.BytesIO(artifacts['plot.png'])) as im:
    im.load()
    if im.format!='PNG' or im.width<320 or im.height<240 or max(ImageStat.Stat(im.convert('RGB')).var)<1:raise ScienceError('SCIENCE_PLOT_INVALID')
    detail={'format':im.format,'width':im.width,'height':im.height,'plot_comparison':'numeric plotdata plus decoded raster structure; no pixel/byte equality','means':[float(x['mean']) for x in rows],'difference':float(rows[1]['mean'])-float(rows[0]['mean'])}
   status='PASS'
  except Exception as e:status='FAIL';error=str(e)
  return self.store.put(p,'CheckRecord',{'id':uid('check'),'kind':'CheckRecord','run_id':run['run_id'],'status':status,'details':detail,'error':error,'method':'independent frozen synthetic oracle; not scientific peer review','created_at':time.time()})
 async def reproduce(self,c,args,cancel):
  p,agent,root=self.context(c);old=self.store.run(p,args['run_id']);old_check=self.check(c,{'run_id':old['run_id']});new=await self.run(c,{'recipe_id':old['recipe_id'],'request_key':args['request_key'],'fresh':True},cancel);new_check=self.check(c,{'run_id':new['run_id']})
  status='PASS' if old_check['status']==new_check['status']=='PASS' and old.get('kernel_generation')!=new.get('kernel_generation') and old.get('working_directory')!=new.get('working_directory') else 'FAIL'
  return self.store.put(p,'ReproductionRecord',{'id':uid('reproduction'),'kind':'ReproductionRecord','source_run_id':old['run_id'],'replay_run_id':new['run_id'],'source_check_id':old_check['id'],'replay_check_id':new_check['id'],'recipe_id':old['recipe_id'],'status':status,'clean_kernel':True,'clean_working_directory':True,'comparison':'frozen numeric oracle, identities, headers, units, missingness, ordering and decoded PNG structure','model_live_test':'NOT_RUN'})
 def report(self,c,args):
  p,agent,root=self.context(c);run=self.store.run(p,args['run_id']);facts=self.store.list(p)
  checks=[x for x in facts if x.get('kind')=='CheckRecord' and x.get('run_id')==run['run_id']]
  reproductions=[x for x in facts if x.get('kind')=='ReproductionRecord' and x.get('source_run_id')==run['run_id']]
  lines=['# 合成科研执行报告','', 'SYNTHETIC — 仅合成数据。未调用外部模型。', '', '## 实际执行', '', '语言：'+run['language'], '执行状态：'+run['request_status'], '成果提交：'+run['artifact_commit'], 'MODEL_LIVE_TEST: NOT_RUN', '', '## 记录引用', '']
  for key in ['project_id','snapshot_id','code_id','environment_id','recipe_id','run_id']:lines.append('- '+key+': '+str(run[key]))
  lines+=['- artifact_id: '+x['id'] for x in run['artifacts']]
  lines+=['- check_id: '+x['id']+'; '+x['status'] for x in checks]
  lines+=['- reproduction_id: '+x['id']+'; '+x['status'] for x in reproductions]
  summary=next((x for x in run['artifacts'] if x['name']=='summary.csv'),None)
  if summary:
   lines+=['','## 登记的计算结果','','```csv',self.store.artifact_bytes(p,summary['id']).decode().strip(),'```']
  lines+=['','## 限制与下一步','','确定性核查验证数值、表格身份和 PNG 结构；不代表研究设计、统计推断、临床结论或独立科学审查。图像未比较像素或字节相等。','本阶段仅支持审核清单中的合成代码；任意代码、真实科研数据、远程任务与模型 live 测试未授权。','检查完整配方及回执；变更输入、代码、参数或环境后登记新版本并显式复跑。']
  text='\n'.join(lines)+'\n';ref=self.store.blob(text.encode());value=self.store.put(p,'ReportRecord',{'kind':'ReportRecord','run_id':run['run_id'],'content':ref,'check_ids':[x['id'] for x in checks],'reproduction_ids':[x['id'] for x in reproductions],'synthetic':True,'generator':'deterministic-template-no-model'});return {**value,'markdown':text}
 async def dispatch(self,op,c,args,cancel):
  if op=='doctor':return {'status':'READY','environment':self.environ,'limits':self.limits,'isolation':'SYNTHETIC_DEV_ONLY','model_live_test':'NOT_RUN','recovery':self.recovery,'research_policy':self.research.policy,'public_budget':self.research.budget.summary(),'kernels':[self.kernels.status(k) for k in self.kernels.live.values()]}
  if op.startswith('research_'):return await self.research.dispatch(op,c,args,cancel)
  p,agent,root=self.context(c)
  if op=='record':return self.store.run(p,args['record_id']) if args['record_id'].startswith('run-') else self.store.get(p,args['record_id'])
  if op=='report':return self.report(c,args)
  if op=='snapshot':return self.snapshot(c,args)
  if op=='recipe':return self.recipe(c,args)
  if op=='execute':return await self.run(c,args,cancel)
  if op=='check':return self.check(c,args)
  if op=='reproduce':return await self.reproduce(c,args,cancel)
  if op=='resume':return {'project_id':p,'revision':self.store.project(p),'recovery':self.recovery,'facts':self.store.list(p),'runs':[json.loads(x[0]) for x in self.store.db.execute('SELECT payload FROM runs WHERE project=?',(p,))],'auto_executed':False}
  if op=='artifact':
   b=self.store.artifact_bytes(p,args['artifact_id']);v=self.store.get(p,args['artifact_id'],'ArtifactVersion');return {'version':v,'base64':base64.b64encode(b).decode()}
  if op=='kernel':
   action=args['action'];language=args['language'];env_id=identity('environment',{'project':p,'environment':self.environ['id']});key=(p,agent,env_id,language);k=self.kernels.live.get(key)
   if action=='start':k=await self.kernels.get(p,agent,env_id,language);return self.kernels.status(k)
   if action=='status':return self.kernels.status(k) if k else {'ready':False,'language':language}
   if action in ('interrupt','shutdown'):
    for run_id,event in self.pending.items():
     # Pending requests can belong to other projects. A scoped lifecycle request
     # must neither fail on nor interrupt another project's kernel.
     try:run=self.store.run(p,run_id)
     except ScienceError:continue
     if run.get('kernel_id')==(k or {}).get('kernel_id'):event.set()
    if k and not k['lock'].locked():await self.kernels.stop(k)
    return {'action':action,'requested':True}
  raise ScienceError('SCIENCE_OPERATION_DENIED')

async def main():
 config=json.loads(pathlib.Path(sys.argv[1]).read_text());broker=Broker(config);tasks={};cancels={};writers=set();loop=asyncio.get_running_loop();stop=asyncio.Event();connected=False
 for sig in [signal.SIGTERM,signal.SIGINT]:loop.add_signal_handler(sig,stop.set)
 async def connection(reader,writer):
  nonlocal connected
  if connected:writer.close();return
  connected=True;writers.add(writer)
  def emit(x):writer.write((canonical(x)+'\n').encode())
  async def perform(item):
   ident=item['id'];event=asyncio.Event();cancels[ident]=event
   try:value=await broker.dispatch(item['op'],item.get('context',{}),item.get('args',{}),event);emit({'id':ident,'ok':True,'value':value});await writer.drain()
   except Exception as e:emit({'id':ident,'ok':False,'error':str(e)[:2048]});await writer.drain()
   finally:cancels.pop(ident,None);tasks.pop(ident,None)
  emit({'event':'ready','model_live_test':'NOT_RUN'});await writer.drain()
  try:
   while not stop.is_set():
    line=await reader.readline()
    if not line:
     # Host disappeared: leave unfinished facts unknown, never infer successful completion.
     broker.store.event({'host_connection_lost':True});os._exit(88)
    if len(line)>65536:raise ScienceError('SCIENCE_MESSAGE_TOO_LARGE')
    item=json.loads(line)
    if item.get('op')=='cancel':
     if item.get('target') in cancels:cancels[item['target']].set()
    elif item.get('op')=='shutdown':broker.store.event({'executor_shutdown_requested':True});stop.set();break
    else:
     if item['id'] in tasks:emit({'id':item['id'],'ok':False,'error':'SCIENCE_DUPLICATE_TRANSPORT_ID'})
     else:tasks[item['id']]=asyncio.create_task(perform(item))
  finally:
   connected=False;writers.discard(writer);writer.close()
   try:await writer.wait_closed()
   except (ConnectionError,OSError):pass
 socket_path=pathlib.Path(config['socket_path']);socket_path.unlink(missing_ok=True)
 server=await asyncio.start_unix_server(connection,path=str(socket_path),limit=65537);os.chmod(socket_path,0o600)
 print(canonical({'event':'broker_listening','mode':'SYNTHETIC_DEV_ONLY','model_live_test':'NOT_RUN'}),flush=True)
 try:await stop.wait()
 finally:
  server.close()
  for e in cancels.values():e.set()
  if tasks:
   try:await asyncio.wait_for(asyncio.gather(*list(tasks.values()),return_exceptions=True),timeout=10)
   except asyncio.TimeoutError:pass
  await broker.kernels.stop_all()
  # Python 3.12 Server.wait_closed waits for active transports as well.
  # Close owned client streams before waiting; never deadlock disposal on IPC.
  for writer in list(writers):writer.close()
  await asyncio.wait_for(server.wait_closed(),timeout=2)
  broker.research.budget.close();broker.store.db.close();socket_path.unlink(missing_ok=True)
if __name__=='__main__':
 # The trusted broker has no model adapter or arbitrary network operation; block Python socket egress.
 # Kernels are untrusted with respect to execution outputs and receive independent OS policies.
 from public_http import install_socket_guard
 install_socket_guard()
 asyncio.run(main())
