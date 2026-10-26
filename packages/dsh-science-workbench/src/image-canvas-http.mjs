import { randomBytes } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { fail } from './store.mjs';
import { validateCSRF } from './workspace/http.mjs';

const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const send=(res,status,value)=>{res.writeHead(status,{'Content-Type':'application/json; charset=utf-8'});res.end(JSON.stringify(value));};
export function imageCanvasPage(session,artifact,nonce){
  return `<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>图片画布</title><link rel="stylesheet" href="/science/canvas/style.css"><body data-session="${esc(session)}" data-artifact="${esc(artifact)}"><header><div><h1>图片画布</h1><p id="identity"></p></div><div class="actions"><button id="shiny">Shiny 实时修图</button><a id="download">下载原图</a><a id="provenance" target="_blank" rel="noopener">查看溯源</a></div></header><p id="status" role="status">正在读取固定图片版本…</p><div class="layout"><main><div class="toolbar"><label>缩放 <input id="zoom" type="range" min="50" max="250" value="100"><output id="zoom-value">100%</output></label><select id="mode" aria-label="批注方式"><option value="rectangle">框选批注</option><option value="point">点选批注</option></select><button id="reset-region">清除选区</button><label><input id="compare" type="checkbox">与参考图并排</label></div><div id="comparison"><section><h2>当前图片</h2><div class="viewport"><div id="surface"><img id="image" draggable="false" alt="当前固定图片"><svg id="overlay" viewBox="0 0 1 1" preserveAspectRatio="none" aria-label="图片批注画布" tabindex="0"></svg></div></div></section><section id="reference-pane" hidden><h2>参考原图（仅显示，不从像素推断数值）</h2><canvas id="reference" aria-label="论文参考图"></canvas><p id="reference-note"></p></section></div></main><aside><h2>图片批注</h2><p>在图片上框选或点选位置，填写修改建议。批注保留在当前图片版本。</p><textarea id="annotation" rows="3" placeholder="例如：将参数说明移到图外，避免遮挡纵轴刻度。"></textarea><button id="save">保存位置批注</button><ol id="annotations"></ol><h2>根据批注重新绘制</h2><textarea id="instruction" rows="3" placeholder="补充布局或配色要求；统计变更需明确说明。"></textarea><button id="redraw">提交给 DeepSeek 重新绘制</button><p>生成新代码和新图片，沿用原生运行链与 SSH 后端。旧图及固定结果表保留。</p><div id="requests"></div></aside></div><dialog id="shiny-dialog"><header><h2>Shiny 实时修图</h2><button id="close-shiny">返回画布</button></header><p id="shiny-status"></p><iframe id="shiny-frame" title="当前图片的 Shiny 交互界面" hidden></iframe></dialog><script type="module" nonce="${nonce}" src="/science/canvas/client.js"></script></body></html>`;
}

export function imageCanvasHandler(ctx,service){
  const tokens=new Map();
  return async(req,res)=>{
    try{
      if(!ctx.connection.authorizeIndex(req,res))return;
      if(ctx.connection.requestRejection?.(req)!==undefined)fail('SCIENCE_ORIGIN_DENIED');
      res.setHeader('Cache-Control','no-store');res.setHeader('X-Content-Type-Options','nosniff');res.setHeader('Referrer-Policy','same-origin');
      const url=new URL(req.url,'http://localhost'),path=url.pathname.slice('/science/canvas'.length);
      const asset={'/client.js':['./workspace/image-canvas.js','text/javascript; charset=utf-8'],'/style.css':['./workspace/image-canvas.css','text/css; charset=utf-8']}[path];
      if(asset){if(req.method!=='GET'){send(res,405,{error:'SCIENCE_METHOD_INVALID'});return;}res.setHeader('Content-Type',asset[1]);res.end(readFileSync(new URL(asset[0],import.meta.url)));return;}
      const session=url.searchParams.get('session'),id=url.searchParams.get('artifact');if(!session||!id)fail('SCIENCE_IMAGE_SESSION_ARTIFACT_REQUIRED');
      if(!ctx.sessions.get(session))await ctx.sessionController.resolveAgent(session);
      const scope=service.scope(session),a=service.images.image(scope,id),key=JSON.stringify([session,id]);
      if(req.method==='GET'&&path==='/image'){
        res.setHeader('Content-Type',a.mediaType);res.setHeader('Content-Disposition','inline');res.end(service.store.readBlob(a.sha256));return;
      }
      if(req.method==='GET'&&path==='/context'){
        let token=tokens.get(key);if(!token||Date.now()-token.created>=3600000){token={value:randomBytes(24).toString('hex'),created:Date.now()};tokens.set(key,token);if(tokens.size>1000)tokens.delete(tokens.keys().next().value);}
        send(res,200,{...service.images.context(scope,id),csrf:token.value});return;
      }
      if(req.method==='POST'&&path==='/action'){
        const chunks=[];let size=0;for await(const chunk of req){size+=chunk.length;if(size>64000)fail('SCIENCE_IMAGE_REQUEST_LIMIT');chunks.push(chunk);}
        const args=JSON.parse(Buffer.concat(chunks).toString('utf8'));validateCSRF(req,args.csrf,tokens.get(key),ctx.connection);
        if(args.artifactId!==id||args.sha256!==a.sha256)fail('SCIENCE_IMAGE_VERSION_MISMATCH');service.images.image(scope,id,args.sha256);
        let value;
        if(args.action==='annotate')value=service.images.annotate(scope,args);
        else if(args.action==='redraw')value=service.images.redraw(scope,args);
        else if(args.action==='shiny')value=await service.images.openShiny(scope,id,{actor:'user',identity:'authenticated canvas Shiny button',source:'AUTHENTICATED_BROWSER'});
        else fail('SCIENCE_IMAGE_ACTION_INVALID');
        send(res,args.action==='redraw'?202:200,value);return;
      }
      if(req.method==='GET'&&(path===''||path==='/')){
        const nonce=randomBytes(18).toString('base64');
        res.setHeader('Content-Security-Policy',`default-src 'none'; script-src 'nonce-${nonce}'; style-src 'self'; connect-src 'self'; img-src 'self' blob:; frame-src 'self'; frame-ancestors 'self'; base-uri 'none'; form-action 'self'`);
        res.setHeader('Content-Type','text/html; charset=utf-8');res.end(imageCanvasPage(session,id,nonce));return;
      }
      send(res,405,{error:'SCIENCE_IMAGE_ROUTE_OR_METHOD_INVALID'});
    }catch(error){const code=String(error.code??error.message??'SCIENCE_IMAGE_FAILED');send(res,/NOT_FOUND/.test(code)?404:/CSRF|ORIGIN/.test(code)?403:/STALE|MISMATCH|CONFLICT|ALREADY/.test(code)?409:400,{error:code.slice(0,300)});}
  };
}
