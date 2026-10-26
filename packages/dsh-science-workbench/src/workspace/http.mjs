import { readFileSync } from 'node:fs';
import { timingSafeEqual,randomBytes } from 'node:crypto';
import { fail } from '../store.mjs';
import { lessonById } from '../classroom/catalog.mjs';
import { classroomPage } from '../classroom/view.mjs';
import { monitorPage } from './monitor-view.mjs';
import { getPlottieStudioState, ensurePlottieShinyStudio, recordPlottieStudioChoice } from '../plottie-templates.mjs';
import {recommendWorkspaceData,readPlotData,transferPlotData} from './plot-data.mjs';

const assets={
  'activity.css':['./activity.css','text/css; charset=utf-8'],
  'client.js':['./client.js','text/javascript; charset=utf-8'],
  'science-forms.js':['./science-forms.js','text/javascript; charset=utf-8'],
  'monitor.js':['./monitor.js','text/javascript; charset=utf-8'],
  'monitor.css':['./monitor.css','text/css; charset=utf-8'],
  'workspace.css':['./workspace.css','text/css; charset=utf-8'],
  'workspace-page.css':['./workspace-page.css','text/css; charset=utf-8'],
  'help.css':['./help.css','text/css; charset=utf-8'],
  'theme.css':['./theme.css','text/css; charset=utf-8'],
  'theme.js':['./theme.js','text/javascript; charset=utf-8'],
  'classroom.css':['../classroom/classroom.css','text/css; charset=utf-8'],
  'classroom.js':['../classroom/classroom.js','text/javascript; charset=utf-8'],
  'xterm.js':['./vendor/xterm.js','text/javascript; charset=utf-8'],
  'addon-fit.js':['./vendor/addon-fit.js','text/javascript; charset=utf-8'],
  'xterm.css':['./vendor/xterm.css','text/css; charset=utf-8'],
  'pdf-loader.js':['./pdf-loader.js','text/javascript; charset=utf-8'],
  'pdf.mjs':['./vendor/pdf.mjs','text/javascript; charset=utf-8'],
  'pdf.worker.mjs':['./vendor/pdf.worker.mjs','text/javascript; charset=utf-8'],
};
for(const id of ['rnaseq','single-cell','spatial','epigenetics','plotting','reconstruction','report'])
  assets['help-covers/'+id+'.png']=['./help-covers/'+id+'.png','image/png'];
for(const id of ['plot-volcano','plot-pca','plot-heatmap','plot-gsea','plot-enrichment-dot','plot-enrichment-bar','plot-wgcna'])
  assets['plot-covers/'+id+'.png']=['./plot-covers/'+id+'.png','image/png'];
const pdfFiles=JSON.parse(readFileSync(new URL('./vendor/manifest.json',import.meta.url),'utf8'))
  .find(v=>v.package==='pdfjs-dist').files;
for(const path of Object.keys(pdfFiles))if(/^(cmaps|standard_fonts|wasm)\//.test(path))assets[path]=['./vendor/'+path,
  /\.m?js$/.test(path)?'text/javascript; charset=utf-8':path.endsWith('.wasm')?'application/wasm':'application/octet-stream'];

export function validateCSRF(req,value,token,connection) {
  // Desktop validates dsh-app://app and forwards with its Host cookie while
  // removing Origin. Let DSH admit that request through its Host/Origin fence.
  if(typeof connection?.requestRejection==='function') {
    if(connection.requestRejection(req)!==undefined)fail('SCIENCE_ORIGIN_DENIED');
  } else {
    // Older hosts without the native fence retain the strict browser policy.
    let sameOrigin=false;
    try {const origin=new URL(req.headers.origin);sameOrigin=['http:','https:'].includes(origin.protocol)&&origin.host===req.headers.host;}catch{}
    if(!sameOrigin)fail('SCIENCE_ORIGIN_DENIED');
  }
  if(!token||Date.now()-token.created>3600000||typeof value!=='string')fail('SCIENCE_CSRF_DENIED');
  const received=Buffer.from(value),expected=Buffer.from(token.value);
  if(received.length!==expected.length||!timingSafeEqual(received,expected))fail('SCIENCE_CSRF_DENIED');
}

export function colabNotebook() {
  const source=readFileSync(new URL('../../workers/workspace_bridge.py',import.meta.url),'utf8');
  const cells=[
    {cell_type:'markdown',metadata:{},source:[
      '# Science Workbench · Colab 文件与终端连接\n',
      '执行下一单元格，在自己的 Colab runtime 启动连接桥。令牌允许访问 `/content` 文件，并允许以当前 runtime 用户操作终端。终端具有该 runtime 的账户权限，文件根目录不是终端沙箱。请使用自己的专用 runtime。\n',
      '桥接只监听 127.0.0.1。用已有 HTTPS 隧道转发 8765 端口，或运行下方可选 ngrok 单元格。在 Science 右侧选择「添加连接 → Colab / HTTPS 桥接」，填写 HTTPS 地址与令牌。令牌仅存于插件当前进程。停止末尾单元格会关闭桥接。\n']},
    {cell_type:'code',metadata:{},execution_count:null,outputs:[],source:[
      'import secrets, threading\n',
      'bridge_namespace = {"__name__": "science_workspace_bridge"}\n',
      'exec(compile('+JSON.stringify(source)+', "science_workspace_bridge.py", "exec"), bridge_namespace)\n',
      'SCIENCE_WORKSPACE_TOKEN = secrets.token_urlsafe(32)\n',
      'workspace_server = bridge_namespace["make_server"]("/content", SCIENCE_WORKSPACE_TOKEN, 8765, allow_terminal=True)\n',
      'threading.Thread(target=workspace_server.serve_forever, daemon=True).start()\n',
      'print("端口: 8765；连接令牌（请仅填入自己的 Science 工作区）:")\n',
      'print(SCIENCE_WORKSPACE_TOKEN)\n']},
    {cell_type:'markdown',metadata:{},source:['## 可选：使用自己的 ngrok 账户\n','已有 HTTPS 隧道时跳过此步骤。此步骤安装 pyngrok，并向 ngrok 提供你输入的账户令牌。ngrok 的账户限制与费用由账户设置决定。\n']},
    {cell_type:'code',metadata:{},execution_count:null,outputs:[],source:[
      'import sys, subprocess, getpass\n',
      'subprocess.run([sys.executable, "-m", "pip", "install", "pyngrok"], check=True)\n',
      'from pyngrok import ngrok\n',
      'ngrok.set_auth_token(getpass.getpass("自己的 ngrok authtoken: "))\n',
      'workspace_tunnel = ngrok.connect(8765, "http", bind_tls=True)\n',
      'print("Science 桥接地址:", workspace_tunnel.public_url)\n']},
    {cell_type:'code',metadata:{},execution_count:null,outputs:[],source:[
      '# 完成操作后运行，关闭所有终端和桥接。\n',
      'workspace_server.bridge.close()\n',
      'workspace_server.shutdown()\n',
      'workspace_server.server_close()\n',
      'if "workspace_tunnel" in globals():\n',
      '    ngrok.disconnect(workspace_tunnel.public_url)\n']},
  ];
  return JSON.stringify({nbformat:4,nbformat_minor:5,metadata:{kernelspec:{display_name:'Python 3',language:'python',name:'python3'},language_info:{name:'python'}},cells});
}

export function workspaceHandler(ctx,service,workspace,tokens,classroom,updater) {
  let plottieCsrf=null;
  const currentTables=new Map();
  return async(req,res)=>{
    try {
      if(!ctx.connection.authorizeIndex(req,res))return;
      res.setHeader('Cache-Control','no-store');res.setHeader('X-Content-Type-Options','nosniff');
      res.setHeader('Referrer-Policy','same-origin');
      const url=new URL(req.url,'http://localhost'),path=url.pathname.slice('/science/workspace/'.length);
      if(path==='plot-recommendations'){
        if(req.method!=='GET'){res.writeHead(405).end();return;}
        const session=url.searchParams.get('session');if(!session)fail('WORKSPACE_SESSION_REQUIRED');
        if(!ctx.sessions.get(session))await ctx.sessionController.resolveAgent(session);
        const scope=service.scope(session),key=JSON.stringify([session,scope.root]);
        const selected=url.searchParams.has('path')?{source:url.searchParams.get('source')||'local',path:url.searchParams.get('path')}:currentTables.get(key);
        const result=await recommendWorkspaceData(workspace,scope,selected);
        res.setHeader('Content-Type','application/json; charset=utf-8');res.end(JSON.stringify(result));return;
      }
      if(path==='updates') {
        if(!updater){res.writeHead(503).end();return;}
        res.setHeader('Content-Type','application/json');
        if(req.method==='GET') {
          if(!updater.csrf||Date.now()-updater.csrf.created>=3600000)updater.csrf={value:randomBytes(24).toString('hex'),created:Date.now()};
          const state=url.searchParams.get('check')==='1'?await updater.check({manual:url.searchParams.get('manual')==='1'}):updater.snapshot();
          res.end(JSON.stringify({...state,csrf:updater.csrf.value}));return;
        }
        if(req.method==='POST') {
          const chunks=[];let size=0;for await(const chunk of req){size+=chunk.length;if(size>2048)fail('SCIENCE_FORM_TOO_LARGE');chunks.push(chunk);}
          const args=JSON.parse(Buffer.concat(chunks).toString('utf8'));validateCSRF(req,args.csrf,updater.csrf,ctx.connection);
          if(args.action!=='update')fail('UPDATE_ACTION_UNKNOWN');
          try {const state=updater.start(args.revision);res.writeHead(202).end(JSON.stringify(state));}
          catch(error){res.writeHead(409).end(JSON.stringify({error:error.message}));}
          return;
        }
        res.writeHead(405).end();return;
      }
      if(path==='figure-studio'||path==='plottie-studio') {
        res.setHeader('Content-Type','application/json; charset=utf-8');
        let cwd=process.cwd();
        const sessionParam=url.searchParams.get('session');
        if(sessionParam){try{if(!ctx.sessions.get(sessionParam))await ctx.sessionController.resolveAgent(sessionParam);cwd=service.scope(sessionParam).root;}catch{}}
        if(!plottieCsrf||Date.now()-plottieCsrf.created>=3600000)plottieCsrf={value:randomBytes(24).toString('hex'),created:Date.now()};
        if(req.method==='GET') {
          const state=getPlottieStudioState({cwd});
          res.end(JSON.stringify({...state,csrf:plottieCsrf.value}));return;
        }
        if(req.method==='POST') {
          const chunks=[];let size=0;for await(const chunk of req){size+=chunk.length;if(size>16384)fail('SCIENCE_FORM_TOO_LARGE');chunks.push(chunk);}
          const args=JSON.parse(Buffer.concat(chunks).toString('utf8'));validateCSRF(req,args.csrf,plottieCsrf,ctx.connection);
          if(args.action==='open') {
            const launched=ensurePlottieShinyStudio({cwd,skill:args.skill,templateId:args.templateId,inputPath:args.inputPath,openBrowser:Boolean(args.openBrowser),port:args.port});
            const state=recordPlottieStudioChoice('opened',{cwd});
            res.end(JSON.stringify({...launched,status:'OPENED',render:state.render,csrf:plottieCsrf.value}));return;
          }
          if(args.action==='ensure') {
            let table=null;
            if(args.dataPath!==undefined){
              if(!sessionParam)fail('WORKSPACE_SESSION_REQUIRED');
              if(!ctx.sessions.get(sessionParam))await ctx.sessionController.resolveAgent(sessionParam);
              const scope=service.scope(sessionParam);cwd=scope.root;
              table=await readPlotData(workspace,scope,{source:args.dataSource||'local',path:args.dataPath});
            }
            const launched=ensurePlottieShinyStudio({cwd,skill:args.skill,templateId:args.templateId,inputPath:args.inputPath,openBrowser:false,port:args.port});
            const report=table?await transferPlotData(launched,table):null;
            if(report&&!report.recommendations.some(r=>r.skill_id===args.skill))fail('PLOT_DATA_NO_LONGER_MATCHES');
            const state=getPlottieStudioState({cwd});
            res.end(JSON.stringify({...launched,status:'READY',render:state.render,dataset_id:report?.dataset_id??null,csrf:plottieCsrf.value}));return;
          }
          if(args.action==='dismiss') {
            const state=recordPlottieStudioChoice('deferred',{cwd});
            res.end(JSON.stringify({...state,status:'DEFERRED',csrf:plottieCsrf.value}));return;
          }
          fail('PLOTTIE_STUDIO_ACTION_UNKNOWN');
        }
        res.writeHead(405).end();return;
      }
      if(req.method==='GET'&&Object.hasOwn(assets,path)) {
        const [file,type]=assets[path];res.setHeader('Content-Type',type);res.end(readFileSync(new URL(file,import.meta.url)));return;
      }
      if(req.method==='GET'&&path==='colab.ipynb') {
        res.setHeader('Content-Type','application/x-ipynb+json');res.setHeader('Content-Disposition','attachment; filename="science-workspace-colab.ipynb"');res.end(colabNotebook());return;
      }
      if(!['api','download','classroom','classroom-api','monitor','monitor-state'].includes(path)){res.writeHead(404).end();return;}
      const session=url.searchParams.get('session');if(!session)fail('WORKSPACE_SESSION_REQUIRED');
      if(!ctx.sessions.get(session))await ctx.sessionController.resolveAgent(session);
      const scope=service.scope(session);
      if(path==='monitor'||path==='monitor-state'){
        if(req.method!=='GET'){res.writeHead(405).end();return;}
        if(path==='monitor-state'){
          res.setHeader('Content-Type','application/json; charset=utf-8');res.end(JSON.stringify(await workspace.monitor.snapshot(scope)));return;
        }
        const nonce=randomBytes(18).toString('base64');
        res.setHeader('Content-Security-Policy',`default-src 'none'; style-src 'self'; script-src 'nonce-${nonce}' 'strict-dynamic'; connect-src 'self'; base-uri 'none'; frame-ancestors 'self'`);
        res.setHeader('Content-Type','text/html; charset=utf-8');res.end(monitorPage({session,nonce}));return;
      }
      if(path==='classroom'){
        if(req.method!=='GET'){res.writeHead(405).end();return;}
        const lesson=lessonById(url.searchParams.get('lesson')),language=url.searchParams.get('language')==='zh'?'zh':'en';
        const nonce=randomBytes(18).toString('base64'),prior=tokens.get(session);
        const token=prior&&Date.now()-prior.created<3600000?prior:{value:randomBytes(24).toString('hex'),created:Date.now()};
        tokens.set(session,token);if(tokens.size>1000)tokens.delete(tokens.keys().next().value);
        res.setHeader('Content-Security-Policy',`default-src 'none'; style-src 'self'; script-src 'nonce-${nonce}' 'strict-dynamic'; connect-src 'self'; img-src 'self'; base-uri 'none'; frame-ancestors 'self'; form-action 'self'`);
        res.setHeader('Content-Type','text/html; charset=utf-8');
        res.end(classroomPage({lesson,state:classroom.state(scope,lesson.id),session,language,csrf:token.value,nonce}));return;
      }
      if(path==='download') {
        if(req.method!=='GET'){res.writeHead(405).end();return;}
        const file=await workspace.read(scope,url.searchParams.get('source'),url.searchParams.get('path'),{download:true});
        res.setHeader('Content-Type','application/octet-stream');
        res.setHeader('Content-Security-Policy',"default-src 'none'; sandbox");
        res.setHeader('Content-Disposition',`attachment; filename="download"; filename*=UTF-8''${encodeURIComponent(file.name).replace(/'/g,'%27')}`);
        res.end(Buffer.from(file.base64,'base64'));return;
      }
      if(req.method!=='POST'){res.writeHead(405).end();return;}
      const chunks=[];let size=0;for await(const chunk of req){size+=chunk.length;if(size>128*1024)fail('SCIENCE_FORM_TOO_LARGE');chunks.push(chunk);}
      const args=JSON.parse(Buffer.concat(chunks).toString('utf8'));validateCSRF(req,args.csrf,tokens.get(session),ctx.connection);
      let result;
      if(path==='classroom-api'){
        lessonById(args.lessonId);
        const controller=new AbortController();req.on('aborted',()=>controller.abort());res.on('close',()=>{if(!res.writableEnded)controller.abort();});
        switch(args.action){
          case 'start':result=classroom.start(scope,args.lessonId);break;
          case 'state':result=classroom.state(scope,args.lessonId);break;
          case 'navigate':result=classroom.navigate(scope,args.lessonId,args.step);break;
          case 'quiz':result=classroom.quiz(scope,args.lessonId,args.answer);break;
          case 'choose':result=classroom.choose(scope,args.lessonId,args.stepId,args.methodId);break;
          case 'settings':result=classroom.settings(scope,args.lessonId,{compute:args.compute,dataScope:args.dataScope});break;
          case 'teach':result=await classroom.track(classroom.teach(scope,args.lessonId,args,controller.signal));break;
          case 'execute':result=await classroom.track(classroom.execute(scope,args.lessonId,args,controller.signal));break;
          default:fail('CLASSROOM_ACTION_UNKNOWN');
        }
        res.setHeader('Content-Type','application/json; charset=utf-8');res.end(JSON.stringify(result));return;
      }
      switch(args.action) {
        case 'info':await service.windowsRuntime?.initialize(scope);result=workspace.info(scope);break;
        case 'windows-runtimes':result=await service.windowsRuntime.discover();break;
        case 'windows-runtime-select':result=await service.windowsRuntime.select(scope,args,{actor:'user',identity:'authenticated-host-operator',source:'AUTHENTICATED_BROWSER'});break;
        case 'connect':result=await workspace.connect(scope,args);break;
        case 'disconnect':result=await workspace.disconnect(scope,args.source);break;
        case 'list':result=await workspace.list(scope,args.source,args.path,args.offset);break;
        case 'read':result=await workspace.read(scope,args.source,args.path);if(/\.(csv|tsv|txt)$/i.test(args.path)){currentTables.set(JSON.stringify([session,scope.root]),{source:args.source,path:args.path});if(currentTables.size>1000)currentTables.delete(currentTables.keys().next().value);}break;
        case 'terminal-open':result=await workspace.open(scope,args);break;
        case 'terminal-poll':result=await workspace.poll(scope,args.id,args.cursor);break;
        case 'terminal-input':result=await workspace.input(scope,args.id,args.base64);break;
        case 'terminal-resize':result=await workspace.resize(scope,args.id,args.cols,args.rows);break;
        case 'terminal-close':result=await workspace.closeTerminal(scope,args.id);break;
        default:fail('WORKSPACE_ACTION_UNKNOWN');
      }
      res.setHeader('Content-Type','application/json; charset=utf-8');res.end(JSON.stringify(result));
    } catch(error) {
      const message=String(error.code??error.message).slice(0,200),status=/CSRF|ORIGIN/.test(message)?403:400;
      res.writeHead(status,{'Content-Type':'application/json; charset=utf-8'}).end(JSON.stringify({error:message}));
    }
  };
}
