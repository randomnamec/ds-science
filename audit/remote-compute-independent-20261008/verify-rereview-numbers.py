"""Independent dev.7 numerical verification; local synthetic cohorts only."""
import base64, hashlib, json, subprocess, sys
from pathlib import Path
import numpy as np
ROOT=Path('/home/crafy/media/sdb/dsh/ds-science')
BASE=ROOT/'audit/remote-compute-0.10.0-dev.7'
OUT=ROOT/'audit/remote-compute-independent-20261008'
managed=BASE/(sys.argv[1] if len(sys.argv)>1 else 'managed-plots-verified')
read=lambda p:json.loads(Path(p).read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()

def check(d,p,r):
    x=np.asarray(d['matrix'],float)[:,[d['features'].index(f) for f in p['features']]]
    x=x[:,x.var(axis=0,ddof=1)>p['minVariance']]
    if p['center']:x=x-x.mean(axis=0)
    if p['scale']:x=x/x.std(axis=0,ddof=1)
    gram=x.T@x; vals,_=np.linalg.eigh(gram);vals=vals[::-1]
    load=np.asarray(r['loadings']);scores=np.asarray(r['scores']);k=load.shape[1]
    z={'variance_max_abs_error':float(np.max(np.abs(vals/vals.sum()-r['variance']))),
       'score_projection_max_abs_error':float(np.max(np.abs(x@load-scores))),
       'orthogonality_max_abs_error':float(np.max(np.abs(load.T@load-np.eye(k)))),
       'eigen_residual_relative':float(np.linalg.norm(gram@load-load*vals[:k])/np.linalg.norm(gram)),
       'PC1_fraction':r['variance'][0],'shape':list(x.shape),'center':p['center'],'scale':p['scale']}
    z['verified']=all(z[n]<1e-8 for n in ['variance_max_abs_error','score_projection_max_abs_error','orthogonality_max_abs_error','eigen_residual_relative'])
    return z

candidate=read(managed/'python-reproduction.json')['computeEvidence']['records'][0]['plan']['spec']['execution_version']
report={'candidate':candidate,'scope':'INDEPENDENT_LOCAL_NUMERICAL_REVIEW','source_directory':str(managed),'engine_inventory_source':str(BASE/'engines/results.json'),'engine_actual_run_candidate':'0.10.0-dev.7','engine_evidence_reused':candidate!='0.10.0-dev.7','analysisOnly_reruns_skipped':'--skip-reruns' in sys.argv,'engines':[],'pca':[],'reruns':[],'cross_language':[],'external_operations':[]}
for row in read(BASE/'engines/results.json')['records']:
    result=Path(row['result']);figure=Path(row['figure']);bs=figure.read_bytes()
    valid=bs.startswith(b'\x89PNG\r\n\x1a\n') or bs.startswith(b'%PDF') or bs[:4] in [b'II*\x00',b'MM\x00*'] or b'<svg' in bs[:2000]
    report['engines'].append({'language':row['language'],'label':row['label'],'result_sha256':sha(result.read_bytes()),'figure_sha256':sha(bs),'parseable':isinstance(read(result),dict),'media_signature_valid':valid})
    if row['type']=='pca':
        req=read(result.parent/'request.json')
        report['pca'].append({'source':str(result),**check(read(req['input']),req['parameters'],read(result))})

combos={}
for lang in ['python','r']:
    for style in ['style-','']:
        b=read(managed/f'{lang}-{style}reproduction.json')
        blobs={x['sha256']:base64.b64decode(x['base64']) for x in b['blobs']}
        artifact=lambda i: next(a for a in b['artifacts'] if a['id']==i)
        d=json.loads(blobs[artifact(b['spec']['inputId'])['sha256']]); r=json.loads(blobs[artifact(b['revision']['resultArtifactId'])['sha256']])
        report['pca'].append({'source':str(managed/f'{lang}-{style}reproduction.json'),**check(d,b['revision']['parameters'],r)})
        if style:continue
        if '--skip-reruns' in sys.argv:continue
        work=OUT/f'dev7-{managed.name}-{lang}-reruns';work.mkdir(exist_ok=True)
        script=work/('recipe.py' if lang=='python' else 'recipe.R');script.write_bytes(blobs[artifact(b['revision']['codeArtifactId'])['sha256']])
        (work/'input.json').write_text(json.dumps(d))
        exe='/home/crafy/miniforge3/bin/python3' if lang=='python' else '/usr/bin/Rscript'
        for center in [True,False]:
            for scale in [True,False]:
                dest=work/f'center-{center}-scale-{scale}';dest.mkdir(exist_ok=True)
                p={**b['revision']['parameters'],'center':center,'scale':scale}
                req={'input':str(work/'input.json'),'directory':str(dest),'type':'pca','parameters':p,'analysisOnly':True}
                (dest/'request.json').write_text(json.dumps(req))
                argv=[exe,'-B' if lang=='python' else '--vanilla',str(script),str(dest/'request.json')]
                proc=subprocess.run(argv,capture_output=True,text=True,timeout=40)
                actual=read(dest/'results.json')
                checks=check(d,p,actual)
                report['reruns'].append({'language':lang,'center':center,'scale':scale,'argv':argv,'exit_code':proc.returncode,'figure_generated':any(dest.glob('figure.*')),'result_sha256':sha((dest/'results.json').read_bytes()),'numerical':checks})
                combos[lang,center,scale]=actual
for center in ([] if '--skip-reruns' in sys.argv else [True,False]):
    for scale in [True,False]:
        a,b=[combos[l,center,scale] for l in ['python','r']]
        report['cross_language'].append({'center':center,'scale':scale,'variance_max_abs_difference':float(np.max(np.abs(np.asarray(a['variance'])-b['variance']))),'score_gram_max_abs_difference':float(np.max(np.abs(np.asarray(a['scores'])@np.asarray(a['scores']).T-np.asarray(b['scores'])@np.asarray(b['scores']).T)))})
stem=('dev'+candidate.split('dev.')[-1]+'-') if candidate!='0.10.0-dev.7' else ''
path=OUT/f'numerical-rereview-{stem}{managed.name}.json';path.write_text(json.dumps(report,indent=2))
print(json.dumps({'output':str(path),'engine_count':len(report['engines']),'all_engine_media_present':all(r['parseable'] and r['media_signature_valid'] for r in report['engines']),'pca_count':len(report['pca']),'all_pca_verified':all(r['verified'] for r in report['pca']),'all_reruns_verified':all(r['exit_code']==0 and r['numerical']['verified'] and not r['figure_generated'] for r in report['reruns']) if report['reruns'] else None,'cross_language':report['cross_language']},indent=2))
