"""Read-only actual nf-core executor checks; explicit interactive choice; frozen resume."""
import base64, hashlib, json, os, platform, re, shutil, subprocess, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path

OFFICIAL={
 'nextflow':('https://api.github.com/repos/nextflow-io/nextflow/releases','github'),
 'nf-core':('https://pypi.org/pypi/nf-core/json','pypi'),
 'python':('https://www.python.org/ftp/python/','python'),
 'java':('https://api.adoptium.net/v3/info/available_releases','java-major'),
}


def authority_directory():
    return Path(os.environ.get('SCIENCE_VERSION_AUTHORITY',str(Path.home()/'.local/state/science-version-authority'))).absolute()
def ensure_authority():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives import serialization
    directory=authority_directory();directory.mkdir(parents=True,exist_ok=True,mode=0o700)
    if directory.resolve()!=directory:raise ValueError('Unsafe version authority path')
    private=directory/'private.pem';public=directory/'public.pem'
    if not private.exists():
        key=Ed25519PrivateKey.generate()
        with private.open('xb') as f:f.write(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
        private.chmod(0o600)
        with public.open('xb') as f:f.write(key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
        public.chmod(0o644)
    return directory
def canonical(receipt):return json.dumps({k:v for k,v in receipt.items() if k!='signature'},sort_keys=True,separators=(',',':')).encode()
def sign(receipt):
    from cryptography.hazmat.primitives import serialization
    directory=ensure_authority();key=serialization.load_pem_private_key((directory/'private.pem').read_bytes(),password=None)
    return {**receipt,'signature':base64.b64encode(key.sign(canonical(receipt))).decode()}
def verify_signature(receipt):
    from cryptography.hazmat.primitives import serialization
    try:
        key=serialization.load_pem_public_key((authority_directory()/'public.pem').read_bytes());key.verify(base64.b64decode(receipt['signature']),canonical(receipt))
    except Exception as error:raise ValueError('SCIENCE_VERSION_RECEIPT_SIGNATURE_INVALID') from error

def digest(bytes):return hashlib.sha256(bytes).hexdigest()
def stable(text):
    # nf-core/Nextflow releases use numeric stable tags, not dictionary ordering.
    if not re.fullmatch(r'v?\d+(?:\.\d+){0,3}',text):return None
    return tuple(int(x) for x in text.lstrip('v').split('.'))
def official(url,kind):
    request=urllib.request.Request(url,headers={'User-Agent':'ScienceWorkbench-version-check','Accept':'application/json'})
    with urllib.request.urlopen(request,timeout=12) as r:body=r.read(8*1024*1024+1)
    if len(body)>8*1024*1024:raise ValueError('official response too large')
    if kind=='github':versions=[r['tag_name'] for r in json.loads(body) if not r['prerelease'] and not r['draft']]
    elif kind=='pypi':versions=[v for v,files in json.loads(body)['releases'].items() if any(not f.get('yanked') for f in files)]
    elif kind=='python':
        versions=re.findall(r'href="(\d+\.\d+\.\d+)/',body.decode())
        for candidate in sorted(versions,key=stable,reverse=True)[:8]:
            with urllib.request.urlopen(urllib.request.Request(url+candidate+'/',headers={'User-Agent':'ScienceWorkbench-version-check'}),timeout=12) as r:listing=r.read(2*1024*1024+1).decode()
            if len(listing)>2*1024*1024:raise ValueError('runtime directory response too large')
            if any('href="Python-'+candidate+'.'+ext+'"' in listing or "href='Python-"+candidate+'.'+ext+"'" in listing for ext in ['tgz','tar.xz']):return candidate
        raise ValueError('no verified stable Python source archive')
    else:versions=list(map(str,json.loads(body)['available_lts_releases']))
    versions=[v.lstrip('v') for v in versions if stable(v)]
    return max(versions,key=stable)
def observe():
    software=[]
    for name,argv in [('nextflow',['-version']),('nf-core',['--version']),('java',['-version'])]:
        path=shutil.which(name);version=None;identity=None
        if path:
            r=subprocess.run([path,*argv],capture_output=True,text=True,timeout=20,env={**os.environ,'NXF_OFFLINE':'true','NXF_DISABLE_CHECK_LATEST':'true'});text=r.stdout+'\n'+r.stderr
            m=re.search(r'(?<!\d)(\d+\.\d+(?:\.\d+)?)(?!\d)',text)
            if m and r.returncode==0:version=m[1]
            identity={'path':str(Path(path).resolve()),'sha256':digest(Path(path).resolve().read_bytes())}
        software.append({'id':name,'currentVersion':version,'identity':identity})
    software.append({'id':'python','currentVersion':platform.python_version(),'identity':{'path':str(Path(sys.executable).resolve()),'sha256':digest(Path(sys.executable).resolve().read_bytes())}})
    return {'software':software,'container':json.loads(os.environ.get('SCIENCE_NFCORE_CONTAINER','null')),'architecture':platform.machine()}
def check(pipeline,revision):
    env=observe();rows=[]
    for item in env['software']+([] if pipeline=='science/engineering-smoke' else [{'id':pipeline,'currentVersion':revision,'identity':None}]):
        source,kind=OFFICIAL.get(item['id'],('https://api.github.com/repos/'+pipeline+'/releases','github'));latest=None;error=None
        try:latest=official(source,kind)
        except Exception as e:error=str(e)[:1000]
        current=item['currentVersion'];key=stable(current or '')
        comparable=current.split('.')[0] if kind=='java-major' and current else current
        status='MISSING' if not current else 'UNKNOWN' if latest is None or key is None else 'UPDATE_AVAILABLE' if stable(latest)>stable(comparable) else 'UP_TO_DATE'
        rows.append({**item,'latestStable':latest,'compatibleCandidate':None,'sourceURL':source,'checkedAt':datetime.now(timezone.utc).isoformat(),'verification':'LATEST_NOT_VERIFIED' if latest is None else 'LIVE','compatibility':'NOT_EXECUTION_TESTED','coverage':'MAJOR_LTS_ONLY' if kind=='java-major' else 'STABLE_RELEASE','status':status,'error':error})
    fingerprint=digest(json.dumps({'environment':env,'pipeline':pipeline,'revision':revision},sort_keys=True).encode())
    return sign({'schemaVersion':'nfcore-software-check/1','environment':env,'pipeline':pipeline,'revision':revision,'fingerprint':fingerprint,'software':rows,'status':'READY' if all(r['status']=='UP_TO_DATE' for r in rows) else 'AWAITING_VERSION_DECISION'})
def choose(receipt):
    if not sys.stdin.isatty():raise ValueError('SCIENCE_REAL_INTERACTIVE_USER_DECISION_REQUIRED')
    verify_signature(receipt)
    choices=[]
    for row in receipt['software']:
        answer=input(f"{row['id']} installed={row['currentVersion']} stable={row['latestStable']} [keep/update/exact version]: ").strip()
        selected=row['currentVersion'] if answer=='keep' else row['latestStable'] if answer=='update' else answer
        if not selected or selected=='latest':raise ValueError('Resolved exact version required')
        choices.append({'id':row['id'],'selectedVersion':selected,'action':'KEEP' if answer=='keep' else 'UPDATE' if answer=='update' else 'SPECIFY'})
    return sign({**receipt,'choices':choices,'choiceSource':'INTERACTIVE_CLI_USER','decidedAt':datetime.now(timezone.utc).isoformat(),'status':'READY' if all(c['selectedVersion']==r['currentVersion'] for c,r in zip(choices,receipt['software'])) else 'ENVIRONMENT_REQUIRED'})
def verify(receipt,pipeline,revision):
    verify_signature(receipt)
    if receipt.get('status')!='READY':raise ValueError('SCIENCE_NFCORE_AWAITING_VERSION_DECISION')
    actual=observe()
    if actual!=receipt['environment'] or pipeline!=receipt['pipeline'] or revision!=receipt['revision']:raise ValueError('SCIENCE_NFCORE_EXECUTOR_DRIFTED_NEW_CHECK_REQUIRED')
    if any(r['status']=='MISSING' for r in receipt['software']):raise ValueError('SCIENCE_NFCORE_SOFTWARE_MISSING')
    if any(r['status']!='UP_TO_DATE' for r in receipt['software']) and receipt.get('choiceSource')!='INTERACTIVE_CLI_USER':raise ValueError('SCIENCE_NFCORE_REAL_USER_DECISION_REQUIRED')
    return actual
