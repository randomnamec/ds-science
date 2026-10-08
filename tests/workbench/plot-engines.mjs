import {spawn} from 'node:child_process';
import {mkdirSync,writeFileSync,readFileSync,existsSync} from 'node:fs';
import {resolve,join} from 'node:path';
import assert from 'node:assert/strict';
import {plotTypes,parameterSchema,defaults,validateParameters} from '../../packages/dsh-science-workbench/src/plot-parameters.mjs';
import {plotData} from './plot-fixtures.mjs';
const audit=resolve(process.env.SCIENCE_PLOT_AUDIT??'audit/upgrade-0.10.0-dev.1/engines');mkdirSync(audit,{recursive:true});
const python=process.env.SCIENCE_PYTHON??'/home/crafy/miniforge3/bin/python3',r=process.env.SCIENCE_R??'/usr/bin/Rscript';
const records=[];const featuresWithoutLast=data=>data.background.slice(0,-1);
async function run(language,type,data,parameters,label=type,fixedResults){
 const dir=join(audit,language,label);mkdirSync(dir,{recursive:true});writeFileSync(join(dir,'input.json'),JSON.stringify(data));writeFileSync(join(dir,'request.json'),JSON.stringify({input:join(dir,'input.json'),directory:dir,type,parameters,...fixedResults?{fixedResults}:{}}));
 const code=resolve(`packages/dsh-science-workbench/renderers/${language==='r'?'r/recipe.R':'python/recipe.py'}`);const argv=language==='r'?['--vanilla',code,join(dir,'request.json')]:['-B',code,join(dir,'request.json')];
 const child=spawn(language==='r'?r:python,argv,{env:{...process.env,MPLBACKEND:'Agg',OPENBLAS_NUM_THREADS:'1',OMP_NUM_THREADS:'1',PYTHONDONTWRITEBYTECODE:'1'},stdio:['ignore','pipe','pipe']});let stdout='',stderr='';child.stdout.on('data',b=>stdout+=b);child.stderr.on('data',b=>stderr+=b);const timer=setTimeout(()=>child.kill('SIGKILL'),120000);const exit=await new Promise(a=>child.on('exit',a));clearTimeout(timer);writeFileSync(join(dir,'execution.log'),stdout+'\n'+stderr);assert.equal(exit,0,language+' '+label+': '+stderr.slice(-3000));const result=JSON.parse(readFileSync(join(dir,'results.json')));const image=readFileSync(join(dir,'figure.'+parameters.format));assert.ok(image.length>1000);
 if(parameters.format==='png')assert.equal(image.subarray(0,8).toString('hex'),'89504e470d0a1a0a');
 if(parameters.format==='pdf')assert.equal(image.subarray(0,4).toString(),'%PDF');
 if(parameters.format==='svg')assert.ok(image.toString().includes('<svg'));
 if(parameters.format==='tiff')assert.ok(['49492a00','4d4d002a'].includes(image.subarray(0,4).toString('hex')));
 records.push({language,type,label,status:'PASS',result:join(dir,'results.json'),figure:join(dir,'figure.'+parameters.format),command:[language==='r'?r:python,...argv]});console.log(language+' '+label+' PASS');return {result,dir,image};
}
try{
 for(const language of (process.env.SCIENCE_TEST_LANGUAGE?[process.env.SCIENCE_TEST_LANGUAGE]:['python','r'])){
  const data=plotData();
  for(const type of plotTypes){const schema=parameterSchema(type,data),p=validateParameters(schema,defaults(schema),data);const first=await run(language,type,data,p);
   if(type==='enrichment_dot')assert.ok(Math.abs(first.result.sets.find(s=>s.name==='A').p-2/7)<1e-10);
   if(type==='gsea'){assert.ok(Math.abs(first.result.sets.find(s=>s.name==='A').ES-1)<1e-10);const next=await run(language,type,data,{...p,direction:'ascending'},'gsea-recompute');assert.ok(next.result.sets.find(s=>s.name==='A').ES<0);}
   if(type==='enrichment_dot'){const next=await run(language,type,data,{...p,background:featuresWithoutLast(data)},'ora-background-recompute');assert.notEqual(next.result.sets.find(s=>s.name==='A').p,first.result.sets.find(s=>s.name==='A').p);}
   if(type==='umap'){const style=await run(language,type,data,{...p,palette:'magma'},'umap-style',join(first.dir,'results.json'));assert.deepEqual(style.result.embedding,first.result.embedding);assert.notDeepEqual(style.image,first.image);const next=await run(language,type,data,{...p,neighbors:5},'umap-neighbors-recompute');assert.notDeepEqual(next.result.embedding,first.result.embedding);}
   if(type==='pca'){const style=await run(language,type,data,{...p,title:'Changed title',pcX:2,pcY:1},'pca-style',join(first.dir,'results.json'));assert.deepEqual(style.result,first.result);assert.notDeepEqual(style.image,first.image);const next=await run(language,type,data,{...p,scale:false},'pca-recompute');assert.notDeepEqual(next.result.variance,first.result.variance);}
  }
  const small={...data,features:['g1','g2'],samples:['a','b','c'],groups:['A','A','A'],matrix:[[1,1],[2,0],[3,-1]]};const p=defaults(parameterSchema('pca',small));const check=await run(language,'pca',small,{...p,scale:false},'pca-benchmark');assert.ok(Math.abs(check.result.variance[0]-1)<1e-10);assert.ok(Math.abs(Math.abs(check.result.scores[0][0])-Math.sqrt(2))<1e-8);
  const uncentered=await run(language,'pca',small,{...p,center:false,scale:true},'pca-unit-scaling-without-centering');
  for(let i=0;i<3;i++)for(let j=0;j<3;j++){const gram=uncentered.result.scores[i].reduce((sum,v,k)=>sum+v*uncentered.result.scores[j][k],0),expected=small.matrix[i].reduce((sum,v,k)=>sum+v*small.matrix[j][k],0);assert.ok(Math.abs(gram-expected)<1e-8,'sample SD is one: uncentered score Gram must preserve X X^T');}
  const roc={...data,rows:[{group:'A',time:1,event:1,label:0,score:.1},{group:'A',time:2,event:0,label:0,score:.4},{group:'A',time:3,event:1,label:1,score:.35},{group:'A',time:4,event:1,label:1,score:.8}]};const rocP=defaults(parameterSchema('roc',roc));const checkROC=await run(language,'roc',roc,rocP,'roc-benchmark');assert.ok(Math.abs(checkROC.result.AUC-.75)<1e-10);
  const kmP=defaults(parameterSchema('km',roc));const checkKM=await run(language,'km',roc,kmP,'km-benchmark');assert.ok(Math.abs(checkKM.result.strata[0].curve[1].survival-.75)<1e-10);
  for(const format of ['pdf','svg','tiff'])await run(language,'scatter',data,{...defaults(parameterSchema('scatter',data)),format},'export-'+format);
 }
 if(!process.env.SCIENCE_TEST_LANGUAGE){const py=JSON.parse(readFileSync(join(audit,'python/forest/results.json'))),r=JSON.parse(readFileSync(join(audit,'r/forest/results.json')));assert.equal(py.events,r.events);assert.equal(py.n,r.n);py.HR.forEach((v,i)=>assert.ok(Math.abs(v-[r.HR].flat()[i])<1e-5));}
 writeFileSync(join(audit,'results.json'),JSON.stringify({status:'PASS',scope:'LIVE_NATIVE_R_AND_PYTHON_CONTROLLED_DATA; NOT_EXTERNAL_MODEL; NOT_EXPERIMENTAL_VALIDATION',records},null,2));
}catch(error){writeFileSync(join(audit,'failure.json'),JSON.stringify({records,error:error.stack},null,2));throw error;}
