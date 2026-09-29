# -*- coding: utf-8 -*-
"""Verify the specifically approved historical object; no network or credential access."""
import hashlib,json,pathlib,sqlite3,tarfile
from record import ROOT as R,AREA as A
D=R/json.loads((R/'.phase3b/repair.json').read_text())['evidence'];authorization=D/'supplement.json';a=json.loads(authorization.read_text());e=R/a['attachment'];x=json.loads(e.read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(e)==a['attachment_sha256'] and x['classification']==a['finding']
assert x['reservation']['id']==a['reservation_id'] and x['reservation']['reserved']==a['amount_nanoUSD']
assert sha(R/x['package']['file'])==x['package']['sha256']
for h in x['host_identity']:assert sha(R/h['path'])==h['sha256'] and '.9.' in h['record']['installed_package']
with tarfile.open(R/x['package']['file']) as t:
 for row in x['call_graph']:
  item=row['evidence'];data=t.extractfile('package/'+item['member']).read();assert hashlib.sha256(data).hexdigest()==item['sha256'] and item['contains'] in data.decode()
assert not (A/'model.sock').exists(), 'STOP_ACTIVE_AUTH_BEFORE_RECONCILIATION'
L=json.loads((R/'.phase3b/layout.json').read_text());db=sqlite3.connect('file:'+L['model_ledger']+'?mode=ro',uri=True);db.row_factory=sqlite3.Row
r=dict(db.execute('SELECT * FROM requests WHERE id=?',(a['reservation_id'],)).fetchone());assert r==x['reservation'],'REQUEST_RECORD_CONFLICT'
events=[dict(row) for row in db.execute('SELECT * FROM events WHERE request_id=? ORDER BY seq',(r['id'],))]
assert [row for row in events if row['event'] in ('RESERVED','TRANSPORT_BOUND','SETTLED')]==x['event_chain']
assert not any(row['event']=='TRANSPORT_DISPATCH' for row in events)
assert db.execute('SELECT count(*) FROM requests').fetchone()[0]==18
assert db.execute("SELECT count(*) FROM events WHERE event='TRANSPORT_DISPATCH'").fetchone()[0]==17
backup=D/'baseline/model-budget.sqlite'
if not backup.exists():
 dest=sqlite3.connect(backup);db.backup(dest);dest.close();backup.chmod(0o600)
db.close()
proof={'reservation_id':r['id'],'amount_nanoUSD':r['reserved'],'finding':a['finding'],'authorization_sha256':sha(authorization),'evidence_sha256':sha(e),'request_sha256':r['request_sha256'],'logical_id':r['logical_id'],'owner_pid':r['owner_pid'],'owner_nonce':r['owner_nonce'],'vendor_bill_confirmed':False,'refund_request_slot':False}
(D/'reconciliation-verified.json').write_text(json.dumps({'status':'PASS','approval':proof,'original_reservation':r,'evidence_class':'HISTORICAL_CLIENT_CODE_AND_PERSISTED_EVENTS','limitations':x['limitations'],'original_package':x['package'],'official_sends':17,'requests':18},indent=2)+'\n')
print('PASS specified reservation, .9 identity, event chain and 17 sends / 18 records; no contrary evidence found')
