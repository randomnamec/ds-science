// Actual Docker invocation through native DSH. Intentionally invalid params must stop before a scientific pipeline starts.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,mkdirSync,cpSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {setTimeout as pause} from 'node:timers/promises';
const layout=JSON.parse(readFileSync('.science-workbench-test.json'));
const readiness=JSON.parse(readFileSync('audit/nfcore-docker/docker-readiness.json'));
const build=JSON.parse(readFileSync('audit/nfcore-docker/image-build-final.json'));
const project=join(layout.area,'project','docker-native-'+Date.now());mkdirSync(project,{recursive:true});
const audit=resolve('audit/nfcore-docker');const checks=[];
const check=(name,ok)=>{assert.ok(ok,name);checks.push({name,status:'PASS'});};
const request=async value=>{const r=await fetch(`http://127.0.0.1:${layout.port}/science-test`,{method:'POST',headers:{'x-science-test':'owned-isolated-fixture'},body:JSON.stringify(value)});const data=await r.json();if(!r.ok)throw Error(JSON.stringify(data));return data;};
const call=async(session,name,args={})=>{const r=await request({op:'call',session,name,args});if(r.isError)throw Error(JSON.stringify(r));return JSON.parse(r.content.filter(x=>x.type==='text').map(x=>x.text).join('\n')).data;};
let session;
try{
 cpSync('audit/nfcore/rnaseq-inspection',join(project,'inspection'),{recursive:true});
 writeFileSync(join(project,'synthetic.txt'),'SYNTHETIC CONTRACT INPUT. NOT FASTQ.\n');
 writeFileSync(join(project,'samples.csv'),'sample,fastq_1,fastq_2,strandedness\nfixture,synthetic.txt,,auto\n');
 writeFileSync(join(project,'params.json'),JSON.stringify({aligner:'INVALID_SCHEMA_CONTRACT_FIXTURE'}));
 const providers=(await request({op:'ready'})).providers;check('native host keeps real model providers disabled',providers.length===1&&providers[0].id==='science-fixture');
 session=(await request({op:'create',path:project})).sessionId;
 const loaded=await request({op:'call',session,name:'skill',args:{name:'science-nfcore'}});
 check('native skill exposes the Docker route',JSON.stringify(loaded).includes('docker build --execute'));
 const skill=(await request({op:'skills',session})).find(x=>x.name==='science-nfcore');
 const helper=join(skill.resourceBase.path,'scripts/nfcore.py');
 const inputs=[];for(const path of ['inspection/inspection.json','inspection/nextflow_schema.json','samples.csv','params.json'])inputs.push((await call(session,'science_artifact',{path})).id);
 const code=`import json,subprocess,sys,os\nfrom pathlib import Path\nhelper=${JSON.stringify(helper)}\nproject=str(Path.cwd())\nenv=dict(os.environ)\nenv.pop("DOCKER_CONTEXT",None)\nenv["DOCKER_HOST"]=${JSON.stringify(readiness.daemon.endpoint)}\nenv["PATH"]="/usr/local/bin:"+env.get("PATH","")\ndef container_call(args):\n    r=subprocess.run([sys.executable,helper,"docker","run","--project",project,"--",*args],env=env,capture_output=True,text=True,timeout=45)\n    try: value=json.loads(r.stdout)\n    except Exception: raise RuntimeError(r.stderr[-2000:]+r.stdout[-2000:])\n    return r.returncode,value\nrc,doctor=container_call(["doctor"])\nassert rc==0,doctor\nPath("container-doctor.json").write_text(json.dumps(doctor,indent=2))\nrc,prepared=container_call(["prepare","--inspection","inspection/inspection.json","--params","params.json","--samplesheet","samples.csv","--required-columns","sample,fastq_1,strandedness","--path-columns","fastq_1,fastq_2","--profile","docker","--run-dir","prepared-run","--expect","NOT_RUN.tsv"])\nassert rc==0,prepared\nPath("docker-prepare.json").write_text(json.dumps(prepared,indent=2))\nrc,failed=container_call(["launch","--run-dir","prepared-run","--expected-plan-sha256",prepared["planSha256"],"--execute"])\nassert rc==2,failed\nassert failed["state"]=="PARAMETER_VALIDATION_FAILED" and not failed["nextflowStarted"],failed\nPath("schema-rejection.json").write_text(json.dumps(failed,indent=2))\nprint("REAL_DOCKER_SCHEMA_GUARD_PASS")`;
 const started=await call(session,'science_run',{language:'python',label:'Actual Docker integration; invalid schema blocks pipeline',code,inputs,outputs:['container-doctor.json','docker-prepare.json','prepared-run/plan.json','schema-rejection.json'],timeoutMs:120000});
 let run;
 for(let i=0;i<500;i++){run=await call(session,'science_record',{id:started.id});if(!['QUEUED','RUNNING'].includes(run.status))break;await pause(200);}
 assert.equal(run.status,'COMPLETED',JSON.stringify({error:run.error,stderr:run.stderr,captureErrors:run.captureErrors}));
 check('native Python performs real Docker calls and captures four artifacts',run.outputs.length===4&&run.stdout.includes('REAL_DOCKER_SCHEMA_GUARD_PASS'));
 const plan=JSON.parse(readFileSync(join(project,'prepared-run/plan.json')));
 check('plan freezes the actually built image and native workspace',plan.dockerRuntime.imageId===build.image.id&&plan.dockerRuntime.project===project&&plan.revision==='a1fcdddd3b826fe46eb46f0479f2ff8a7815af05');
 const doctor=JSON.parse(readFileSync(join(project,'container-doctor.json')));
 check('Nextflow and nf-core versions are observed inside Docker',Object.values(doctor.tools).every(x=>x.status==='VERSION_OBSERVED'));
 const rejection=JSON.parse(readFileSync(join(project,'schema-rejection.json')));
 check('real nf-core validation blocks invalid params before Nextflow starts',rejection.state==='PARAMETER_VALIDATION_FAILED'&&rejection.nextflowStarted===false&&rejection.validation.exitCode!==0);
 const artifact=await call(session,'science_record',{id:run.outputs[2]});check('Docker plan remains linked to input artifacts and actual code',artifact.runId===run.id&&inputs.every(id=>artifact.inputs.includes(id)));
 writeFileSync(join(audit,'native-host.json'),JSON.stringify({status:'PASS',date:new Date().toISOString(),checks,session,project,runId:run.id,imageId:plan.dockerRuntime.imageId,skillHelper:helper,fullNfcorePipeline:'NOT_RUN',realSchemaValidation:'OBSERVED_INVALID_PARAMETERS_REJECTED',externalModel:'NOT_RUN'},null,2)+'\n');
 console.log(JSON.stringify({status:'PASS',checks:checks.length,fullNfcorePipeline:'NOT_RUN'}));
}catch(error){writeFileSync(join(audit,'native-host-failure-'+Date.now()+'.json'),JSON.stringify({session,project,checks,error:error.stack},null,2));console.error(error.stack);process.exitCode=1;}
