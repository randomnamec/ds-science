import test from 'node:test';
import assert from 'node:assert/strict';
import {Readable} from 'node:stream';
import {mkdtempSync,rmSync,realpathSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {apply} from '../../packages/dsh-science-workbench/src/ui.mjs';
import {Store} from '../../packages/dsh-science-workbench/src/store.mjs';
import {installScienceForms} from '../../packages/dsh-science-workbench/src/workspace/science-forms.js';

function fixture(t){
  const directory=mkdtempSync(join(realpathSync(tmpdir()),'science-forms-')),store=new Store(directory),routes=new Map(),disposers=[],decisions=[];
  const scope={project:'forms',session:'student',root:directory};
  const versions={scoped:()=>({software:[{id:'python'}],environment:{backend_id:'compute-backend-local'}}),decide:(...args)=>decisions.push(args)};
  const service={store,scope:session=>({...scope,session}),versions,kernelStatus:()=>({language:'python',status:'IDLE'}),compute:{list:()=>[],backend:id=>({id}),versionPolicy:()=>versions}};
  const connection={authorizeIndex(req,res){if(req.headers.cookie==='owned')return true;res.writeHead(401).end();return false;},requestRejection:req=>req.headers.origin&&req.headers.origin!=='http://127.0.0.1:8000'?403:undefined};
  apply({scienceWorkbench:service,connection,sessions:{get:()=>true},webServer:{register:route=>{routes.set(route.path,route);return()=>routes.delete(route.path);}},effect:setup=>disposers.push(setup())});
  t.after(()=>{disposers.reverse().forEach(dispose=>dispose?.());store.close();rmSync(directory,{recursive:true,force:true});});
  const request=async(path,body,headers={})=>{
    const req=Readable.from(body?[Buffer.from(new URLSearchParams(body).toString())]:[]);
    Object.assign(req,{url:path,method:body?'POST':'GET',headers:{host:'127.0.0.1:8000',cookie:'owned',...headers}});
    const res={status:200,headers:{},setHeader(k,v){this.headers[k]=v;},writeHead(s,h){this.status=s;Object.assign(this.headers,h);return this;},end(body){this.body=body;}};
    await routes.get('/science').handler(req,res);return res;
  };
  return {request,decisions};
}

test('a stale Science form can renew its token without saving a decision, then submit exactly once',async t=>{
  let now=Date.now();t.mock.method(Date,'now',()=>now);
  const f=fixture(t),url='/science?session=student';
  const original=await f.request(url+'&csrf=1');
  assert.equal(original.headers['Cache-Control'],'no-store');
  const old=JSON.parse(original.body).csrf;assert.match(old,/^[a-f0-9]{48}$/);
  const page=await f.request(url);assert.match(page.body,/data-science-session="student"/);assert.match(page.body,/science-forms\.js/);
  assert.equal(f.decisions.length,0);
  now+=3600001;
  const body={action:'version-decide',id:'software-check-owned',csrf:old,'choice-0':'KEEP','version-0':''};
  const expired=await f.request(url,body);
  assert.equal(expired.status,403);assert.match(expired.body,/选择尚未保存/);assert.match(expired.body,/href="\/science\?session=student#software-check-owned"/);
  assert.equal(f.decisions.length,0);
  const fresh=JSON.parse((await f.request(url+'&csrf=1')).body).csrf;
  assert.notEqual(fresh,old);assert.equal(f.decisions.length,0);
  const saved=await f.request(url,{...body,csrf:fresh});assert.equal(saved.status,303);assert.equal(saved.headers.Location,url+'#software-check-owned');
  assert.equal(f.decisions.length,1);assert.deepEqual(f.decisions[0][1].choices,[{id:'python',action:'KEEP',version:''}]);
});

test('token renewal retains host authentication and session isolation; forged tokens never save',async t=>{
  const f=fixture(t),url='/science?session=student',body={action:'version-decide',id:'owned','choice-0':'KEEP'};
  assert.equal((await f.request(url+'&csrf=1',null,{cookie:'invalid'})).status,401);
  const foreign=JSON.parse((await f.request('/science?session=other&csrf=1')).body).csrf;
  for(const csrf of [undefined,'wrong',foreign])assert.equal((await f.request(url,{...body,csrf})).status,403);
  const own=JSON.parse((await f.request(url+'&csrf=1')).body).csrf;
  assert.match((await f.request(url,{...body,csrf:own},{origin:'https://untrusted.example'})).body,/SCIENCE_ORIGIN_DENIED/);
  assert.equal(f.decisions.length,0);
});

function client(fetch){
  let handler;const input={value:'expired'},button={disabled:false},notices=[],posts=[];
  const form={querySelector:()=>input,querySelectorAll:()=>[button],addEventListener:(name,fn)=>{handler=fn;},append:n=>notices.push(n),valid:true,
    requestSubmit(submitter){if(!this.valid)return;const event={submitter,preventDefault(){this.prevented=true;}};handler(event);if(!event.prevented)posts.push({csrf:input.value,submitter});}};
  const document={body:{dataset:{scienceSession:'student'}},querySelectorAll:()=>[form],createElement:()=>({setAttribute(){}})};
  installScienceForms({document,fetch});
  return {form,input,button,notices,posts,submit:()=>handler({submitter:button,preventDefault(){}})};
}

test('human submit renews before one native POST, retaining the submitter and preventing duplicate clicks',async()=>{
  let resolve;const calls=[],f=client((url,options)=>{calls.push({url,options});return new Promise(r=>{resolve=r;});});
  assert.equal(calls.length,0);const pending=f.submit();assert.equal(f.button.disabled,true);await f.submit();assert.equal(calls.length,1);assert.equal(f.posts.length,0);
  const token='a'.repeat(48);resolve({ok:true,json:async()=>({csrf:token})});await pending;
  assert.equal(calls[0].url,'/science?session=student&csrf=1');assert.equal(calls[0].options.credentials,'same-origin');assert.equal(calls[0].options.cache,'no-store');
  assert.deepEqual(f.posts,[{csrf:token,submitter:f.button}]);assert.equal(f.button.disabled,true);
  await f.submit();assert.equal(calls.length,1);assert.equal(f.posts.length,1);
});

test('renewal failure preserves the form and requires another user click; it never submits or retries',async()=>{
  for(const fetch of [async()=>{throw Error('network');},async()=>({ok:false}),async()=>({ok:true,json:async()=>({csrf:'invalid'})})]){
    const f=client(fetch);await f.submit();assert.equal(f.posts.length,0);assert.equal(f.input.value,'expired');assert.equal(f.button.disabled,false);assert.match(f.notices[0].textContent,/选择尚未保存/);
  }
});

test('constraint validation cannot leave a bypass for a later submit',async()=>{
  let calls=0;const f=client(async()=>{calls++;return {ok:true,json:async()=>({csrf:'b'.repeat(48)})};});
  f.form.valid=false;await f.submit();assert.equal(f.posts.length,0);
  f.form.valid=true;await f.submit();assert.equal(calls,2);assert.equal(f.posts.length,1);
});
