#!/usr/bin/env python3
"""Synthetic credentials only. Never inherit the user's credential environment."""
import importlib.util,json,os,pathlib,pty,select,subprocess,sys,time,termios
R=pathlib.Path(__file__).resolve().parents[2];L=json.loads((R/'.phase3b/layout.json').read_text());A=pathlib.Path(L['area']);P=(A/'dsh-home/profiles/science/node_modules/dsh-lab-science').resolve();D=R/json.loads((R/'.phase3b/continuation.json').read_text())['evidence'];out=D/('credential-'+str(time.time_ns()));out.mkdir()
env={'PATH':'/usr/bin:/bin','HOME':str(A/'home'),'LANG':'en_US.UTF-8','PYTHONDONTWRITEBYTECODE':'1'}
module=str(P/'runtime/deepseek_auth.py');base="import importlib.util; s=importlib.util.spec_from_file_location('auth',"+repr(module)+"); a=importlib.util.module_from_spec(s); s.loader.exec_module(a); "
results=[]
def check(name,fn):
 try:detail=fn();results.append({'name':name,'status':'PASS','detail':detail});print('PASS',name)
 except Exception as e:results.append({'name':name,'status':'FAIL','error':type(e).__name__+': '+str(e)});print('FAIL',name)
def notty():
 p=subprocess.run(['/usr/bin/python3','-c',base+'a.resolve(interactive=True)'],input='',text=True,capture_output=True,env=env)
 assert p.returncode!=0 and 'CREDENTIAL_REQUIRES_LOCAL_TTY' in p.stderr
 return {'rejected':True,'stdin_fallback':False}
def terminal():
 code=base+"import termios,sys; before=termios.tcgetattr(sys.stdin.fileno()); value=a.resolve(interactive=True); assert value=='OWNED_SYNTHETIC_AUTH_ONLY'; del value; assert termios.tcgetattr(sys.stdin.fileno())==before; print('AUTH_RESOLVED_AND_TERMINAL_RESTORED')"
 pid,fd=pty.fork()
 if pid==0:os.execve('/usr/bin/python3',['/usr/bin/python3','-c',code],env)
 data=b'';sent=False;deadline=time.monotonic()+8
 try:
  while time.monotonic()<deadline:
   if select.select([fd],[],[],.1)[0]:
    try:chunk=os.read(fd,4096)
    except OSError:break
    if not chunk:break
    data+=chunk
    if b'(hidden, memory only)' in data and not sent:
     assert not termios.tcgetattr(fd)[3]&termios.ECHO
     os.write(fd,b'OWNED_SYNTHETIC_AUTH_ONLY\n');sent=True
   if b'AUTH_RESOLVED_AND_TERMINAL_RESTORED' in data:break
  _,status=os.waitpid(pid,0);assert os.waitstatus_to_exitcode(status)==0
 finally:os.close(fd)
 assert sent and b'OWNED_SYNTHETIC_AUTH_ONLY' not in data
 (out/'pty-transcript.txt').write_bytes(data)
 return {'input_echoed':False,'terminal_restored':True,'synthetic_only':True}
def noecho_failure():
 code=base+"a.sys.stdin.isatty=lambda:True; a.sys.stderr.isatty=lambda:True; a.os.open=lambda *x:3; a.termios.tcgetattr=lambda fd:[0,0,0,a.termios.ECHO,0,0,[]]; a.termios.tcsetattr=lambda *x:None; a.os.close=lambda *x:None; a.resolve(interactive=True)"
 p=subprocess.run(['/usr/bin/python3','-c',code],input='',text=True,capture_output=True,env=env)
 assert p.returncode!=0 and 'CREDENTIAL_ECHO_DISABLE_FAILED' in p.stderr
 return {'failed_closed':True,'fallback':False}
def environment_ref():
 # Deliberately invalid unrelated candidate: only the explicit test env is read.
 e={**env,'UNRELATED_KEY':'DO_NOT_READ','DSH_SCIENCE_DEEPSEEK_API_KEY':'OWNED_SYNTHETIC_AUTH_ONLY'}
 code=base+"value=a.resolve(); assert value=='OWNED_SYNTHETIC_AUTH_ONLY'; import os; assert 'DSH_SCIENCE_DEEPSEEK_API_KEY' not in os.environ; del value; print('RESOLVED_WITHOUT_VALUE_OUTPUT')"
 p=subprocess.run(['/usr/bin/python3','-c',code],text=True,capture_output=True,env=e);assert p.returncode==0 and 'OWNED_SYNTHETIC' not in p.stdout+p.stderr
 return {'exact_reference_only':True,'removed_before_child_spawn':True}
check('non-TTY refuses hidden-input fallback',notty)
check('actual controlling PTY disables echo and restores terminal',terminal)
check('failure to suppress echo stops before input',noecho_failure)
check('exact env reference resolves in auth component without output',environment_ref)
(out/'results.json').write_text(json.dumps({'status':'PASS' if all(r['status']=='PASS' for r in results) else 'FAIL','real_credentials_read':False,'official_model_requests':0,'results':results},indent=2)+'\n')
print(out/'results.json');sys.exit(0 if all(r['status']=='PASS' for r in results) else 1)
