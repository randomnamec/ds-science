#!/usr/bin/env python3
import urllib.request,urllib.error,json,pathlib,datetime,time
r=pathlib.Path(__file__).resolve().parents[2]
def call(x):
 req=urllib.request.Request('http://127.0.0.1:18971/phase1-control',data=json.dumps(x).encode(),headers={'x-phase1-test':'synthetic-local-only'})
 try:
  with urllib.request.urlopen(req) as response:return json.load(response)
 except urllib.error.HTTPError as e:raise RuntimeError(e.read().decode())
mode=__import__('sys').argv[1]
start=datetime.datetime.now(datetime.timezone.utc).isoformat()
before=call({'op':'snapshot'})
if mode=='disable':
 # Ensure a real scoped research agent is active before native bundle disposal.
 session='p1-dispose-'+str(int(time.time()*1000));call({'op':'create','project':'A','sessionId':session})
 before=call({'op':'snapshot'});assert any(a['id']==session and len(a['tools'])==3 for a in before['agents'])
 result=call({'op':'disable-science'});time.sleep(.25);after=call({'op':'snapshot'})
else:
 result=call({'op':'create','project':'A','sessionId':'p1-after-uninstall-'+str(int(time.time()*1000)),'preset':'standard'});after=call({'op':'snapshot'})
v={'test_mode':'REAL_HOST_NATIVE_LIFECYCLE','started_at':start,'ended_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'before':before,'operation':result,'after':after,'status':'FAIL'}
try:
 assert after['scienceServicePresent']==False
 assert all(not any(t['name'].startswith('science_') for t in a['tools']) for a in after['agents'])
 assert all(x['closed'] for x in after['streams'])
 v['status']='PASS'
finally:(r/'audit/phase1'/('native-lifecycle-'+mode+'.json')).write_text(json.dumps(v,indent=2)+'\n')
print(mode,v['status'],'service',after['scienceServicePresent'],'agents',len(after['agents']))
