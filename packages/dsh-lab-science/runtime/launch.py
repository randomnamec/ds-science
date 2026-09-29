#!/usr/bin/env python3
"""Explicit offline local launch from an installed package; never downloads or modifies global software."""
import argparse,datetime,json,os,pathlib,re,signal,subprocess,sys,time,threading
PACKAGE=pathlib.Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--config',required=True);args=parser.parse_args();config=json.loads(pathlib.Path(args.config).read_text())
if config.get('mode')!='SYNTHETIC_DEV_ONLY':raise SystemExit('Only reviewed synthetic development is enabled')
def path(name):
 p=pathlib.Path(config[name]);assert p.is_absolute() and p==p.resolve(),name;return p
area=path('area');prefix=path('prefix');dsh_home=path('dsh_home');cli=path('host_cli');node=path('node');port=config['port'];assert 1024<=port<=65535
for p in [area/'home',area/'tmp',area/'logs',dsh_home]:p.mkdir(parents=True,exist_ok=True)
projects=config['project_roots'];assert all(pathlib.Path(x).is_absolute() and pathlib.Path(x).resolve()==pathlib.Path(x) for x in projects)
state=dsh_home/'science-execution';state.mkdir(exist_ok=True);(state/'tmp').mkdir(exist_ok=True)
sock=area/'broker.sock';assert len(str(sock).encode())<100
stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ');env={'PATH':str(prefix/'bin')+':'+str(node.parent)+':/usr/bin:/bin','HOME':str(area/'home'),'TMPDIR':str(area/'tmp'),'XDG_CONFIG_HOME':str(area/'home/config'),'XDG_DATA_HOME':str(area/'home/data'),'XDG_CACHE_HOME':str(area/'home/cache'),'DSH_HOME':str(dsh_home),'SCIENCE_BROKER_SOCKET':str(sock),'PYTHONNOUSERSITE':'1','PYTHONDONTWRITEBYTECODE':'1','PYTHONUNBUFFERED':'1','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','TZ':'UTC','LANG':'en_US.UTF-8','R_ENVIRON_USER':'/dev/null','R_PROFILE_USER':'/dev/null','R_LIBS_USER':str(prefix/'lib/R/library'),'NO_COLOR':'1','CI':'1'}
# Test-only observations are explicit optional configuration, never ambient environment inheritance.
if config.get('model_socket'):
 model_socket=pathlib.Path(config['model_socket']);assert model_socket.parent==area and model_socket.is_socket()
 env['SCIENCE_MODEL_SOCKET']=str(model_socket)
for key,value in config.get('test_environment',{}).items():
 if not key.startswith(('PHASE2_','PHASE3_')):raise SystemExit('Unapproved test environment key')
 env[key]=value
worker_config={'prefix':str(prefix),'state_root':str(state),'project_roots':projects,'socket_path':str(sock),'public_knowledge':config.get('public_knowledge',{'enabled':False})};config_path=area/'broker-config.json';config_path.write_text(json.dumps(worker_config));config_path.chmod(0o600)
read=[str(area),str(dsh_home),str(cli.parents[2]),str(node.parent.parent),str(PACKAGE),*projects,'/System','/usr','/Library','/private/etc','/private/var/db','/private/var/folders','/bin','/sbin','/dev']
policy='(version 1)\n(allow default)\n(deny file-read-data)\n(deny file-write*)\n(deny network*)\n(allow file-read-metadata file-map-executable)\n(allow file-read-data (vnode-type DIRECTORY) '+''.join('(subpath '+json.dumps(x)+')' for x in read)+')\n(allow file-write* (subpath '+json.dumps(str(area))+') (subpath '+json.dumps(str(dsh_home))+') (subpath "/dev"))\n(allow network-bind (local ip "localhost:'+str(port)+'"))\n(allow network-inbound (local ip "localhost:'+str(port)+'"))\n(allow network-outbound (remote ip "localhost:'+str(port)+'") (remote unix-socket))\n'
for manifest in config.get('declared_manifests',[]):
 p=pathlib.Path(manifest);assert p.is_absolute() and p.name=='package.json';policy+='(allow file-read-data (literal '+json.dumps(str(p))+'))\n'
policy_path=area/'host.sb';policy_path.write_text(policy)
broker=None;brokerlog=(area/'logs'/(stamp+'-broker.log')).open('w')
if (prefix/'bin/python').is_file() and (prefix/'bin/R').is_file() and (prefix/'science-lock.json').is_file():
 sock.unlink(missing_ok=True)
 broker=subprocess.Popen([str(prefix/'bin/python'),'-s',str(PACKAGE/'worker/broker.py'),str(config_path)],cwd=area,env=env,stdout=brokerlog,stderr=subprocess.STDOUT,start_new_session=True)
 deadline=time.monotonic()+45
 while not sock.exists() and broker.poll() is None and time.monotonic()<deadline:time.sleep(.05)
 if not sock.exists():
  if broker.poll() is None:broker.terminate();broker.wait(timeout=15)
  print('SCIENCE_BROKER_UNAVAILABLE: doctor will report unavailable; no kernel execution',flush=True)
else:print('SCIENCE_ENVIRONMENT_UNAVAILABLE: explicit bootstrap required; no automatic installation',flush=True)
cmd=['/usr/bin/sandbox-exec','-f',str(policy_path),str(node),str(cli),'--profile',config.get('profile','science'),'--host','127.0.0.1','--port',str(port),'--no-open']
host=subprocess.Popen(cmd,cwd=pathlib.Path.cwd(),env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,start_new_session=True)
if broker:threading.Thread(target=broker.wait,daemon=True,name='science-broker-reaper').start()
(area/'processes.json').write_text(json.dumps({'host_pid':host.pid,'broker_pid':broker.pid if broker else None,'host_command':cmd,'started_at':stamp,'package':str(PACKAGE)},indent=2)+'\n')
def stop(*_):
 if host.poll() is None:host.terminate()
for sig in [signal.SIGTERM,signal.SIGINT]:signal.signal(sig,stop)
with (area/'logs'/(stamp+'-host.log')).open('w') as f:
 for line in host.stdout:
  safe=re.sub(r'(?i)([?&](?:token|key|auth)=)[^\s&#]+',r'\1[REDACTED]',line);f.write(safe);f.flush()
  if 'fatal' in safe.lower() or 'warning' in safe.lower():print(safe,end='',flush=True)
code=host.wait()
if broker and broker.poll() is None:
 if code!=0:broker.kill()
 else:broker.terminate()
 try:broker.wait(timeout=15)
 except subprocess.TimeoutExpired:broker.kill();broker.wait()
brokerlog.close();(area/'logs'/(stamp+'-exit.json')).write_text(json.dumps({'host_exit_code':code,'broker_exit_code':broker.returncode if broker else None,'model_live_test':'NOT_RUN','finished_at':datetime.datetime.now(datetime.timezone.utc).isoformat()},indent=2)+'\n');sys.exit(code)
