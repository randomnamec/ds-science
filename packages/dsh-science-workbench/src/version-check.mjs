import { absoluteHostPath } from './platform.mjs';
import { schemas,validate } from './contracts.mjs';
import { processJSON,resourcePath } from './executor.mjs';
import { releaseSource,releaseVersions } from './software-registry.mjs';
import { payloadHash } from './workflow.mjs';
import { fail,now,hash } from './store.mjs';
import { readFileSync } from 'node:fs';

export class VersionPolicy {
  constructor(service,{fetchImpl=fetch,maxCheckAgeMs=3600000}={}){this.service=service;this.fetch=fetchImpl;this.maxCheckAgeMs=maxCheckAgeMs;this.cache=new Map();this.equality=new Map();}
  observeUser(scope,event){
    if(event.type!=='user/message'||event.data?.source?.kind!=='user')return;
    const text=(event.data.content??[]).filter(b=>b.type==='text').map(b=>b.text).join('\n');const versions={};
    for(const line of text.split('\n')){const match=line.match(/^(?:请)?(?:使用|用|固定|保持|选择|Use|Pin|Keep)\s+(Python|R|[A-Za-z][A-Za-z0-9_.-]*)\s+(v?\d+\.\d+(?:\.\d+)?(?:[a-zA-Z0-9.+-]*))(?:\s|$)/i);if(match){const id=match[1].toLowerCase();versions[id==='python'||id==='r'?id:'pypi:'+id]=match[2].replace(/^v/,'');}}
    this.service.store.create('user-version-request',scope,{eventSeq:event.seq,source:'HOST_USER_REQUEST',versions,boundTaskId:null});
  }
  execution(scope,language,role='COMPUTE'){return this.service.store?.all(scope.project,'execution-environment').findLast(e=>e.session===scope.session&&e.language===language&&(e.executionRole??'COMPUTE')===role&&e.status==='READY')??{executable:this.service.config[language==='python'?'python':'r'],env:{}};}
  scoped(scope,id,kind){const r=this.service.store.get(id,scope.project,kind);if(r.session!==scope.session)fail('SCIENCE_VERSION_SESSION_MISMATCH');return r;}
  async probe(scope,language,packages=[],executable,overrides={},role='COMPUTE'){
    if(!['python','r'].includes(language))fail('SCIENCE_LANGUAGE_INVALID');
    const cli=packages.filter(p=>p.startsWith('cli:')).map(p=>p.slice(4));packages=packages.filter(p=>!p.startsWith('cli:'));
    const execution=this.execution(scope,language,role),exe=executable??execution.executable;
    const environment=await processJSON(this.service.ctx,scope,exe,language==='python'?['-B',resourcePath('workers/software_probe.py'),JSON.stringify({packages})]:['--vanilla',resourcePath('workers/software_probe.R'),JSON.stringify({packages})],{env:{...execution.env,...overrides}});
    if(cli.length)environment.packages.push(...(await processJSON(this.service.ctx,scope,this.service.config.python,['-B',resourcePath('workers/software_probe.py'),JSON.stringify({mode:'cli',software:cli})])).packages);
    environment.identity={...environment.identity,sha256:hash(readFileSync(environment.executorPath))};
    environment.language=language;environment.executionRole=role;environment.fingerprint=payloadHash(environment);return environment;
  }
  async activate(scope,{decisionId,executable,rLibrary},user){
    if(user?.actor!=='user'||!user.identity||user.source!=='AUTHENTICATED_BROWSER')fail('SCIENCE_REAL_USER_DECISION_REQUIRED');
    const decision=this.scoped(scope,decisionId,'version-decision'),checkId=decision.checkId??this.service.store.all(scope.project,'user-request-check-link').find(r=>r.decisionId===decision.id)?.checkId,check=this.scoped(scope,checkId,'software-check');
    if(typeof executable!=='string'||!absoluteHostPath(executable))fail('SCIENCE_ABSOLUTE_EXECUTOR_REQUIRED');
    const language=check.environment.language,role=check.environment.executionRole??'COMPUTE',packages=check.environment.packages.map(p=>p.ecosystem==='cli'?'cli:'+p.name:p.importName??p.name);
    if(rLibrary&&(language!=='r'||!absoluteHostPath(rLibrary)))fail('SCIENCE_ABSOLUTE_R_LIBRARY_REQUIRED');
    const environmentOverrides=rLibrary?{R_LIBS_USER:rLibrary}:{};const env=await this.probe(scope,language,packages,executable,environmentOverrides,role),rows=[{id:language,version:env.version},...env.packages];
    for(const c of decision.choices){const actual=rows.find(r=>r.id===c.id)?.version;if(!actual||(await this.compare(scope,actual,c.selectedVersion)).order!==0)fail('SCIENCE_SELECTED_ENVIRONMENT_VERSION_MISMATCH');}
    const record=this.service.store.create('execution-environment',scope,{language,executionRole:role,executable:env.executorPath,env:environmentOverrides,status:'READY',decisionId:decision.id,environment:env,selectedVersions:decision.choices,previousEnvironment:check.environment.fingerprint,context:'NEW_MANAGED_CONTEXT_OLD_KERNEL_RETAINED'});
    const checked=await this.check(scope,{language,packages,taskId:check.taskId,role});
    const linked=this.decide(scope,{checkId:checked.id,choices:decision.choices.map(c=>({id:c.id,action:'SPECIFY',version:c.selectedVersion}))},user);
    return {...record,checkId:checked.id,derivedDecisionId:linked.id};
  }
  equal(left,right){return left===right||this.equality.get(JSON.stringify([left,right]))===true;}
  async compare(scope,left,right){const comparison=await processJSON(this.service.ctx,scope,this.service.config.python,['-B',resourcePath('workers/software_probe.py'),JSON.stringify({mode:'compare',versions:[left,right]})]);this.equality.set(JSON.stringify([left,right]),comparison.order===0);this.equality.set(JSON.stringify([right,left]),comparison.order===0);return comparison;}
  async ordered(scope,versions){return (await processJSON(this.service.ctx,scope,this.service.config.python,['-B',resourcePath('workers/software_probe.py'),JSON.stringify({mode:'versions',versions})])).versions;}
  async official(scope,row,env){
    const source=releaseSource(row,env),prior=this.cache.get(source.url);const checkedAt=now();
    if(source.format==='bioc'){
      try{
        const configuration=await this.fetch('https://bioconductor.org/config.yaml',{redirect:'error',signal:AbortSignal.timeout(12000)});if(!configuration.ok)throw Error('BIOC_CONFIG_HTTP_'+configuration.status);const configText=await configuration.text(),release=configText.match(/^release_version:\s*["']?(\d+\.\d+)/m)?.[1];if(!release)throw Error('BIOC_STABLE_RELEASE_UNRESOLVED');
        const latestURL=`https://bioconductor.org/packages/${release}/bioc/src/contrib/PACKAGES`;const [stableResponse,compatibleResponse]=await Promise.all([this.fetch(latestURL,{redirect:'error',signal:AbortSignal.timeout(12000)}),this.fetch(source.url,{redirect:'error',signal:AbortSignal.timeout(12000)})]);if(!stableResponse.ok||!compatibleResponse.ok)throw Error('BIOC_PACKAGE_INDEX_UNAVAILABLE');
        const stable=releaseVersions(source,await stableResponse.text(),row)[0],candidate=releaseVersions(source,await compatibleResponse.text(),row)[0];if(!stable)throw Error('BIOC_PACKAGE_NOT_IN_STABLE_RELEASE');
        return {latestStable:stable,compatibleCandidate:candidate??null,sourceURL:latestURL,compatibleSourceURL:source.url,checkedAt,verification:this.sourceMode??'LIVE',bioconductorRelease:release,currentBioconductorRelease:env.bioconductorRelease,compatibility:release===env.bioconductorRelease?'RELEASE_CONSTRAINT_ONLY_NOT_EXECUTION_TESTED':'LATEST_REQUIRES_OTHER_BIOCONDUCTOR_RELEASE'};
      }catch(error){return {latestStable:null,compatibleCandidate:null,sourceURL:source.url,configurationURL:'https://bioconductor.org/config.yaml',checkedAt,verification:'LATEST_NOT_VERIFIED',error:String(error.message)};}
    }
    try{
      const response=await this.fetch(source.url,{headers:{Accept:'application/json','User-Agent':'ScienceWorkbench-version-check',...(prior?.etag?{'If-None-Match':prior.etag}:{}),...(prior?.modified?{'If-Modified-Since':prior.modified}:{})},redirect:'error',signal:AbortSignal.timeout(12000)});
      if(response.status!==304&&!response.ok)throw Error('HTTP_'+response.status);
      const body=response.status===304?prior?.body:await response.text();if(!body||Buffer.byteLength(body)>8*1024*1024)throw Error('RELEASE_RESPONSE_INVALID');
      let versions=await this.ordered(scope,releaseVersions(source,body,row));if(!versions.length)throw Error('NO_STABLE_RELEASE');
      this.cache.set(source.url,{body,etag:response.headers.get('etag'),modified:response.headers.get('last-modified'),checkedAt});
      let artifactProof={};
      if(source.format==='python-runtime'){
        let stable;
        for(const candidate of versions.slice(-8).reverse()){
          const directoryURL=source.url+candidate+'/';const directory=await this.fetch(directoryURL,{redirect:'error',signal:AbortSignal.timeout(12000)});if(!directory.ok)continue;
          const listing=await directory.text();if(Buffer.byteLength(listing)>2*1024*1024)throw Error('RUNTIME_DIRECTORY_RESPONSE_LIMIT');
          const archive=['tgz','tar.xz'].map(ext=>'Python-'+candidate+'.'+ext).find(name=>listing.includes('href="'+name+'"')||listing.includes("href='"+name+"'"));
          if(archive){stable=candidate;artifactProof={stableArtifactURL:directoryURL+archive,stableDirectoryURL:directoryURL,stabilityProof:'EXACT_NON_PRERELEASE_SOURCE_ARCHIVE'};break;}
        }
        if(!stable)throw Error('NO_VERIFIED_STABLE_RUNTIME_ARTIFACT');versions=[stable];
      }
      let compatibility={compatibility:'NOT_EXECUTION_TESTED'};
      if(source.format==='pypi'&&env.language==='python'){
        const candidates=await processJSON(this.service.ctx,scope,this.service.config.python,['-B',resourcePath('workers/software_probe.py'),JSON.stringify({mode:'python-compatibility',pythonVersion:env.version,releases:Object.fromEntries(Object.entries(JSON.parse(body).releases).map(([version,files])=>[version,[...new Set(files.filter(f=>!f.yanked).map(f=>f.requires_python??''))].map(requires_python=>({requires_python}))]))})]);
        const compatible=await this.ordered(scope,candidates.compatibleVersions);
        compatibility={compatibleCandidate:compatible.at(-1)??null,latestCompatible:compatible.includes(versions.at(-1)),compatibility:candidates.scope};
      }
      return {latestStable:versions.at(-1),sourceURL:source.url,checkedAt,verification:this.sourceMode??'LIVE_REVALIDATED',release:source.release??null,...artifactProof,...compatibility};
    }catch(error){return {latestStable:null,sourceURL:source.url,checkedAt,verification:'LATEST_NOT_VERIFIED',cachedAt:prior?.checkedAt??null,error:String(error.message)};}
  }
  async check(scope,{language,packages=[],taskId,executable,role='COMPUTE'}){
    const environment=await this.probe(scope,language,packages,executable,{},role);const rows=[{id:language,name:language,ecosystem:'runtime',version:environment.version},...environment.packages];
    const software=[];
    for(const row of rows){
      let upstream;try{upstream=await this.official(scope,row,environment);}catch(error){upstream={verification:'UNSUPPORTED',error:error.message,checkedAt:now()};}
      const comparison=upstream.latestStable?await this.compare(scope,row.version??'0',upstream.latestStable):null;
      const status=!row.version?(row.probeError?'INCOMPATIBLE':'MISSING'):upstream.verification==='UNSUPPORTED'?'UNSUPPORTED':!upstream.latestStable?'UNKNOWN':upstream.latestCompatible===false?'INCOMPATIBLE':comparison?.currentStable===false?'UNKNOWN':comparison?.order<0?'UPDATE_AVAILABLE':'UP_TO_DATE';
      software.push({...row,currentVersion:row.version,...upstream,status,comparison,compatibleCandidate:upstream.compatibleCandidate??(status==='UP_TO_DATE'?row.version:null),requestedVersion:null,selectedVersion:null});
    }
    const fingerprint=payloadHash({environment:environment.fingerprint,dependencies:software.map(x=>({id:x.id,version:x.currentVersion})),taskId:taskId??scope.session});
    let decision=this.service.store.all(scope.project,'version-decision').findLast(d=>d.session===scope.session&&d.fingerprint===fingerprint);
    const request=this.service.store.all(scope.project,'user-version-request').findLast(r=>r.session===scope.session);
    if(!decision&&request&&(!request.boundTaskId||request.boundTaskId===(taskId??scope.session))&&Object.keys(request.versions).length&&software.every(row=>row.status==='UP_TO_DATE'||request.versions[row.id])){
      const choices=software.map(row=>({id:row.id,action:request.versions[row.id]?'SPECIFY':'KEEP',selectedVersion:request.versions[row.id]??row.currentVersion}));
      if(choices.every(c=>c.selectedVersion)){
        for(const choice of choices){const actual=software.find(row=>row.id===choice.id)?.currentVersion;if(actual&&!this.equal(actual,choice.selectedVersion))await this.compare(scope,actual,choice.selectedVersion);}
        decision=this.service.store.create('version-decision',scope,{schemaVersion:'version-decision/1',fingerprint,environmentFingerprint:environment.fingerprint,choices,source:'HOST_USER_REQUEST',userRequestId:request.id,eventSeq:request.eventSeq,decidedBy:'native-user',status:choices.every(c=>this.equal(software.find(r=>r.id===c.id).currentVersion,c.selectedVersion))?'READY':'ENVIRONMENT_REQUIRED'});
        this.service.store.update(request.id,scope.project,{boundTaskId:taskId??scope.session});
        for(const row of software)row.requestedVersion=request.versions[row.id]??null;
      }
    }
    const status=decision?.status==='ENVIRONMENT_REQUIRED'?'ENVIRONMENT_REQUIRED':software.some(x=>x.status==='MISSING')?'MISSING':software.some(x=>x.status!=='UP_TO_DATE')&&!decision?'AWAITING_VERSION_DECISION':'READY';
    const checked=this.service.store.create('software-check',scope,{schemaVersion:'software-check/1',environment,software,fingerprint,taskId:taskId??scope.session,decisionId:decision?.id??null,status});if(decision?.source==='HOST_USER_REQUEST'&&!decision.checkId){this.service.store.create('user-request-check-link',scope,{decisionId:decision.id,checkId:checked.id});}return checked;
  }
  // Not exposed as an author tool. Only authenticated user endpoints/interactive CLI call this.
  decide(scope,{checkId,choices},user){
    if(user?.actor!=='user'||!user.identity||!['AUTHENTICATED_BROWSER','INTERACTIVE_CLI','HOST_USER_REQUEST'].includes(user.source))fail('SCIENCE_REAL_USER_DECISION_REQUIRED');
    validate(schemas['version-decision'],{checkId,choices:choices?.map(c=>({id:c.id,action:c.action,...c.action==='SPECIFY'?{version:c.version}:{}}))});
    const check=this.scoped(scope,checkId,'software-check');
    if(!Array.isArray(choices)||choices.length!==check.software.length)fail('SCIENCE_VERSION_CHOICES_REQUIRED');
    const selected=check.software.map(row=>{
      const c=choices.find(c=>c.id===row.id);if(!c||!['KEEP','UPDATE','SPECIFY'].includes(c.action))fail('SCIENCE_VERSION_CHOICE_INVALID');
      let version=c.action==='KEEP'?row.currentVersion:c.action==='UPDATE'?(row.status==='UP_TO_DATE'?row.currentVersion:row.latestStable):c.version;
      if(['cran','bioconductor'].includes(row.ecosystem)&&typeof version==='string')version=version.replaceAll('-','.');
      if(typeof version!=='string'||!version||version.length>100||version==='latest')fail('SCIENCE_RESOLVED_VERSION_REQUIRED');
      return {id:row.id,action:c.action,selectedVersion:version};
    });
    const r=this.service.store.create('version-decision',scope,{schemaVersion:'version-decision/1',checkId,fingerprint:check.fingerprint,environmentFingerprint:check.environment.fingerprint,choices:selected,source:user.source,decidedBy:user.identity,status:selected.every(s=>this.equal(check.software.find(x=>x.id===s.id).currentVersion,s.selectedVersion))?'READY':'ENVIRONMENT_REQUIRED'});
    this.service.store.update(check.id,scope.project,{decisionId:r.id,status:r.status},'user');return r;
  }
  async gate(scope,{language,code='',packages=[],checkId,taskId,executable,role='COMPUTE'}){
    if(language==='python')packages=[...new Set([...packages,...(await processJSON(this.service.ctx,scope,this.service.config.python,['-B',resourcePath('workers/software_probe.py'),JSON.stringify({mode:'imports',code})])).imports])];
    else packages=[...new Set([...packages,...[...code.matchAll(/(?:library|require)\s*\(\s*["']?([A-Za-z][\w.]*)/g)].map(m=>m[1])])];
    const check=checkId?this.scoped(scope,checkId,'software-check'):await this.check(scope,{language,packages,taskId,executable,role});
    if(check.taskId!==(taskId??scope.session))fail('SCIENCE_VERSION_TASK_MISMATCH');
    if(checkId&&check.software.some(row=>!Number.isFinite(Date.parse(row.checkedAt))||Date.now()-Date.parse(row.checkedAt)>this.maxCheckAgeMs))return this.gate(scope,{language,code,packages,taskId,executable,role});
    const env=await this.probe(scope,language,packages,executable,{},role);
    if(env.fingerprint!==check.environment.fingerprint)return {...await this.check(scope,{language,packages,taskId,executable,role}),reason:'ENVIRONMENT_OR_DEPENDENCIES_DRIFTED'};
    const decision=check.decisionId?this.scoped(scope,check.decisionId,'version-decision'):null;
    if(decision)for(const choice of decision.choices){const actual=check.software.find(x=>x.id===choice.id)?.currentVersion;if(!actual||(await this.compare(scope,actual,choice.selectedVersion)).order!==0)return {...check,status:'ENVIRONMENT_REQUIRED'};}
    if(check.status!=='READY')return check;
    return {...check,status:'READY',lockedEnvironment:env,selectedVersions:decision?.choices??check.software.map(x=>({id:x.id,selectedVersion:x.currentVersion}))};
  }
}
