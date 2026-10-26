import { activitySnapshot } from './activity.mjs';
const send=(res,status,data)=>{res.writeHead(status,{'Content-Type':'application/json; charset=utf-8'});res.end(JSON.stringify(data));};
const number=(value,fallback)=>value===null?fallback:/^\d+$/.test(value)?Number(value):NaN;
const drained=res=>new Promise(resolve=>{
  const done=()=>{for(const type of ['drain','close','error'])res.off(type,done);resolve();};
  for(const type of ['drain','close','error'])res.once(type,done);
  if(res.destroyed||res.writableEnded)done();
});

/** Read-only endpoints, authenticated by the existing host connection fence. */
export function runtimeHandler(ctx,service,{pollMs=500,heartbeatMs=15000}={}) {
  return async(req,res)=>{
    let timer,heartbeat,closed=false;
    const cleanup=()=>{closed=true;clearInterval(timer);clearInterval(heartbeat);};
    try {
      if(!ctx.connection.authorizeIndex(req,res))return;
      if(ctx.connection.requestRejection?.(req)!==undefined){send(res,403,{error:'SCIENCE_ORIGIN_DENIED'});return;}
      res.setHeader('Cache-Control','no-store');res.setHeader('X-Content-Type-Options','nosniff');
      if(req.method!=='GET'){res.setHeader('Allow','GET');send(res,405,{error:'SCIENCE_RUNTIME_READ_ONLY'});return;}
      if(!service.runtime){send(res,503,{error:'SCIENCE_RUNTIME_UNAVAILABLE'});return;}
      const url=new URL(req.url,'http://localhost'),session=url.searchParams.get('session');
      if(!session){send(res,400,{error:'SCIENCE_SESSION_REQUIRED'});return;}
      if(!ctx.sessions.get(session))await ctx.sessionController.resolveAgent(session);
      const scope=service.runtime.scope(session);
      if(!scope){send(res,404,{error:'SCIENCE_SESSION_NOT_FOUND'});return;}
      const path=url.pathname.slice('/science/runtime'.length).replace(/\/$/,''),journal=service.runtime.journal;
      if(path===''){send(res,200,service.runtime.summary(scope));return;}
      if(path==='/activity'){
        const selection={turn:number(url.searchParams.get('turn'),null),runId:url.searchParams.get('run')};
        const snapshot=()=>activitySnapshot(service.runtime,scope,selection);
        const initial=snapshot();
        if(url.searchParams.get('stream')!=='1'){send(res,200,initial);return;}
        // These are replaceable snapshots, not deltas. Every reconnect receives a full,
        // bounded current view, including late SSH collection after the agent turn ends.
        res.writeHead(200,{'Content-Type':'text/event-stream; charset=utf-8','X-Accel-Buffering':'no'});
        res.flushHeaders?.();res.on('close',cleanup);res.on('error',cleanup);
        let revision=null,pumping=false;
        const pump=async()=>{
          if(closed||pumping)return;pumping=true;
          try{
            const current=service.runtime.scope(session);
            if(service.runtime.closed||!current||current.project!==scope.project||ctx.connection.requestRejection?.(req)!==undefined){cleanup();res.end();return;}
            const value=snapshot();if(value.revision===revision)return;
            if(!res.write(`id: ${value.revision}\nevent: snapshot\ndata: ${JSON.stringify(value)}\n\n`))await drained(res);
            revision=value.revision;
          }catch{cleanup();res.end();}finally{pumping=false;}
        };
        timer=setInterval(pump,pollMs);timer.unref?.();
        heartbeat=setInterval(()=>{if(!closed&&!pumping)res.write(': heartbeat\n\n');},heartbeatMs);heartbeat.unref?.();
        await pump();return;
      }
      if(path==='/chain'){
        send(res,200,service.runtime.lineage.chain(scope,url.searchParams.get('run'),{
          afterSeq:number(url.searchParams.get('afterSeq'),0),limit:number(url.searchParams.get('limit'),200)}));return;
      }
      if(path==='/record'){
        send(res,200,service.runtime.lineage.record(scope,url.searchParams.get('id'),{
          limit:number(url.searchParams.get('limit'),50)}));return;
      }
      if(path==='/request'){
        send(res,200,journal.request(scope,url.searchParams.get('id'),{includeManifest:url.searchParams.get('manifest')==='1'}));return;
      }
      if(path!=='/events'){send(res,404,{error:'SCIENCE_RUNTIME_ROUTE_NOT_FOUND'});return;}
      const runId=url.searchParams.get('run'),cursorValue=url.searchParams.get('afterSeq')??req.headers['last-event-id']??null;
      let cursor=number(cursorValue,0);
      journal.events(scope,runId,{afterSeq:cursor,limit:1}); // Validate scope/cursor before starting SSE.
      if(url.searchParams.get('stream')!=='1'){
        const events=journal.events(scope,runId,{afterSeq:cursor});
        send(res,200,{events,nextCursor:events.at(-1)?.seq??cursor,lastSeq:journal.get(scope,runId).lastSeq});return;
      }
      res.writeHead(200,{'Content-Type':'text/event-stream; charset=utf-8','X-Accel-Buffering':'no'});
      res.flushHeaders?.();
      res.on('close',cleanup);res.on('error',cleanup);
      let pumping=false;
      const pump=async()=>{
        if(closed||pumping)return;pumping=true;
        try {
          if(service.runtime.closed||ctx.connection.requestRejection?.(req)!==undefined){cleanup();res.end();return;}
          // Re-check session lifetime and project scope after a reconnect or host session change.
          const current=service.runtime.scope(session);
          if(!current||current.project!==scope.project){cleanup();res.end();return;}
          const events=journal.events(scope,runId,{afterSeq:cursor});
          for(const event of events){
            if(closed)return;
            if(!res.write(`id: ${event.seq}\nevent: runtime\ndata: ${JSON.stringify(event)}\n\n`)){
              await drained(res);if(closed)return;
            }
            cursor=event.seq;
          }
        }catch{cleanup();res.end();}finally{pumping=false;}
      };
      timer=setInterval(pump,pollMs);timer.unref?.();
      heartbeat=setInterval(()=>{if(!closed&&!pumping)res.write(': heartbeat\n\n');},heartbeatMs);heartbeat.unref?.();
      await pump();
    }catch(error){cleanup();if(res.headersSent){res.end();return;}
      const code=String(error.code??'SCIENCE_RUNTIME_REQUEST_FAILED');
      send(res,/NOT_FOUND/.test(code)?404:/CURSOR|LIMIT|REQUIRED/.test(code)?400:500,{error:code});}
  };
}
