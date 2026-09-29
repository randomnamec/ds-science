#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Supplement-authorized Phase 3B continuation. --prepare reads no key or network.

--live uses the same formal grant, installed host and persistent ledger. Only
the provider authentication component handles the key; no stdin fallback.
"""
import argparse, hashlib, importlib.util, json, os, pathlib, re, signal, subprocess, sys, time
from record import ROOT as R, AREA as A, environment

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def installed(): return (A/'dsh-home/profiles/science/node_modules/dsh-lab-science').resolve(strict=True)
def check_preparation(require_local=True):
    L=json.loads((R/'.phase3b/layout.json').read_text())
    proof=json.loads((R/'.phase3b/capacity-proof.json').read_text())
    for field,rel in [('authorization_sha256','PHASE3B_AUTHORIZATION.md'),('proposal_sha256','docs/PHASE3_MODEL_BUDGET_PROPOSAL.md'),('plan_sha256','docs/PHASE3B_TEST_PLAN.json'),('addendum_sha256','PHASE3B_UNBLOCK_ADDENDUM.md')]:
        assert digest(R/rel)==proof[field], 'FORMAL_AUTHORIZATION_OR_FREEZE_CHANGED'
    assert (A/'host/cli/lib/bin.js').is_file() and pathlib.Path(L['prefix'],'bin/python').is_file()
    assert digest(A/'host/cli/lib/bin.js')=='935e95d05f4dc70a8a013eea59da80028946b5c139e45c6351dcaf2810ca00a1', 'HOST_LOCK_CHANGED'
    p=installed();meta=json.loads((p/'package.json').read_text());source=R/'packages/dsh-lab-science'
    for f in source.rglob('*'):
        if f.is_file() and '__pycache__' not in f.parts: assert (p/f.relative_to(source)).read_bytes()==f.read_bytes(), 'INSTALLED_SOURCE_MISMATCH'
    native=(p.parent/'@deepseek-ai/dsh-llm-deepseek/lib/index.js').resolve()
    assert native.read_bytes()==(A/'host/node_modules/@deepseek-ai/dsh-llm-deepseek/lib/index.js').read_bytes(), 'NATIVE_ADAPTER_LOCK_CHANGED'
    driver=A/'dsh-home/profiles/science/node_modules/phase3-test-driver'
    for name in ['index.mjs','privacy-probes.mjs']:
        assert (driver/name).read_bytes()==(R/'tests/phase3b/driver'/name).read_bytes(), 'INSTALLED_TEST_DRIVER_MISMATCH'
    assert pathlib.Path(L['model_ledger']).is_file(), 'ORIGINAL_LEDGER_MISSING_NO_RESET'
    command="import {PersistentModelBudget as B} from "+json.dumps((p/'src/model-budget.mjs').as_uri())+";const b=new B(process.argv[1]);const s=b.snapshot();b.close();console.log(JSON.stringify(s));"
    result=subprocess.run([L['node'],'--input-type=module','-e',command,L['model_ledger']],env=environment(),capture_output=True,text=True,check=True)
    snapshot=json.loads(result.stdout)
    from decimal import Decimal
    total=sum(Decimal(snapshot[k]) for k in ['usage_estimated_USD','unknown_reserved_USD','active_reserved_USD'])
    assert snapshot['request_count']<80 and not snapshot['blocked'] and total+Decimal('0.316972800')<=Decimal('0.48'), 'INSUFFICIENT_REMAINING_CUMULATIVE_BUDGET'
    cfg=json.loads((R/'.phase3b/repair-config.json').read_text())
    import copy
    check=copy.deepcopy(cfg);repair=check.pop('proof')
    assert hashlib.sha256(json.dumps(check,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()==repair['configuration_sha256'], 'REPAIR_CONFIGURATION_CHANGED'
    assert digest(R/cfg['authorization'])==repair['authorization_sha256'], 'REPAIR_AUTHORIZATION_CHANGED'
    for rel,sha in cfg['files'].items():assert digest(R/rel)==sha, 'REPAIR_CONFIGURATION_CHANGED'
    D=R/json.loads((R/'.phase3b/repair.json').read_text())['evidence'];state=D/'official/results.json'
    if state.exists():
        data=json.loads(state.read_text());assert data['configuration_sha256']==repair['configuration_sha256'], 'RESUME_CONFIG_CHANGED'
        assert not any(x['status']=='STARTED' for x in data['tasks'].values()), 'UNCERTAIN_TASK_REQUIRES_RECONCILIATION'
        assert not data.get('stop_reason'), 'PREVIOUS_ATTEMPT_FAILED_NO_AUTOMATIC_RESAMPLING'
        assert not data['tasks'].get('active-cancellation'), 'REPAIR_ACCEPTANCE_ALREADY_FINISHED'
    if require_local:
        gate=json.loads((R/'.phase3b/repair-ready.json').read_text())
        assert gate['status']=='PASS' and gate['version']==meta['version'] and gate['configuration_sha256']==repair['configuration_sha256'], 'LOCAL_GATE_NOT_CURRENT'
        for rel,sha in gate['evidence'].items():assert digest(R/rel)==sha, 'LOCAL_EVIDENCE_CHANGED'
        for rel,sha in gate['entrypoint_hashes'].items():assert digest(R/rel)==sha, 'ENTRYPOINT_CHANGED_SINCE_TEST'
    return L,p,proof

def current_official_documents(out):
    import urllib.request
    from html.parser import HTMLParser
    class Text(HTMLParser):
        def __init__(self): super().__init__();self.parts=[]
        def handle_data(self,data): self.parts.append(data)
    values={}
    for name,url in [('pricing','https://api-docs.deepseek.com/quick_start/pricing/'),('messages','https://api-docs.deepseek.com/guides/anthropic_api/')]:
        with urllib.request.urlopen(url,timeout=20) as response: data=response.read(1500001)
        assert len(data)<=1500000,'OFFICIAL_DOC_SIZE'
        (out/(name+'.html')).write_bytes(data);parser=Text();parser.feed(data.decode());values[name]=' '.join(parser.parts)
    pricing=values['pricing']
    # Fail closed on changed route/model/capacity/prices, never silently switch.
    assert all(x in pricing for x in ['DeepSeek-V4.1-Flash','deepseek-flash','CONTEXT LENGTH 1M','https://api.deepseek.com/anthropic']), 'OFFICIAL_MODEL_MAPPING_CHANGED'
    section=pricing[pricing.index('PRICING (2)'):]
    assert re.search(r'CACHE MISS.*?PEAK \$0\.3(?:\s|0)',section,re.S), 'OFFICIAL_INPUT_RATE_CHANGED'
    assert re.search(r'OUTPUT TOKENS.*?PEAK \$1\.2(?:\s|0)',section,re.S), 'OFFICIAL_OUTPUT_RATE_CHANGED'
    assert 'max_tokens Fully Supported' in values['messages'], 'OUTPUT_LIMIT_PROTOCOL_CHANGED'
    assert 'thinking Supported' in values['messages'], 'THINKING_PROTOCOL_CHANGED'

def main():
    parser=argparse.ArgumentParser();group=parser.add_mutually_exclusive_group(required=True);group.add_argument('--prepare',action='store_true');group.add_argument('--live',action='store_true',help='Resume supplementary repair tasks only; never rerun the original whole plan');args=parser.parse_args()
    L,p,proof=check_preparation()
    if args.prepare:
        print(json.dumps({'status':'PASS','credential_read':False,'network_requests':0,'continuation':'REPAIR_WORKFLOW_FIRST_THEN_MISSING_ASSERTIONS','historical_tasks_replayed':False,'selected_tasks':['complete-workflow','semantic-1-0-draft/review/revision','semantic-1-1-draft/review/revision','semantic-2-0-draft/review/revision','semantic-2-1-draft/review/revision','active-cancellation-last'],'skipped':['historical-P3B01-first-loop','passed-P3B03-fixtures'],'credential_ref':proof['credential_ref'],'INPUT_BOUND_METHOD':proof['bound']['method'],'NEXT_REQUEST_RESERVATION_USD':'0.316972800','ledger':L['model_ledger'],'budget_reset':False,'NEXT_PHASE_AUTHORIZED':'NO'}));return 0
    from datetime import datetime,timezone
    D=R/json.loads((R/'.phase3b/repair.json').read_text())['evidence'];out=D/'official';out.mkdir(parents=True,exist_ok=True,mode=0o700)
    cfg=json.loads((R/'.phase3b/repair-config.json').read_text())
    assert not (A/'model.sock').exists(), 'AUTH_TRANSPORT_ALREADY_PRESENT'
    current_official_documents(out)
    print('已核对原累计预算、官方路径和本地安装。请仅在此终端隐藏输入测试密钥。',flush=True)
    spec=importlib.util.spec_from_file_location('approved_deepseek_auth',p/'runtime/deepseek_auth.py');auth=importlib.util.module_from_spec(spec);spec.loader.exec_module(auth)
    key=auth.resolve(interactive=True)
    # No user environment is inherited by DSH, tools, kernels or the browser.
    env=environment();config={'mode':'OFFICIAL','ledger':L['model_ledger'],'proof':proof,'socket':str(A/'model.sock'),'evidence':str(out/'transport'),'repair':cfg['proof']}
    cp=A/'model-config.json';cp.write_text(json.dumps(config));cp.chmod(0o600)
    transport=None;host=None;log=(out/'launcher.log').open('w');readfd,writefd=os.pipe()
    def interrupt(*_): raise KeyboardInterrupt()
    for sig in [signal.SIGTERM,signal.SIGINT]: signal.signal(sig,interrupt)
    try:
        transport=subprocess.Popen([L['node'],str(p/'src/model-transport.mjs'),str(cp),str(readfd)],env=env,pass_fds=(readfd,),stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,cwd=A/'unrelated')
        os.close(readfd);readfd=None
        with os.fdopen(writefd,'w') as pipe: pipe.write(key)
        writefd=None;key=None
        deadline=time.monotonic()+20
        while not (A/'model.sock').exists() and transport.poll() is None and time.monotonic()<deadline:time.sleep(.05)
        assert (A/'model.sock').is_socket(),'AUTH_TRANSPORT_START_FAILED'
        print('认证进程已启动；沿用原 USD0.60 累计账本。结果目录：'+str(out),flush=True)
        host=subprocess.Popen(['/usr/bin/python3',str(R/'scripts/phase3b/host.py'),'start','official-phase3b',str(A/'unrelated'),'--live-public'],env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
        code=subprocess.call([L['node'],str(R/'tests/phase3b/resume-workflow.mjs'),str(out)],env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,cwd=R)
        print('Phase 3B results saved: '+str(out));return code
    finally:
        key=None
        for fd in [readfd,writefd]:
            if fd is not None:os.close(fd)
        for process in [host,transport]:
            if process and process.poll() is None:
                process.terminate()
                try:process.wait(timeout=20)
                except subprocess.TimeoutExpired:process.kill();process.wait()
        # Do not delete the ledger or release unknown reservations on failure.
        closed={'model_access':'DISABLED' if not (A/'model.sock').exists() else 'UNKNOWN','test_instances_stopped':all(x is None or x.poll() is not None for x in [host,transport]),'data_retained':True,'NEXT_PHASE_AUTHORIZED':'NO'}
        (out/'closedown.json').write_text(json.dumps(closed,indent=2)+'\n');log.close()
        subprocess.run(['/usr/bin/python3',str(R/'scripts/phase3b/configure-profile.py')],env=env,check=True,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL)
        if (out/'results.json').exists():subprocess.run(['/usr/bin/python3',str(R/'scripts/phase3b/post-repair-replay.py'),str(out)],env=env,check=False,stdin=subprocess.DEVNULL)
        subprocess.run(['/usr/bin/python3',str(R/'scripts/phase3b/finish_repair.py'),str(out)],env=env,check=True,stdin=subprocess.DEVNULL)

if __name__=='__main__':
    try: sys.exit(main())
    except (Exception,KeyboardInterrupt) as error:
        # Do not interpolate arbitrary provider or credential exceptions.
        allowed={'REPAIR_CONFIGURATION_CHANGED','REPAIR_AUTHORIZATION_CHANGED','RESUME_CONFIG_CHANGED','UNCERTAIN_TASK_REQUIRES_RECONCILIATION','PREVIOUS_ATTEMPT_FAILED_NO_AUTOMATIC_RESAMPLING','REPAIR_ACCEPTANCE_ALREADY_FINISHED','AUTH_TRANSPORT_ALREADY_PRESENT','CREDENTIAL_NOT_CONFIGURED','CREDENTIAL_REQUIRES_LOCAL_TTY','CREDENTIAL_ECHO_DISABLE_FAILED','CREDENTIAL_EMPTY_OR_INVALID','CREDENTIAL_FORMAT_INVALID','INSUFFICIENT_REMAINING_CUMULATIVE_BUDGET','ENTRYPOINT_CHANGED_SINCE_TEST','LOCAL_GATE_NOT_CURRENT','FORMAL_AUTHORIZATION_OR_FREEZE_CHANGED','OFFICIAL_MODEL_MAPPING_CHANGED','OFFICIAL_INPUT_RATE_CHANGED','OFFICIAL_OUTPUT_RATE_CHANGED','OUTPUT_LIMIT_PROTOCOL_CHANGED','THINKING_PROTOCOL_CHANGED'}
        code=str(error) if str(error) in allowed else type(error).__name__
        print('PHASE3B_STOPPED: '+code+'; no retry or budget reset.',file=sys.stderr)
        sys.exit(1)
