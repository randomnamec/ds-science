// Owned browser fixture. Local host metrics are real; pipeline/SSH events are synthetic.
// Run this file, then inspect its printed URL with gstack /browse.
import { createServer } from 'node:http';
import { mkdtempSync,mkdirSync,writeFileSync,rmSync,realpathSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
import { payloadHash } from '../../packages/dsh-science-workbench/src/workflow.mjs';
import { ComputeMonitor } from '../../packages/dsh-science-workbench/src/compute/monitor.mjs';
import { rpcJSON } from '../../packages/dsh-science-workbench/src/compute/transport.mjs';
import { workspaceHandler } from '../../packages/dsh-science-workbench/src/workspace/http.mjs';
const root=realpathSync(mkdtempSync(join(tmpdir(),'science-monitor-browser-'))),scope={root,project:'fixture',session:'fixture'};
const save=(path,value)=>writeFileSync(path,typeof value==='string'?value:JSON.stringify(value));
const registry=join(root,'.science/monitor/runs');mkdirSync(registry,{recursive:true});
const pipelines=['rnaseq','atacseq','chipseq','scrnaseq','sarek'];
const processes={rnaseq:['STAR_ALIGN','SALMON_QUANT'],atacseq:['BOWTIE2_ALIGN','MACS2_CALLPEAK'],chipseq:['BWA_MEM','MACS2_CALLPEAK'],scrnaseq:['STARSOLO','CELLBENDER'],sarek:['BWAMEM','HAPLOTYPECALLER']};
let mode='running';
function populate(){
  pipelines.forEach((pipeline,i)=>{
    const run=join(root,pipeline),attempt=join(run,'attempts/fixture');mkdirSync(attempt,{recursive:true});
    save(join(run,'plan.json'),{format:'science-nfcore-plan/1',pipeline:'nf-core/'+pipeline,requestedRevision:'browser-fixture'});
    save(join(run,'current.json'),{attempt:'attempts/fixture',runName:'science_synthetic_'+pipeline});
    save(join(run,'params.json'),{aligner:'star_salmon'});
    save(join(attempt,'result.json'),{state:mode==='complete'?'EXECUTION_COMPLETED_OUTPUTS_PRESENT':mode==='failed'?'EXECUTION_FAILED':'RUNNING',started:new Date(Date.now()-i*60000).toISOString()});
    const [done,active]=processes[pipeline];
    save(join(attempt,'trace.tsv'),'name\tstatus\tattempt\nNFCORE:CAT_FASTQ (fixture)\tCACHED\t1\nNFCORE:FASTQC (fixture)\tCOMPLETED\t1\nNFCORE:TRIMGALORE (fixture)\tCOMPLETED\t1\nNFCORE:'+done+' (fixture)\tCOMPLETED\t1\n'+(mode==='complete'?'NFCORE:'+active+' (fixture)\tCOMPLETED\t1\nNFCORE:MULTIQC\tCOMPLETED\t1\n':mode==='failed'?'NFCORE:'+active+' (fixture)\tFAILED\t1\n':''));
    save(join(attempt,'nextflow.log'),mode==='running'?'[ab/123456] Submitted process > NFCORE:'+active+' (fixture)\n':'');
    const work=join(run,'work/ab/1234567890abcdef');mkdirSync(work,{recursive:true});
    save(join(work,'.command.sh'),'#!/bin/bash\nset -euo pipefail\n\nsalmon quant \\\n    --index reference/salmon \\\n    --libType A \\\n    --mates1 sample_R1.fastq.gz \\\n    --mates2 sample_R2.fastq.gz \\\n    --threads 8 \\\n    --validateMappings \\\n    --output sample_quant\n');
    save(join(registry,String(i).repeat(24)+'.json'),{format:'science-run-monitor/1',source:'local',runDirectory:run,registeredAt:Date.now()-i*60000});
  });
  save(join(registry,'f'.repeat(24)+'.json'),{format:'science-run-monitor/1',source:'ssh',alias:'fixture-server',remoteProject:'/synthetic-project',runDirectory:'run',registeredAt:0});
}
populate();
const python='import pandas as pd\nimport numpy as np\n\ncounts = pd.read_csv("counts.tsv", sep="\\t", index_col=0)\nlog_counts = np.log2(counts + 1)\n\n# 为每个基因计算平均表达量\nsummary = pd.DataFrame({\n    "mean_expression": counts.mean(axis=1),\n    "variance": log_counts.var(axis=1),\n})\nsummary.to_csv("gene_summary.csv")\nprint("<script>这是代码中的原样文本</script>")\n';
const r='counts <- read.delim("counts.tsv", row.names = 1)\nlog_counts <- log2(counts + 1)\nsummary <- data.frame(mean_expression = rowMeans(counts))\nwrite.csv(summary, "gene_summary.csv")\n';
const plans=new Map([['python',python],['r',r]].map(([language,code])=>{
  const spec={project:scope.project,session:scope.session,language,code,code_hash:createHash('sha256').update(code).digest('hex')};
  return [language,{spec,spec_hash:payloadHash(spec)}];
}));
const service={config:{},scope:()=>scope,store:{all:(_project,kind)=>kind==='compute-job'&&mode==='running'?[...plans].map(([id,plan])=>({id:'fixture-'+id,session:scope.session,backend_id:'local',plan_id:id,plan_hash:plan.spec_hash,status:'RUNNING',last_observed:new Date().toISOString()})):[],get:id=>plans.get(id)},compute:{backend:()=>({type:'local'})}};
const monitor=new ComputeMonitor(service,{remoteAllowed(){}},{rpc:async(executable,args,request,options)=>{
  if(executable.endsWith('ssh'))return {metrics:{scope:'HOST',cpuPercent:68.4,memoryUsed:34*1024**3,memoryTotal:64*1024**3,diskUsed:420*1024**3,diskTotal:1024**4,diskPath:'/synthetic-project',sampledAt:Date.now()},runs:[]};
  return rpcJSON(executable,args,request,options);
}});
const handler=workspaceHandler({connection:{authorizeIndex:()=>true},sessions:{get:()=>true}},service,{monitor},new Map());
const server=createServer((req,res)=>{
  if(req.url.startsWith('/__fixture')){mode=new URL(req.url,'http://localhost').searchParams.get('mode')??'running';populate();monitor.cache.clear();res.end('SYNTHETIC FIXTURE '+mode);return;}
  if(mode==='offline'&&req.url.includes('monitor-state')){res.writeHead(503).end();return;}
  if(req.url==='/'){res.writeHead(302,{Location:'/science/workspace/monitor?session=fixture'}).end();return;}
  handler(req,res);
});
server.listen(0,'127.0.0.1',()=>console.log('SYNTHETIC_BROWSER_FIXTURE=http://127.0.0.1:'+server.address().port));
const close=()=>{monitor.close();server.close();rmSync(root,{recursive:true,force:true});};
process.on('SIGINT',()=>{close();process.exit(0);});process.on('SIGTERM',()=>{close();process.exit(0);});
