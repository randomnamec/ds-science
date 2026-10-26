import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, realpathSync, mkdirSync, writeFileSync, readdirSync, openSync, closeSync, ftruncateSync, symlinkSync, unlinkSync, rmSync, readFileSync, existsSync } from 'node:fs';
import { stat, readFile } from 'node:fs/promises';
import { join, resolve, relative, isAbsolute } from 'node:path';
import { tmpdir } from 'node:os';
import { Readable } from 'node:stream';
import { spawnSync } from 'node:child_process';
import { Store, hash } from '../../packages/dsh-science-workbench/src/store.mjs';
import { blobLimit, snapshotFile, mediaTypeFor } from '../../packages/dsh-science-workbench/src/artifact-files.mjs';
import { readArtifact } from '../../packages/dsh-science-workbench/src/evidence.mjs';
import { review } from '../../packages/dsh-science-workbench/src/reviewer.mjs';
import { apply, render } from '../../packages/dsh-science-workbench/src/ui.mjs';
import { fixture as computeFixture, grant, code, plan, user, MockBackend } from './compute-fixture.mjs';

const nativeFS={
  resolve:async(path,{cwd}={})=>realpathSync(resolve(cwd??'/',path)),
  contains:(root,path)=>{const p=relative(root,path);return p!== '..'&&!p.startsWith('../')&&!isAbsolute(p);},
  stat:async path=>{const s=await stat(path);return {type:s.isFile()?'file':'directory',size:s.size};},
  readBytes:async(path,signal,max)=>{assert.ok((await stat(path)).size<=max);return readFile(path,{signal});},
};
function setup(){
  const root=realpathSync(mkdtempSync(join(tmpdir(),'science-artifact-'))),workspace=join(root,'workspace');mkdirSync(workspace);
  const store=new Store(join(root,'state')),scope={root:workspace,project:'owned-artifacts',session:'owned-session'};
  return {root,store,scope,close(){store.close();rmSync(root,{recursive:true,force:true});}};
}
function largeFile(root,name='counts.tsv'){
  const path=join(root,name);writeFileSync(path,'gene\tcounts\n'.repeat(2000));const fd=openSync(path,'r+');ftruncateSync(fd,blobLimit+1);closeSync(fd);return path;
}

test('bioinformatics extensions reach the independent reviewer as text',async()=>{
  const f=setup();try{
    for(const extension of ['vcf','bed','gtf','gff','gff3','fa','fasta','yaml','yml','VCF']){
      const path='input.'+extension;writeFileSync(join(f.scope.root,path),'chr1\t100\t200\n');
      const a=await snapshotFile(f.store,f.scope,nativeFS,{path});
      const payload=await review({},f.store,f.scope,{reviewerEnabled:true},{artifactIds:[a.id]},undefined,true);
      assert.equal(JSON.parse(payload.user).evidence[0].content,'chr1\t100\t200\n');assert.match(a.mediaType,/^text\//);
    }
    assert.equal(mediaTypeFor('sample.h5ad'),'application/octet-stream');assert.equal(mediaTypeFor('sample.vcf.gz'),'application/octet-stream');
  }finally{f.close();}
});

test('large capture is an external hash pointer, bounded reads and exports detect tampering',async()=>{
  const f=setup();try{
    const path=largeFile(f.scope.root);const a=await snapshotFile(f.store,f.scope,nativeFS,{path:'counts.tsv'});
    assert.equal(a.bytes,blobLimit+1);assert.equal(a.storage.kind,'external');assert.deepEqual(readdirSync(f.store.blobs),[]);
    assert.equal(f.store.readArtifactBytes(a,{maxBytes:64}).length,64);
    const preview=readArtifact(f.store,f.scope,{id:a.id,limit:10});assert.equal(preview.eof,false);assert.equal(preview.totalUnits,null);assert.equal(preview.contentCoverage,'FIRST_1MB_PREFIX_ONLY');
    const packet=JSON.parse((await review({},f.store,f.scope,{reviewerEnabled:true},{artifactIds:[a.id]},undefined,true)).user);
    assert.equal(packet.evidence[0].content.length,16000);assert.equal(packet.evidence[0].contentMayBeTruncated,true);
    const bundle=f.store.exportArtifacts([a]);assert.deepEqual(bundle.blobs,[]);assert.equal(bundle.externalInputs[0].sha256,a.sha256);
    writeFileSync(path,'changed');assert.throws(()=>f.store.verifyArtifact(a),/EXTERNAL_INPUT_CHANGED/);assert.throws(()=>f.store.exportArtifacts([a]),/EXTERNAL_INPUT_CHANGED/);
    await assert.rejects(review({},f.store,f.scope,{reviewerEnabled:true},{artifactIds:[a.id]},undefined,true),/EXTERNAL_INPUT_CHANGED/);
  }finally{f.close();}
});

test('32 MiB stays in blobs; cancellation and unsafe external paths produce no artifact',async()=>{
  const f=setup();try{
    const file=largeFile(f.scope.root),fd=openSync(file,'r+');ftruncateSync(fd,blobLimit);closeSync(fd);
    const a=await snapshotFile(f.store,f.scope,nativeFS,{path:'counts.tsv'});assert.equal(a.storage,undefined);assert.equal(f.store.readBlob(a.sha256).length,blobLimit);
    largeFile(f.scope.root,'large.h5ad');const abort=new AbortController();setImmediate(()=>abort.abort());
    await assert.rejects(snapshotFile(f.store,f.scope,nativeFS,{path:'large.h5ad'},abort.signal),/abort/i);
    await assert.rejects(snapshotFile(f.store,f.scope,nativeFS,{path:'../outside'}),/RELATIVE_WORKSPACE/);
    const outside=join(f.root,'outside.h5ad');writeFileSync(outside,'outside');symlinkSync(outside,join(f.scope.root,'link.h5ad'));
    await assert.rejects(snapshotFile(f.store,f.scope,nativeFS,{path:'link.h5ad'}),/OUTSIDE_WORKSPACE/);
    const b=await snapshotFile(f.store,f.scope,nativeFS,{path:'large.h5ad'});unlinkSync(join(f.scope.root,'large.h5ad'));symlinkSync(outside,join(f.scope.root,'large.h5ad'));
    assert.throws(()=>f.store.verifyArtifact(b),/EXTERNAL_PATH_UNSAFE/);
    assert.equal(f.store.all(f.scope.project,'artifact').length,2);
  }finally{f.close();}
});

test('staleness follows declared upstream versions transitively and leaves pinned records intact',()=>{
  const f=setup();try{
    const save=(name,inputs=[])=>f.store.artifact(f.scope,{name,inputs,bytes:Buffer.from(name)});
    const input=save('counts.tsv'),plot=save('plot.png',[input.id]),summary=save('summary.json',[plot.id]),unrelated=save('other.txt');
    f.store.annotate(f.scope,{artifactId:plot.id,sha256:plot.sha256,anchor:'legend',text:'check'});
    const input2=save('counts.tsv'),current=save('plot.png',[input2.id]),states=f.store.artifactFreshness(f.scope.project);
    assert.equal(states.get(plot.id).status,'STALE_INPUT');assert.equal(states.get(summary.id).status,'STALE_INPUT');
    assert.ok(states.get(summary.id).staleInputs.some(a=>a.latestId===current.id));
    for(const a of [unrelated,input2,current])assert.equal(states.get(a.id).status,'SAVED');
    assert.deepEqual(f.store.get(plot.id,f.scope.project).inputs,[input.id]);assert.equal(f.store.get(plot.id,f.scope.project).status,undefined);
    const html=render(f.scope,[summary,current].map(a=>({...a,...states.get(a.id)})),'csrf','nonce');assert.match(html,/STALE_INPUT/);assert.match(html,/提交独立复核/);
    assert.doesNotMatch(render(f.scope,[summary],'csrf','nonce',{reviewerEnabled:false}),/提交独立复核/);
  }finally{f.close();}
});

test('local managed plans pass a verified file pointer; remote plans and changed inputs never submit',async()=>{
  const adapter=new MockBackend(),f=computeFixture({adapter});try{
    const path=largeFile(f.root,'large.h5ad'),a=await snapshotFile(f.store,f.scope,nativeFS,{path:'large.h5ad'});
    f.compute.labelData(f.scope,a.id,'SYNTHETIC',user,'controlled sparse test fixture');
    grant(f,{input_ids:[a.id]});await f.compute.probe(f.scope,'compute-backend-local');
    const c=code(f),p=await plan(f,c,{input_ids:[a.id]});assert.equal(p.status,'READY');
    const wire=f.compute.wire(f.scope,p.spec,c);assert.equal(wire.inputs[0].external.path,'large.h5ad');assert.equal(wire.inputs[0].base64,undefined);
    f.store.update('compute-backend-local','COMPUTE_CONFIGURATION',{type:'ssh'},'trusted-compute');
    const remote=await plan(f,c,{input_ids:[a.id]});assert.equal(remote.status,'BLOCKED');assert.match(remote.missing[0],/EXTERNAL_INPUT_LOCAL_BACKEND/);
    f.store.update('compute-backend-local','COMPUTE_CONFIGURATION',{type:'local'},'trusted-compute');
    writeFileSync(path,'tampered');await assert.rejects(f.compute.submit(f.scope,p.id),/EXTERNAL_INPUT_CHANGED/);assert.equal(adapter.calls.filter(c=>c.action==='submit').length,0);
  }finally{await f.close();}
});

test('authenticated review form pins the artifact and preserves CSRF, project and service errors',async()=>{
  const f=setup(),routes=new Map(),effects=[],calls=[];
  const a=f.store.artifact(f.scope,{name:'result.tsv',bytes:Buffer.from('owned result'),mediaType:'text/plain'});
  const service={store:f.store,config:{reviewerEnabled:true},scope:()=>f.scope,kernelStatus:()=>({status:'COLD'}),compute:{list:()=>[]},async review(scope,args){calls.push(args);if(args.question==='blocked')throw Error('SCIENCE_MODEL_PAYLOAD_UPLOAD_NOT_AUTHORIZED');return {id:'review-owned'};}};
  const ctx={scienceWorkbench:service,sessions:{get:()=>({})},connection:{authorizeIndex:()=>true},webServer:{register:r=>{routes.set(r.path,r);return()=>routes.delete(r.path);}},effect:setup=>effects.push(setup())};
  const request=async(method,data,headers={})=>{
    let body='',status=200,location;const req=Readable.from(data?[Buffer.from(new URLSearchParams(data).toString())]:[]);Object.assign(req,{method,url:'/science?session=owned-session',headers:{host:'localhost',origin:'http://localhost',...headers}});
    await routes.get('/science').handler(req,{setHeader(){},writeHead(code,values){status=code;location=values?.Location;return this;},end(value){body=String(value??'');}});return {status,body,location};
  };
  try{
    apply(ctx);const page=await request('GET'),csrf=page.body.match(/name="csrf" value="([^"]+)"/)[1];
    assert.match(page.body,/name="action" value="review"/);
    const data={csrf,action:'review',id:a.id,question:'check statistics'};
    assert.equal((await request('POST',{...data,csrf:'wrong'})).status,403);assert.equal(calls.length,0);
    assert.equal((await request('POST',data,{origin:'https://other.example'})).status,400);assert.equal(calls.length,0);
    assert.equal((await request('POST',{...data,id:'other-project-artifact'})).status,400);assert.equal(calls.length,0);
    const done=await request('POST',data);assert.equal(done.status,303);assert.match(done.location,/#review-owned$/);assert.deepEqual(calls[0],{artifactIds:[a.id],question:'check statistics'});
    const denied=await request('POST',{...data,question:'blocked'});assert.equal(denied.status,400);assert.match(denied.body,/UPLOAD_NOT_AUTHORIZED/);
  }finally{for(const dispose of effects.reverse())if(typeof dispose==='function')await dispose();f.close();}
});

test('CLI unpack streams external inputs only from the explicitly selected root and checks hashes',async()=>{
  const f=setup();try{
    largeFile(f.scope.root);const a=await snapshotFile(f.store,f.scope,nativeFS,{path:'counts.tsv'}),bundle={format:'science-reproduction-bundle/1',cells:[],artifacts:[a],blobs:[],run:{inputs:[a.id]}};
    const path=join(f.root,'bundle.json');writeFileSync(path,JSON.stringify(bundle));
    const cli=resolve('packages/dsh-science-workbench/bin/science.mjs');
    const run=(dest,extra=[])=>spawnSync(process.execPath,[cli,'unpack',path,join(f.root,dest),...extra],{encoding:'utf8'});
    assert.match(run('no-root').stderr,/EXTERNAL_INPUT_REQUIRES/);
    const done=run('unpacked',['--external-root',f.scope.root]);assert.equal(done.status,0,done.stderr);assert.equal(hash(readFileSync(join(f.root,'unpacked/counts.tsv'))),a.sha256);
    writeFileSync(join(f.scope.root,'counts.tsv'),'changed');assert.match(run('tampered',['--external-root',f.scope.root]).stderr,/EXTERNAL_INPUT_HASH_OR_SIZE/);assert.equal(existsSync(join(f.root,'tampered/counts.tsv')),false);
  }finally{f.close();}
});
