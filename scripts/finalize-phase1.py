#!/usr/bin/env python3
"""Write the versioned Phase1 evidence snapshot and append it to Phase0 history."""
import json,pathlib,hashlib,datetime
r=pathlib.Path(__file__).resolve().parents[1];now=datetime.datetime.now(datetime.timezone.utc).isoformat()
def read(p):return json.loads((r/p).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
results=read('docs/PHASE1_TEST_RESULTS.json');assert results['status']=='PASS' and read('audit/phase1/schema-validation.json')['status']=='PASS'
state=read('PROJECT_STATE.json');state['implementation_status']='PHASE1_COMPLETE';state['authorized_phase']=1;state['completed_phases']=[0,1];state['plugin_runtime_tests_run']=True;state['next_action']='STOP: Phase 1 complete; Phase 2 and publication/push not authorized';state['phase1_proposal']['status']='SUPERSEDED_BY_EXPLICIT_PHASE1_AUTHORIZATION';state['phase1_proposal']['runtime_dependency_validation']='Native host/plugin integration PASS; external DeepSeek MODEL_LIVE_TEST NOT_RUN'
state['missing_or_unknown']=[x for x in state['missing_or_unknown'] if x!='DSH 0.1.7-rc.2 build, packaged install/boot/tool/UI/uninstall integration']
state['missing_or_unknown']+=['Other DSH versions, npm artifact equivalence and cross-platform compatibility','Host source-build ancestor package.json module resolution limitation','Strong descriptor-relative/worker isolation and transaction crash recovery; sensitive data unsupported']
state['phase1']={'status':'PASS','scope':'Minimal native plugin and real isolated host integration only; not overall scientific product readiness','completed_at':now,'authorization_file':'PHASE1_AUTHORIZATION.md','source_commit':'477b4f420553e8a52c2fbccc464d7561b239c443','host_version':'0.1.7-rc.2','plugin_version':'0.1.0-phase1.2','package':'dist/dsh-lab-science-0.1.0-phase1.2.tgz','package_sha256':sha(r/'dist/dsh-lab-science-0.1.0-phase1.2.tgz'),'test_results':'docs/PHASE1_TEST_RESULTS.json','summary':'docs/PHASE1_SUMMARY.md','evidence_manifest':'audit/phase1/EVIDENCE_MANIFEST.json','passed_subtests':[x['id'] for x in results['checks']],'original_parent_results':{x['id']:x['result'] for x in results['parent_acceptance']},'model_budget':0,'MODEL_LIVE_TEST':'NOT_RUN','test_mode':'REAL_HOST_SCRIPTED_PROVIDER','production_dsh_changed':False,'production_verification_scope':'No project writes/upgrades; isolated process policy; selected non-sensitive metadata only; first sample mid-run','test_instances_stopped':True,'test_plugins_uninstalled':True,'NEXT_PHASE_TECHNICALLY_READY':True,'next_phase_authorized':False}
state['phase2']={'status':'NOT_AUTHORIZED','implementation_started':False};(r/'PROJECT_STATE.json').write_text(json.dumps(state,ensure_ascii=False,indent=2)+'\n')
up='https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/'
claims=[
 ('P1-E001','Pinned source, actual CLI/build version and integrity','SOURCE_AND_BUILT_EXECUTABLE','docs/UPSTREAM_LOCK.json','apps/cli/package.json','Only exact source build; npm same-version equivalence UNKNOWN'),
 ('P1-E002','Native bundle clean tarball install and outgoing schemas','REAL_HOST_SCRIPTED_PROVIDER','audit/phase1/clean-install-result.json','packages/boot/app-boot/src/profile.ts','Scripted adapter; not DeepSeek model test'),
 ('P1-E003','Real tool/file/boundary/cancel suite','REAL_HOST_SCRIPTED_PROVIDER',read('audit/phase1/latest-integration.json')['evidence']+'/results.json','packages/core/tools/src/index.ts','Synthetic data, metadata checks not immutable snapshot or hostile-writer security'),
 ('P1-E004','Real browser calls and cancellation','REAL_BROWSER_SCRIPTED_PROVIDER','audit/phase1/browser/2026-09-26T13-22-46-557Z-call/result.json','packages/client/ui-tool/src/client/tool/toolviews/GenericToolCard.tsx','Generic native UI; no dedicated client extension'),
 ('P1-E005','Restart replay without re-execution and explicit new fingerprint','REAL_BROWSER_PERSISTENCE','audit/phase1/browser/2026-09-26T13-24-52-131Z-replay/result.json','packages/core/session/src/index.ts','Existing durable records; arbitrary corrupted journal recovery NOT_RUN'),
 ('P1-E006','Native disable removes service and active scoped tools','REAL_NATIVE_LIFECYCLE','audit/phase1/native-lifecycle-disable.json','packages/boot/plugin-manager/src/index.ts','No custom product event listeners or subprocesses; native scoped effects observed'),
 ('P1-E007','Missing-plugin browser history fallback','REAL_BROWSER_PERSISTENCE','audit/phase1/browser/2026-09-26T13-38-53-296Z-uninstalled/result.json','packages/client/ui-tool/src/client/tool/toolviews/GenericToolCard.tsx','Fixture state only; no model calls for rendering'),
 ('P1-E008','Execution-layer file/TCP/UDP denial','REAL_HOST_EXECUTION_DENIAL','audit/phase1/privacy-probe-retest.json',None,'macOS test process policy; not complete whole-system egress/IPC proof'),
 ('P1-E009','Package contains original required files and matches installed copies','REAL_PACKAGE_BYTE_COMPARISON','audit/phase1/release-inspection.json',None,'UNLICENSED local work; no public release authorization'),
 ('P1-E010','Source/build original-file preservation and limited production metadata','BOUNDED_LOCAL_INSPECTION','audit/phase1/final-inspection.json',None,'First production metadata sample mid-run; credentials/session contents intentionally unread'),
 ('P1-E011','Phase1 JSON and actual success envelopes validated','SCHEMA_VALIDATION','audit/phase1/schema-validation.json',None,'Schema validation alone is not execution/scientific correctness'),
 ('P1-E012','Root development manifest triggers host import failure in tested layout','OBSERVED_COMPATIBILITY_LIMIT','audit/phase1/development-package-resolution-trigger.json','packages/boot/app-boot/src/profile-resolution/resolver.ts','Observed A/B startup behavior; underlying upstream defect not fully diagnosed')]
# Select exact observed final screenshot run rather than assume a timestamp.
last_browser=sorted((r/'audit/phase1/browser').glob('*-uninstalled/result.json'))[-1]
claims=[(a,b,c,str(last_browser.relative_to(r)) if a=='P1-E007' else d,e,f) for a,b,c,d,e,f in claims]
findings=[]
for id,claim,cat,path,source,limit in claims:
 assert (r/path).is_file(),path
 findings.append({'id':id,'claim':claim,'evidence_category':cat,'file':path,'sha256':sha(r/path),'url':up+source if source else None,'commit':'477b4f420553e8a52c2fbccc464d7561b239c443' if source else None,'limitations':limit})
files=[]
roots=['packages/dsh-lab-science','scripts','tests','contracts','schemas','locks','dist','audit/phase1']
selected=[]
for name in roots:
 selected.extend(p for p in (r/name).rglob('*') if p.is_file() and not p.is_symlink() and '__pycache__' not in p.parts)
selected += [r/name for name in ['PROJECT_STATE.json','PHASE1_AUTHORIZATION.md','README.md','docs/PHASE1_SCOPE.md','docs/PHASE1_TEST_PLAN.md','docs/UPSTREAM_LOCK.json','docs/PHASE1_CONTRACTS.md','docs/PHASE1_TEST_RESULTS.json','docs/COMPATIBILITY.md','docs/PHASE1_GETTING_STARTED.md','docs/PHASE1_SUMMARY.md','docs/DECISION_LOG.md','docs/IMPLEMENTATION_BACKLOG.md']]
for p in sorted(set(selected)):
 if p==r/'audit/phase1/EVIDENCE_MANIFEST.json':continue
 files.append({'path':str(p.relative_to(r)),'bytes':p.stat().st_size,'sha256':sha(p)})
manifest={'schema_version':'1.0','kind':'PHASE1_IMPLEMENTATION_EVIDENCE_MANIFEST','created_at':now,'project':'dsh-lab-science','phase':1,'status':'PASS','scope':'Only Phase1 minimum native integration; original product design remains PROPOSED','authorization':{'file':'PHASE1_AUTHORIZATION.md','sha256':sha(r/'PHASE1_AUTHORIZATION.md'),'original_attachment':'/Users/sam/Downloads/PHASE1_AUTHORIZATION.md','next_phase_authorized':False},'upstream':read('docs/UPSTREAM_LOCK.json'),'product_package':{'file':state['phase1']['package'],'sha256':state['phase1']['package_sha256']},'test_results':'docs/PHASE1_TEST_RESULTS.json','MODEL_LIVE_TEST':'NOT_RUN','NEXT_PHASE_AUTHORIZED':False,'findings':findings,'files':files,'phase0_history':'audit/phase1/baseline-EVIDENCE_MANIFEST.json','limitations':results['limitations'],'self_hash_note':'Manifest excludes itself; root manifest records its SHA256. Host dependency directories excluded, pinned lock + bounded build manifest cover them.'}
p=r/'audit/phase1/EVIDENCE_MANIFEST.json';p.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
base=read('audit/phase1/baseline-EVIDENCE_MANIFEST.json');base['phase1']={'manifest':'audit/phase1/EVIDENCE_MANIFEST.json','sha256':sha(p),'status':'PASS','scope':manifest['scope'],'model_live_test':'NOT_RUN','next_phase_authorized':False,'phase0_header_note':'All existing root keys above describe the immutable Phase0 audit snapshot; current Phase1 state is versioned in this child manifest and PROJECT_STATE.json.'};(r/'audit/EVIDENCE_MANIFEST.json').write_text(json.dumps(base,ensure_ascii=False,indent=2)+'\n')
print('Updated state and append/versioned evidence:',len(files),'files;',len(findings),'qualified findings; Phase2 not authorized')
