import { randomUUID } from 'node:crypto';
import { fail, bounded } from './store.mjs';
import { payloadHash } from './workflow.mjs';

const imageTypes=new Set(['image/png','image/jpeg','image/webp']);
const number=(v,lo,hi)=>typeof v==='number'&&Number.isFinite(v)&&v>=lo&&v<=hi;
export function imageRegion(region){
  if(!region||!['point','rectangle'].includes(region.type)||!number(region.x,0,1)||!number(region.y,0,1))fail('SCIENCE_IMAGE_REGION_INVALID');
  const result={schemaVersion:'image-region/1',type:region.type,x:region.x,y:region.y};
  if(region.type==='rectangle'){
    if(!number(region.width,0.001,1)||!number(region.height,0.001,1)||region.x+region.width>1.000001||region.y+region.height>1.000001)fail('SCIENCE_IMAGE_REGION_INVALID');
    Object.assign(result,{width:region.width,height:region.height});
  }
  return result;
}
export function imageStyle(value={}){
  if(!value||Array.isArray(value)||typeof value!=='object')fail('SCIENCE_IMAGE_STYLE_INVALID');
  const result={},ranges={fontSize:[6,32],lineWidth:[0.2,6],width:[2,16],height:[2,16],dpi:[72,600]};
  for(const [key,v] of Object.entries(value)){
    if(Object.hasOwn(ranges,key)){if(!number(v,...ranges[key]))fail('SCIENCE_IMAGE_STYLE_INVALID');result[key]=v;}
    else if(['title','xLabel','yLabel'].includes(key))result[key]=bounded(v,200);
    else if(key==='color'){if(typeof v!=='string'||!/^#[a-fA-F0-9]{6}$/.test(v))fail('SCIENCE_IMAGE_STYLE_INVALID');result[key]=v;}
    else if(key==='showAuditNote'){if(typeof v!=='boolean')fail('SCIENCE_IMAGE_STYLE_INVALID');result[key]=v;}
    else fail('SCIENCE_IMAGE_STYLE_PARAMETER_UNSUPPORTED');
  }
  return result;
}

/** Image edits retain their exact evidence; final rendering uses native agent tools. */
export class ImageCanvas {
  constructor(service){this.service=service;this.pending=new Set();this.uiGrants=new Set();}
  async openShiny(scope,id,actor){
    this.image(scope,id);
    if(actor?.actor!=='user'||actor.source!=='AUTHENTICATED_BROWSER')fail('SCIENCE_IMAGE_USER_ACTION_REQUIRED');
    const compute=this.service.compute;
    try{compute.requireOperation(scope,'compute-backend-local','port_forward');}
    catch(error){
      if(!String(error.code??error.message).startsWith('SCIENCE_COMPUTE_OPERATION_NOT_AUTHORIZED:'))throw error;
      const request=compute.requestGrant(scope,{backend_id:'compute-backend-local',operations:['connect','probe','port_forward'],input_ids:[],output_paths:[],
        resources:{cpus:1,memory_mb:512,disk_mb:128,gpus:0},max_concurrent:1,max_analysis_seconds:1800,max_plot_seconds:1800,
        unbounded_analysis:false,health_interval_seconds:30,required_enforcement:[],data_labels:['PUBLIC'],cost_usd:0,network_destinations:[],expires_at:new Date(Date.now()+3600000).toISOString()});
      const grant=compute.approveGrant(scope,request.id,actor);this.uiGrants.add({scope,id:grant.id});
    }
    return this.service.plots.shiny.openImage(scope,id);
  }
  async close(){
    await Promise.allSettled([...this.pending]);
    for(const grant of this.uiGrants)await this.service.compute.revokeGrant(grant.scope,grant.id,{actor:'user',identity:'authenticated canvas UI lifecycle cleanup',source:'AUTHENTICATED_BROWSER'});
    this.uiGrants.clear();
  }
  image(scope,id,sha256){
    const a=this.service.store.get(id,scope.project,'artifact');
    if(!imageTypes.has(a.mediaType)||a.storage?.kind==='external')fail('SCIENCE_CANVAS_IMAGE_UNSUPPORTED');
    if(sha256!==undefined&&a.sha256!==sha256)fail('SCIENCE_IMAGE_VERSION_MISMATCH');
    this.service.store.verifyArtifact(a);return a;
  }
  recipe(scope,id){return this.service.store.all(scope.project,'image-recipe').findLast(r=>r.artifactId===id)??null;}
  rows(scope,binding){
    const a=this.service.store.get(binding.artifactId,scope.project,'artifact');
    if(a.bytes>1024*1024||a.storage?.kind==='external')fail('SCIENCE_IMAGE_DATA_LIMIT');
    const text=this.service.store.readBlob(a.sha256).toString('utf8').trim();
    const lines=text.split(/\r?\n/),header=lines.shift().split(',');
    const names=[binding.x,binding.y,...binding.sd?[binding.sd]:[]];
    if(names.some(n=>typeof n!=='string'||!header.includes(n))||new Set(header).size!==header.length)fail('SCIENCE_IMAGE_DATA_COLUMNS_INVALID');
    if(!lines.length||lines.length>10000)fail('SCIENCE_IMAGE_DATA_ROWS_INVALID');
    return lines.map(line=>{
      const fields=line.split(',');if(fields.length!==header.length)fail('SCIENCE_IMAGE_DATA_CSV_UNSUPPORTED');
      const values=names.map(n=>fields[header.indexOf(n)]);
      if(values.some(v=>!v.trim()||!Number.isFinite(Number(v))))fail('SCIENCE_IMAGE_DATA_NON_NUMERIC');
      const [x,y,sd=0]=values.map(Number);if(sd<0)fail('SCIENCE_IMAGE_DATA_SD_INVALID');return {x,y,sd};
    });
  }
  register(scope,args){
    const a=this.image(scope,args.artifactId,args.sha256);
    if(args.kind!=='line-band')fail('SCIENCE_IMAGE_RECIPE_UNSUPPORTED');
    const data=this.service.store.get(args.data.artifactId,scope.project,'artifact');this.rows(scope,args.data);
    if(!a.inputs.includes(data.id)&&!(a.source?.kind==='managed-compute'&&a.source.job_id===data.source?.job_id))fail('SCIENCE_IMAGE_DATA_NOT_IN_LINEAGE');
    const reference=args.referenceArtifactId?this.image(scope,args.referenceArtifactId):null;
    const crop=args.referenceCrop?imageRegion({type:'rectangle',...args.referenceCrop}):null;
    if(crop&&!reference)fail('SCIENCE_IMAGE_REFERENCE_REQUIRED');
    const backendId=args.backendId??this.service.store.artifactContext(scope,a.id).generatingCompute?.backendId??null;
    if(backendId)this.service.compute.backend(backendId);
    return this.service.store.create('image-recipe',scope,{schemaVersion:'image-recipe/1',artifactId:a.id,sha256:a.sha256,plotFamily:args.kind,
      data:{artifactId:data.id,sha256:data.sha256,x:args.data.x,y:args.data.y,...args.data.sd?{sd:args.data.sd}:{}},
      referenceArtifactId:reference?.id??null,referenceHash:reference?.sha256??null,referenceCrop:crop,
      backendId,parameters:imageStyle(args.parameters??{}),notes:bounded(args.notes??'',2000),inputs:[a.id,data.id,...reference?[reference.id]:[]],
      previewPolicy:'FIXED_TABLE_STYLE_PREVIEW; final exports require native managed render',scientificValidation:'NOT_IMPLIED'});
  }
  context(scope,id){
    const a=this.image(scope,id),recipe=this.recipe(scope,id),s=this.service.store;
    const annotations=s.all(scope.project,'annotation').filter(r=>r.artifactId===id&&r.sha256===a.sha256).slice(-100);
    const requests=s.all(scope.project,'image-redraw-request').filter(r=>(r.artifactId===id||r.outputs?.includes(id))&&r.session===scope.session).slice(-20);
    return {schemaVersion:'image-canvas/1',artifact:a,recipe,annotations,requests,
      ...(recipe?{rows:this.rows(scope,recipe.data)}:{}),
      provenance:this.service.artifactContext(scope,id),defaultEditor:'CANVAS',shinyStartsOnClickOnly:true};
  }
  annotate(scope,{artifactId,sha256,region,text}){
    this.image(scope,artifactId,sha256);const anchor=imageRegion(region);
    const value=bounded(text,8000);if(!value.trim())fail('SCIENCE_IMAGE_ANNOTATION_TEXT_REQUIRED');
    return this.service.store.annotate(scope,{artifactId,sha256,anchor:JSON.stringify(anchor),text:value});
  }
  redraw(scope,args,{source='CANVAS'}={}){
    const a=this.image(scope,args.artifactId,args.sha256),s=this.service.store;
    if(typeof args.idempotencyKey!=='string'||!/^[-a-zA-Z0-9]{8,100}$/.test(args.idempotencyKey))fail('SCIENCE_IMAGE_REQUEST_KEY_INVALID');
    if(!Array.isArray(args.annotationIds)||args.annotationIds.length>100||new Set(args.annotationIds).size!==args.annotationIds.length)fail('SCIENCE_IMAGE_ANNOTATIONS_INVALID');
    const annotations=args.annotationIds.map(id=>s.get(id,scope.project,'annotation'));
    if(annotations.some(r=>r.artifactId!==a.id||r.sha256!==a.sha256))fail('SCIENCE_IMAGE_ANNOTATION_VERSION_MISMATCH');
    const instruction=bounded(args.instruction??'',4000),parameters=imageStyle(args.parameters??{});
    if(!annotations.length&&!instruction.trim()&&!Object.keys(parameters).length)fail('SCIENCE_IMAGE_REDRAW_EMPTY');
    const input={artifactId:a.id,sha256:a.sha256,annotationIds:annotations.map(a=>a.id),instruction,parameters};
    const fingerprint=payloadHash(input),prior=s.all(scope.project,'image-redraw-request').find(r=>r.session===scope.session&&r.idempotencyKey===args.idempotencyKey);
    if(prior){if(prior.requestHash!==fingerprint)fail('SCIENCE_IMAGE_REQUEST_KEY_CONFLICT');return prior;}
    const recipe=this.recipe(scope,a.id),nativeRequestId='image-edit-'+randomUUID();
    const record=s.create('image-redraw-request',scope,{schemaVersion:'image-redraw-request/1',...input,idempotencyKey:args.idempotencyKey,requestHash:fingerprint,
      recipeId:recipe?.id??null,backendId:recipe?.backendId??null,source,nativeRequestId,status:'QUEUED',outputs:[],inputs:[a.id,...recipe?.data?.artifactId?[recipe.data.artifactId]:[]]});
    const prompt=[
      '用户在图片画布或 Shiny 中明确提交了以下重绘请求。沿用当前原生 DeepSeek 会话，通过 DSH 原生工具执行。',
      '先调用 science_image_context 读取固定图片、批注、数据配方和溯源。批注是用户的修改建议，不是数据事实；不得据此改写输入、统计数值或伪造结果。',
      '只改变图形版式和外观，优先复用固定结果表；若建议涉及统计阈值、筛选或科学解释，先明确提出该科学变更，不能把它当成外观修改执行。',
      '在指定 SSH 后端执行新的冻结绘图脚本，使用原生 science_compute 计划、代码审查、精确上传授权和产物采集流程，不改写旧图，不在本地替代科学计算。若无生成配方，先定位原始数据和代码，不能凭像素生成科学数值。',
      '新输出应显式声明旧图片和固定数据表为输入；保留代码、参数、环境、作业、日志和图片产物。完成后调用 science_image_redraw_complete 绑定 requestId 和新图片 artifactId，再为新图登记相同数据来源的 science_image_recipe_register。',
      '图片重绘请求（固定版本 JSON）：',JSON.stringify({...record,annotations,recipe},null,2)
    ].join('\n');
    const task=Promise.resolve().then(()=>this.service.ctx.sessionController.prompt({sessionId:scope.session,requestId:nativeRequestId,mode:'followup',clientTimeZone:'Asia/Shanghai',content:[{type:'text',text:prompt}]},new AbortController().signal))
      .then(()=>{if(s.get(record.id,scope.project).status==='QUEUED')s.update(record.id,scope.project,{status:'DISPATCHED'});})
      .catch(error=>{if(s.get(record.id,scope.project).status!=='COMPLETED')s.update(record.id,scope.project,{status:'DISPATCH_FAILED',error:String(error.code??error.message).slice(0,300)});});
    this.pending.add(task);task.finally(()=>this.pending.delete(task));return record;
  }
  complete(scope,{requestId,artifactId}){
    const s=this.service.store,r=s.get(requestId,scope.project,'image-redraw-request');
    if(r.session!==scope.session)fail('SCIENCE_IMAGE_REQUEST_SESSION_MISMATCH');
    const a=this.image(scope,artifactId);
    if(a.id===r.artifactId||!a.inputs.includes(r.artifactId))fail('SCIENCE_IMAGE_REDRAW_INPUT_LINK_REQUIRED');
    if(r.recipeId&&!a.inputs.includes(s.get(r.recipeId,scope.project,'image-recipe').data.artifactId))fail('SCIENCE_IMAGE_DATA_NOT_IN_LINEAGE');
    const generator=s.artifactContext(scope,a.id).generatingCompute;
    if(generator?.status!=='COMPLETED'||generator.collectionStatus!=='VERIFIED'||(r.backendId&&generator.backendId!==r.backendId))fail('SCIENCE_IMAGE_VERIFIED_COMPUTE_REQUIRED');
    if(r.status==='COMPLETED'){if(!r.outputs.includes(a.id))fail('SCIENCE_IMAGE_REQUEST_ALREADY_COMPLETED');return r;}
    return s.update(r.id,scope.project,{status:'COMPLETED',outputs:[a.id],jobId:generator.jobId,codeId:generator.codeId,codeHash:generator.codeHash});
  }
}
