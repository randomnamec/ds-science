#!/usr/bin/env python3
"""Append-only starting snapshot for the user-authorized GPT relay continuation."""
import datetime, hashlib, json, pathlib, shutil
R=pathlib.Path(__file__).resolve().parents[2]
ref=json.loads((R/'.phase3b/live-remediation.json').read_text())
D=pathlib.Path(ref['evidence'])/'relay-20260927T143300Z'
(R/D).mkdir(exist_ok=False)
files=['PROJECT_STATE.json','docs/PHASE3B_SUMMARY.md','docs/PHASE3_SUMMARY.md',
       'docs/PHASE3B_TEST_RESULTS.json','docs/PHASE3B_ACCEPTANCE_MAP.json',
       'docs/PHASE3B_PREFLIGHT.md','docs/IMPLEMENTATION_BACKLOG.md','docs/DECISION_LOG.md',
       'audit/phase3b/EVIDENCE_MANIFEST.json','audit/EVIDENCE_MANIFEST.json',
       'audit/phase3b/MODEL_BUDGET_LEDGER.json','audit/phase3b/latest-package.json',
       'tests/phase3b/live-workflow.mjs','tests/phase3b/workflow-rehearsal.mjs',
       '.phase3b/unblock-ready.json','.phase3b/live-remediation.json']
items=[]
for rel in files:
 p=R/rel;q=R/D/'baseline'/rel;q.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,q)
 items.append({'file':rel,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
(R/D/'baseline.json').write_text(json.dumps({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'files':items},indent=2)+'\n')
ref['relay_continuation']=str(D)
(R/'.phase3b/live-remediation.json').write_text(json.dumps(ref,indent=2)+'\n')
print(D)
