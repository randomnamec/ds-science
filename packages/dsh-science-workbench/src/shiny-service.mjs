import { nullDevice } from './platform.mjs';
import { createServer } from 'node:http';
import { request as httpRequest } from 'node:http';
import { createServer as createNetServer } from 'node:net';
import { randomBytes } from 'node:crypto';
import { fail,now } from './store.mjs';
import { resourcePath } from './executor.mjs';
const port=()=>new Promise((accept,reject)=>{const server=createNetServer();server.once('error',reject);server.listen(0,'127.0.0.1',()=>{const p=server.address().port;server.close(()=>accept(p));});});
export class ShinyService {
 constructor(service){this.service=service;this.live=new Map();this.opening=new Map();}
 async open(scope){if(this.opening.has(scope.session))return this.opening.get(scope.session);const pending=this.start(scope);this.opening.set(scope.session,pending);try{return await pending;}finally{this.opening.delete(scope.session);}}
 async openImage(scope,artifactId){this.service.images.image(scope,artifactId);const key=scope.session+':'+artifactId;if(this.opening.has(key))return this.opening.get(key);const pending=this.start(scope,artifactId);this.opening.set(key,pending);try{return await pending;}finally{this.opening.delete(key);}}
 async start(scope,artifactId=null){
  const key=artifactId?scope.session+':'+artifactId:scope.session;
  if(this.live.has(key))return {status:'RUNNING',url:this.live.get(key).url};
  const s=this.service;if(!s.compute)fail('SCIENCE_COMPUTE_SERVICE_REQUIRED');const backendId=artifactId?'compute-backend-local':s.compute.defaultBackend(scope),backend=s.compute.backend(backendId),wsl=backend.type==='wsl';s.compute.requireOperation(scope,backendId,'port_forward');if(wsl&&s.kernels.policy(scope).mode!=='danger-full-access')fail('WORKSPACE_REMOTE_REQUIRES_FULL_ACCESS_SESSION');const check=wsl?await s.compute.versionGate(scope,backend,{id:'shiny:'+scope.session,language:'r',code:'',packages:['jsonlite','shiny','httpuv','curl'],builtin:true},{role:'UI'}):await s.versions.gate(scope,{language:'r',packages:['jsonlite','shiny','httpuv','curl'],taskId:'shiny:'+scope.session,role:'UI'});if(check.status!=='READY')return {status:check.status,checkId:check.id,url:`/science?session=${encodeURIComponent(scope.session)}#${check.id}`,software:check.software};
  const secret=randomBytes(32).toString('hex');let shinyPort=await port();
  const record=s.store.create('plot-service',scope,{status:'STARTING',url:`/science/plots/${encodeURIComponent(scope.session)}/${artifactId?'image/'+encodeURIComponent(artifactId)+'/':''}`,engine:'R_SHINY',artifactId,started:now()});
  // Private control channel: ephemeral credential in process memory only, session-scoped.
  const control=createServer(async(req,res)=>{
   try{
    if(req.headers['x-science-control']!==secret){res.writeHead(401).end();return;}
    let body='';for await(const chunk of req){body+=chunk;if(Buffer.byteLength(body)>1048576)fail('SCIENCE_SHINY_CONTROL_LIMIT');}
    const args=body?JSON.parse(body):{};let value;
    if(artifactId&&req.url==='/image-context'){const context=s.images.context(scope,artifactId);value={...context,imageBase64:s.store.readBlob(context.artifact.sha256).toString('base64')};}
    else if(artifactId&&req.url==='/image-redraw'){const image=s.images.image(scope,artifactId);value=s.images.redraw(scope,{...args,artifactId,sha256:image.sha256},{source:'SHINY'});}
    else if(artifactId)fail('SCIENCE_SHINY_IMAGE_ACTION_INVALID');
    else if(req.url==='/gallery')value={plots:s.store.all(scope.project,'plot-spec').filter(p=>p.session===scope.session).map(p=>s.plots.context(scope,p.id))};
    else if(req.url==='/figure-context')value=s.figures.context(scope,args.figureId);
    else if(req.url==='/figures')value={figures:s.store.all(scope.project,'figure-state').filter(f=>f.session===scope.session).map(f=>s.figures.context(scope,f.id))};
    else if(req.url==='/figure-reference'){const f=s.figures.get(scope,args.figureId,'figure-state'),ref=s.figures.get(scope,f.referenceId,'figure-reference'),a=s.store.get(ref.sourceArtifactId,scope.project,'artifact');value={mediaType:ref.image.format==='PNG'?'image/png':null,base64:ref.image.format==='PNG'?s.store.readBlob(a.sha256).toString('base64'):null,download:`/science?session=${encodeURIComponent(scope.session)}&artifact=${encodeURIComponent(a.id)}`,sourceHash:ref.sourceHash,visualInspection:ref.visualInspection};}
    else if(req.url==='/figure-validate')value=s.figures.validate(scope,args);
    else if(req.url==='/figure-repair')value=s.figures.repair(scope,args);
    else if(req.url==='/update')value=s.plots.update(scope,args);
    else if(req.url==='/submit')value=await s.plots.submit(scope,args);
    else if(req.url==='/cancel')value=s.plots.cancel(scope,args.plotId);
    else if(req.url==='/export')value=s.plots.export(scope,args);
    else if(req.url==='/image'){const p=s.plots.get(scope,args.plotId);const revision=s.plots.get(scope,args.revisionId??p.currentRevisionId,'plot-revision');if(revision.plotId!==p.id)fail('SCIENCE_PLOT_REVISION_MISMATCH');const a=s.store.get(revision.previewArtifactId??revision.figureArtifactId,scope.project,'artifact');value={mediaType:a.mediaType,base64:s.store.readBlob(a.sha256).toString('base64')};}
    else fail('SCIENCE_SHINY_CONTROL_ACTION_INVALID');
    res.setHeader('Content-Type','application/json');res.end(JSON.stringify(value));
   }catch(error){res.writeHead(400,{'Content-Type':'application/json'}).end(JSON.stringify({error:String(error.message)}));}
  });
  await new Promise(accept=>control.listen(0,'127.0.0.1',accept));
  try{
   let handle,confined;
   if(wsl){
    const result=await s.compute.adapter(backendId).openUI({secret,executable:check.lockedEnvironment.executorPath??check.lockedEnvironment.identity.path,environment:{R_LIBS_USER:(check.lockedEnvironment.libraryPaths??[]).join(':')},onControl:async(path,body)=>{
      if(typeof path!=='string'||!/^\/[a-z-]+$/.test(path))fail('SCIENCE_SHINY_CONTROL_ACTION_INVALID');
      const response=await fetch(`http://127.0.0.1:${control.address().port}${path}`,{method:'POST',headers:{'x-science-control':secret,'Content-Type':'application/json'},body:JSON.stringify(body),signal:AbortSignal.timeout(30000)});
      const value=await response.json();if(!response.ok)fail(value.error??'SCIENCE_SHINY_CONTROL_FAILED');return value;
    }});handle=result.handle;shinyPort=result.port;confined={enforcement:'WSL2_UBUNTU_UI; managed analysis jobs remain isolated'};
   }else{
   const uiExecution=s.versions.execution(scope,'r','UI'),exe=await s.ctx.subprocess.resolveExecutable(uiExecution.executable);if(!exe)fail('SCIENCE_R_SHINY_UNAVAILABLE');
   const policy=s.kernels.policy(scope);const argv=[exe,'--vanilla',resourcePath(artifactId?'shiny/image-app.R':'shiny/app.R')];confined=policy.mode==='danger-full-access'?{argv,enforcement:'none'}:await s.ctx.sandbox.confine(argv,policy);
   handle=s.ctx.subprocess.spawn({argv:confined.argv,cwd:scope.root,env:{SCIENCE_SHINY_PORT:String(shinyPort),SCIENCE_CONTROL_PORT:String(control.address().port),SCIENCE_SHINY_SECRET:secret,R_PROFILE_USER:nullDevice,R_ENVIRON_USER:nullDevice,...uiExecution.env},stdio:{stdin:'pipe',stdout:'pipe',stderr:{maxBytes:4000}},graceMs:1000});handle.stdin.end();
   }
   const entry={key,artifactId,handle,control,port:shinyPort,secret,recordId:record.id,url:record.url,scope,backendId};this.live.set(key,entry);
   handle.done.then(()=>{if(this.live.get(key)===entry){this.live.delete(key);s.store.update(record.id,scope.project,{status:'STOPPED',ended:now()});}control.close();entry.disposeUpgrade?.();}).catch(()=>{});
   let ready=false;for(let i=0;i<80;i++){if(!this.live.has(key))break;try{const r=await fetch(`http://127.0.0.1:${shinyPort}/`,{headers:{'Shiny-Shared-Secret':secret},signal:AbortSignal.timeout(500)});if(r.ok){ready=true;break;}}catch{}await new Promise(accept=>setTimeout(accept,100));}
   if(!ready){handle.terminate();fail('SCIENCE_R_SHINY_UNAVAILABLE:'+String(handle.collected?.stderr?.readFrom(0)?.text??'').slice(-1500));}
   s.store.update(record.id,scope.project,{status:'RUNNING',enforcement:confined.enforcement});
   if(s.ctx.webServer)entry.disposeUpgrade=s.ctx.webServer.registerUpgrade({path:entry.url+'websocket/',handler:(req,socket,head)=>this.upgrade(entry,req,socket,head)});
   return {status:'RUNNING',url:entry.url,serviceId:record.id,openingDoesNotCompute:true};
  }catch(error){control.close();s.store.update(record.id,scope.project,{status:'FAILED',error:String(error.message)});throw error;}
 }
 admit(entry,req){if(entry.artifactId)try{this.service.compute.requireOperation(entry.scope,entry.backendId,'port_forward');}catch{return false;}const reject=this.service.ctx.connection.requestRejection(req);if(reject)return false;const origin=req.headers.origin;if(origin&&new URL(origin).host!==req.headers.host)return false;return Boolean(this.live.get(entry.key??entry.scope.session)===entry);}
 proxy(req,res){
  const pathname=new URL(req.url,'http://localhost').pathname;const entry=[...this.live.values()].filter(e=>pathname.startsWith(e.url)).sort((a,b)=>b.url.length-a.url.length)[0];
  if(!entry){res.writeHead(404).end('Shiny service stopped; reopen the editor from Science.');return;}
  if(!this.admit(entry,req)){res.writeHead(401).end();return;}
  const suffix=req.url.slice(entry.url.length);const upstream=httpRequest({host:'127.0.0.1',port:entry.port,path:'/'+suffix,method:req.method,headers:{...req.headers,host:`127.0.0.1:${entry.port}`,'shiny-shared-secret':entry.secret}},reply=>{
   const headers={...reply.headers,'cache-control':'no-store','x-content-type-options':'nosniff','referrer-policy':'same-origin'};delete headers['set-cookie'];headers['content-security-policy']="default-src 'self' data:; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'self'; base-uri 'self'";res.writeHead(reply.statusCode,headers);reply.pipe(res);
  });upstream.on('error',()=>{if(!res.headersSent)res.writeHead(502);res.end('Shiny upstream unavailable');});req.pipe(upstream);
 }
 upgrade(entry,req,socket,head){
  if(!this.admit(entry,req)){socket.end('HTTP/1.1 401 Unauthorized\r\n\r\n');return;}
  const upstream=httpRequest({host:'127.0.0.1',port:entry.port,path:'/websocket/',headers:{...req.headers,host:`127.0.0.1:${entry.port}`,'shiny-shared-secret':entry.secret}});
  upstream.on('upgrade',(reply,remote,remoteHead)=>{socket.write('HTTP/1.1 101 Switching Protocols\r\n'+Object.entries(reply.headers).map(([k,v])=>`${k}: ${v}`).join('\r\n')+'\r\n\r\n');if(remoteHead.length)socket.write(remoteHead);if(head.length)remote.write(head);remote.pipe(socket);socket.pipe(remote);socket.on('close',()=>remote.destroy());remote.on('close',()=>socket.destroy());});upstream.on('response',reply=>{socket.end(`HTTP/1.1 ${reply.statusCode} Bad Gateway\r\n\r\n`);});upstream.on('error',()=>socket.destroy());upstream.end();
 }
 async closeSession(session){await Promise.allSettled([...this.opening.entries()].filter(([key])=>key===session||key.startsWith(session+':')).map(([,p])=>p));for(const [key,entry] of [...this.live])if(entry.scope.session===session){entry.disposeUpgrade?.();entry.control.close();entry.handle.terminate();await entry.handle.done;this.live.delete(key);}}
 async close(){await Promise.allSettled([...this.opening.values()]);const entries=[...this.live.values()];for(const e of entries){e.disposeUpgrade?.();e.control.close();e.handle.terminate();}await Promise.allSettled(entries.map(e=>e.handle.done));this.live.clear();}
}
