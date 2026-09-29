"""Research facts and deterministic workflows. No LLM call or arbitrary code execution here."""
import asyncio,csv,io,json,pathlib,re,time
from urllib.parse import urlsplit,parse_qs,urlencode,urlunsplit
from store import ScienceError,canonical,digest,identity,uid
from public_http import Budget,PublicHTTP,PublicError,check_url
from connectors import request_spec,parse,PARSER_VERSION,GENES
from research_store import ResearchStore

def md(value):return re.sub(r'([\\`*_{}\[\]()#+.!<>|])',r'\\\1',str(value)).replace('\n',' ')

class Research:
 def __init__(self,broker):
  self.b=broker;self.store=broker.store;self.facts=ResearchStore(self.store);policy=broker.config.get('public_knowledge',{})
  self.budget=Budget(policy.get('ledger_path',broker.state/'public-budget.sqlite'));self.http=PublicHTTP(self.budget,enabled=policy.get('enabled',False),certfile=str(broker.prefix/'ssl/cert.pem'));self.query_locks={}
  self.policy={'public_knowledge_access':bool(policy.get('enabled',False)),'compute_policy':'SYNTHETIC_DEV_ONLY','external_model_access':'DISABLED','approved_model_budget':0,'budget_meaning':'broker has no model admission capability; Phase3B user grant USD0.60 is held in the separately authorized transport ledger','private_data_access':'DISABLED','remote_compute':'DISABLED','publication':'DISABLED','query_catalog':sorted(GENES),'sqlite_auxiliary_root_cause':'UNKNOWN; system3.43.2 readonly WAL/no-sidecar condition reproduced; product3.53.4 passed fixed disk matrix','credentials':'NOT_READ; anonymous public endpoints only','strong_hostile_code_isolation':'NOT_CLAIMED','hard_memory_limit':'NOT_ENFORCED; OOM NOT_RUN'}
 def context(self,c):return self.b.context(c)[0]
 def task(self,p,ident):return self.facts.get(p,ident,'ResearchTask')
 def plan(self,c,a):
  p=self.context(c);template=a['template'];allowed=['entity','brief','counterevidence','synthetic-report','next-steps']
  if template not in allowed or a.get('gene','TP53').upper() not in GENES:raise ScienceError('SCIENCE_PLAN_SCOPE_DENIED')
  old=self.task(p,a['previous_task_id']) if a.get('previous_task_id') else None;revision=old['revision']+1 if old else 0
  if revision>2 or (old and not a.get('reason')):raise ScienceError('SCIENCE_PLAN_REVISION_LIMIT')
  question=a['question'];scope={'gene':a.get('gene','TP53').upper(),'taxon':a.get('taxon'),'evidence_scope':'PUBLIC_CATALOG_ONLY','disease':a.get('disease','UNSPECIFIED')}
  if len(question)>1000 or a.get('taxon') not in (None,9606,10090):raise ScienceError('SCIENCE_PLAN_SCOPE_DENIED')
  actions={'entity':['resolve','search','extract','check','report'],'brief':['resolve','search','fetch','extract','check','review','report'],'counterevidence':['resolve','search','extract','check','review','report'],'synthetic-report':['resolve','search','registered_synthetic_recipe','extract','check','review','report'],'next-steps':['resolve','check','report']}[template]
  steps=[{'id':action,'action':action,'depends_on':[actions[i-1]] if i else [],'on_ambiguity':'PAUSE_DEPENDENTS_ONLY'} for i,action in enumerate(actions)]
  for step in steps:
   if step['action']=='search':step['sources']=['uniprot'] if template=='entity' else ['pubmed','pmc','uniprot']
  return self.facts.put(p,'ResearchTask',{'question':question,'template':template,'scope':scope,'revision':revision,'previous_task_id':old['id'] if old else None,'revision_reason':a.get('reason'),'planner':'SCRIPTED_REVIEWED_TEMPLATE_NOT_MODEL_REASONING','hypotheses':a.get('hypotheses',[]),'steps':steps,'budget':{'public_attempts':20,'source_versions':30,'evidence_spans':20,'max_reasoned_revisions':2,'model_calls':0},'allowed_actions':['resolve','search','fetch','extract','check','review','report','registered_synthetic_recipe'],'stop_conditions':['budget_exhausted','unresolved_entity_for_dependent_step','no_licensed_content','two_reasoned_revisions','user_cancel'],'expected_artifacts':['Chinese Markdown report','source/evidence/claim IDs'],'created_at':time.time()},[(old['id'],'revises')] if old else [],a.get('revision'))
 async def query(self,c,a,cancel):
  key=(self.context(c),a['task_id'])
  async with self.query_locks.setdefault(key,asyncio.Lock()):return await self.query_owned(c,a,cancel)
 async def query_owned(self,c,a,cancel):
  p=self.context(c);task=self.task(p,a['task_id']);started=time.time();provider=a['provider'];operation=a.get('operation','search');cache_hit=False;versions=[];mappings=[];op=None;url=None;params={};response=None;parsed={};status='POLICY_DENIED';error=None
  try:
   if provider!='uniprot' and task['scope']['taxon'] is None:raise PublicError('NEEDS_DISAMBIGUATION','dependent literature step paused; specify species in a reasoned plan revision')
   if a.get('gene',task['scope']['gene'])!=task['scope']['gene'] or a.get('taxon',task['scope']['taxon'])!=task['scope']['taxon']:raise PublicError('POLICY_DENIED','query cannot silently change task scope')
   a={**a,'gene':task['scope']['gene'],'taxon':task['scope']['taxon']}
   counts=[x for x in self.facts.list(p,'SearchRun') if x['task_id']==task['id'] and not x['cache_hit']]
   if sum(len(x.get('attempts',[])) for x in counts)>=task['budget']['public_attempts']:raise PublicError('LIMIT_REACHED','task API budget')
   if operation=='fulltext':
    metadata=self.facts.get(p,a.get('metadata_version_id',''),'SourceVersion')
    if metadata['provider']!='pmc' or metadata['ids'].get('pmcid')!=a['identifier'] or not metadata['license'].get('fulltext_allowed'):raise PublicError('CONTENT_RESTRICTED','approved article-level license required before fulltext')
   if a.get('continuation_id'):
    previous=self.facts.get(p,a['continuation_id'],'SearchRun')
    if previous['task_id']!=task['id'] or not previous.get('next_url') or previous.get('page',0)>=2:raise PublicError('LIMIT_REACHED','continuation boundary')
    op=previous['operation'];url=previous['next_url'];check_url(op,url);params=previous['parameters'];page=previous.get('page',0)+1
   else:op,url,params=request_spec(provider,operation,a);page=a.get('page',0)
   key=identity('search-cache',{'provider':provider,'operation':op,'url':url,'parser':PARSER_VERSION,'project':p,'permission':'PUBLIC_CATALOG_ONLY'})
   cached=None if a.get('refresh') else self.facts.cache_get(p,key)
   if cached:
    cache_hit=True;versions=[self.facts.get(p,x,'SourceVersion') for x in cached['versions']];parsed=cached['parsed'];status=cached['status'];response={'attempts':[],'bytes':0,'headers':{},'body':b''}
   else:
    # Reserve task worst-case retry budget before dispatch as well as global limits.
    if sum(len(x.get('attempts',[])) for x in counts)+6>task['budget']['public_attempts']:raise PublicError('LIMIT_REACHED','task DNS plus source retry reservation')
    response=await self.http.request(op,url,cancel);status=response['status']
    if status=='OK':
     parsed=parse(op,response['body'],response.get('headers'));status='OK' if (parsed.get('ids') or parsed.get('mappings') or parsed.get('source_records')) else 'NOT_FOUND'
     existing_ids={x['id'] for x in counts};versions_count=sum(v['query_id'] in existing_ids for v in self.facts.list(p,'SourceVersion'))
     if versions_count+len(parsed.get('source_records',[]))>task['budget']['source_versions']:parsed={};raise PublicError('LIMIT_REACHED','task source-version budget')
    else:error=response.get('error',status)
  except (PublicError,ScienceError,ValueError) as e:status=getattr(e,'status','POLICY_DENIED');error=str(e)[:512]
  next_url=None;truncated=False
  if parsed.get('next_link_header'):
   match=re.search(r'<([^>]+)>;\s*rel="?next"?',parsed['next_link_header'])
   if match:
    candidate=match[1]
    try:
     check_url(op,candidate)
     # A link cannot broaden a query or alter format/fields/page size.
     q=parse_qs(urlsplit(candidate).query);oldq=parse_qs(urlsplit(url).query)
     if any(q.get(k)!=v for k,v in oldq.items() if k!='cursor'):raise PublicError('POLICY_DENIED','next link changes query')
     if page<2:next_url=candidate
     truncated=True
    except PublicError as e:status='POLICY_DENIED';error=str(e);parsed={};versions=[]
  elif op=='pubmed.search' and status in ('OK','NOT_FOUND'):
   total=parsed.get('total',0);size=int(params['retmax']);truncated=(page+1)*size<total
   if truncated and page<2:
    from public_http import build_url
    next_url=build_url(op,{**params,'retstart':(page+1)*size})
  receipt=self.facts.put(p,'SearchRun',{'task_id':task['id'],'provider':provider,'operation':op or operation,'query_url':url,'parameters':params,'status':status,'error':error,'started_at':started,'ended_at':time.time(),'cache_hit':cache_hit,'cached_source_version_ids':[v['id'] for v in versions] if cache_hit else [],'test_mode':'CACHE_REPLAY' if cache_hit else ('OFFLINE_HTTP_FIXTURE' if self.http.transport else 'REAL_PUBLIC_API') if response and response.get('attempts') else 'POLICY_VALIDATION_NO_HTTP','attempts':(response or {}).get('attempts',[]),'response_bytes':(response or {}).get('bytes',0),'response_sha256':digest(response['body']) if response and response.get('body') else None,'returned_ids':parsed.get('ids',[]),'query_translation':parsed.get('query_translation','NOT_APPLICABLE_OR_UNKNOWN'),'total':parsed.get('total','UNKNOWN'),'page':locals().get('page',0),'truncated':truncated,'next_url':next_url,'parser_version':PARSER_VERSION,'source_rules':'scope of this query only; no claim of exhaustive literature'},[(task['id'],'search_for')])
  if not cache_hit and status in ('OK','NOT_FOUND'):
   for record in parsed.get('source_records',[]):versions.append(self.facts.source(p,record,receipt['id'],receipt['response_sha256']))
   for m in parsed.get('mappings',[]):mappings.append(self.facts.put(p,'IdentifierMapping',{**m,'query_id':receipt['id']},[(receipt['id'],'acquired_by')]))
   self.facts.cache_put(p,key,{'parsed':{k:v for k,v in parsed.items() if k!='source_records'},'versions':[x['id'] for x in versions],'status':status})
  return {'query':receipt,'source_versions':versions,'mappings':mappings,'budget':self.budget.summary()}
 def entity(self,c,a):
  p=self.context(c);versions=[self.facts.get(p,x,'SourceVersion') for x in a['source_version_ids']]
  candidates=[]
  for v in versions:
   if v['provider']!='uniprot':continue
   if a.get('taxon') is not None and v['taxon']!=a['taxon']:continue
   names={str(x).casefold() for x in [v['ids']['uniprot'],v['title'],*v.get('gene_symbols',[]),*v.get('aliases',[])]};requested={a['name'].casefold(),*[x.casefold() for x in re.split(r'[/,;\s]+',a['name'])]};matched=sorted(names&requested)
   if not matched:continue
   candidates.append({'source_version_id':v['id'],'namespace':'UniProtKB','accession':v['ids']['uniprot'],'entity_type':'protein','gene_symbols':v.get('gene_symbols',[]),'aliases':v.get('aliases',[]),'matched_names':matched,'taxon':v['taxon'],'organism':v['organism'],'name':v['title'],'isoforms':v.get('isoforms',[]),'source_version':v['source_version']})
  unique={x['accession']+':'+str(x['taxon'])+':'+canonical(x['source_version']):x for x in candidates};candidates=list(unique.values())
  selected=[x for x in candidates if x['accession']==a.get('selected_accession') and (not a.get('selected_source_version_id') or x['source_version_id']==a['selected_source_version_id'])]
  chosen=selected[0] if len(selected)==1 else None
  resolved=chosen if chosen and a.get('taxon') else candidates[0] if len(candidates)==1 and a.get('taxon') else None
  status='RESOLVED' if resolved else 'AMBIGUOUS' if candidates else 'NOT_FOUND'
  conflicts=sorted({x['accession'] for x in candidates if sum(y['accession']==x['accession'] and y['taxon']==x['taxon'] for y in candidates)>1})
  return self.facts.put(p,'EntityResolution',{'query':a['name'],'requested_taxon':a.get('taxon'),'status':status,'version_conflicts':conflicts,'candidates':candidates,'selected':resolved,'gene_is_not_unique_protein_or_isoform':True,'unrelated_tasks_may_continue':True},[(v['id'],'candidate_source') for v in versions])
 def evidence(self,c,a):
  p=self.context(c)
  if bool(a.get('run_id'))==bool(a.get('source_version_id')):raise ScienceError('SCIENCE_EVIDENCE_SELECT_ONE_ORIGIN')
  if a.get('source_version_id'):
   v=self.facts.get(p,a['source_version_id'],'SourceVersion');query=self.facts.get(p,v['query_id'],'SearchRun');task=self.task(p,a.get('task_id',query['task_id']))
   if task['id']!=query['task_id'] and not any(x['task_id']==task['id'] and v['id'] in x.get('cached_source_version_ids',[]) for x in self.facts.list(p,'SearchRun')):raise ScienceError('SCIENCE_EVIDENCE_TASK_MISMATCH')
  else:
   if not a.get('task_id'):raise ScienceError('SCIENCE_EVIDENCE_TASK_REQUIRED')
   task=self.task(p,a['task_id'])
  def save_span(payload,links=()):return self.facts.put(p,'EvidenceSpan',{'task_id':task['id'],**payload},[(task['id'],'evidence_for'),*links],task_quota=(task['id'],task['budget']['evidence_spans']))
  if a.get('run_id'):
   run=self.store.run(p,a['run_id'])
   if run['request_status']!='succeeded' or run['artifact_commit']!='committed':raise ScienceError('SCIENCE_COMPUTE_NOT_SUCCEEDED')
   art=next((x for x in run['artifacts'] if x['name']=='summary.csv'),None)
   if not art:raise ScienceError('SCIENCE_SUMMARY_MISSING')
   content=self.store.artifact_bytes(p,art['id']).decode();table=list(csv.DictReader(io.StringIO(content)))
   return save_span({'origin':'SYNTHETIC_COMPUTE','run_id':run['run_id'],'artifact_id':art['id'],'locator':'summary.csv:rows1-2;columns=group,n,mean,unit','text':content,'text_sha256':digest(content.encode()),'content_sha256':art['sha256'],'coverage':'SYNTHETIC_TABLE','computed_table':table,'synthetic':True,'parser_version':PARSER_VERSION,'consumed_coverage':'ENTIRE_SMALL_SUMMARY_TABLE'})
  v=self.facts.get(p,a['source_version_id'],'SourceVersion');self.store.bytes(v['content']);index=a.get('block_index',0)
  if type(index)!=int or not 0<=index<len(v['blocks']):raise ScienceError('SCIENCE_LOCATOR_INVALID')
  block=v['blocks'][index];start=a.get('start',0);end=a.get('end',min(len(block['text']),2048))
  if type(start)!=int or type(end)!=int or not 0<=start<end<=len(block['text']) or end-start>2048:raise ScienceError('SCIENCE_LOCATOR_INVALID')
  excerpt=block['text'][start:end]
  return save_span({'origin':'PUBLIC_KNOWLEDGE','source_version_id':v['id'],'source_id':v['source_id'],'locator':block['locator'],'block_index':index,'start':start,'end':end,'text':excerpt,'text_sha256':digest(excerpt.encode()),'content_sha256':v['content']['sha256'],'coverage':block['coverage'],'context_before':block['text'][max(0,start-120):start],'context_after':block['text'][end:end+120],'parser_version':PARSER_VERSION,'normalization':v['normalization'],'consumed_coverage':'SELECTED_SPAN_ONLY; supplied/read does not prove model understanding','license':v['license']},[(v['id'],'located_in')])
 def claim(self,c,a):
  p=self.context(c);task=self.task(p,a['task_id']);old=self.facts.get(p,a['previous_claim_id'],'ClaimRevision') if a.get('previous_claim_id') else None
  if old and old['task_id']!=task['id']:raise ScienceError('SCIENCE_CLAIM_TASK_MISMATCH')
  category=a['category'];relations=a.get('relations',[]);links=[]
  for link in relations:
   if link['relation'] not in ('supports','contradicts','background','limits'):raise ScienceError('SCIENCE_RELATION_INVALID')
   self.facts.get(p,link['evidence_id'],'EvidenceSpan');links.append((link['evidence_id'],link['relation']))
  if category=='HYPOTHESIS' and not a.get('validation_questions'):raise ScienceError('SCIENCE_HYPOTHESIS_NEEDS_VALIDATION_QUESTION')
  if category not in ['OBSERVED','COMPUTED','LITERATURE','INFERENCE','HYPOTHESIS','USER_SUPPLIED']:raise ScienceError('SCIENCE_CLAIM_CATEGORY')
  if len(a['text'])>2000 or len(relations)>20:raise ScienceError('SCIENCE_CLAIM_TOO_LARGE')
  return self.facts.put(p,'ClaimRevision',{'task_id':task['id'],'text':a['text'],'category':category,'scope':a.get('scope',{}),'claim_type':a.get('claim_type','mechanism'),'relations':relations,'expected_numeric':a.get('expected_numeric'),'validation_questions':a.get('validation_questions',[]),'proposer':{'agent_scope':c['agent_scope'],'mode':c.get('model_origin','SCRIPTED_AUTHOR_NOT_MODEL_LIVE')},'revision':old['revision']+1 if old else 1,'previous_claim_id':old['id'] if old else None,'semantic_support':'NOT_ASSESSED','verified':False,'created_at':time.time()},[(task['id'],'claim_for'),*links,*([(old['id'],'revises')] if old else [])],a.get('revision'))
 def inspect_span(self,p,span):
  if digest(span['text'].encode())!=span['text_sha256']:raise ScienceError('SCIENCE_SPAN_TAMPERED')
  if span['origin']=='SYNTHETIC_COMPUTE':
   data=self.store.artifact_bytes(p,span['artifact_id'])
   if digest(data)!=span['content_sha256']:raise ScienceError('SCIENCE_ARTIFACT_TAMPERED')
   return None
  v=self.facts.get(p,span['source_version_id'],'SourceVersion');self.store.bytes(v['content']);block=v['blocks'][span['block_index']]
  if v['content']['sha256']!=span['content_sha256'] or block['locator']!=span['locator'] or block['text'][span['start']:span['end']]!=span['text']:raise ScienceError('SCIENCE_LOCATOR_MISMATCH')
  return v
 def review(self,c,a):
  p=self.context(c);claim=self.facts.get(p,a['claim_id'],'ClaimRevision');citation=[];consistency=[];links=[(claim['id'],'checks')]
  for relation in claim['relations']:
   e=self.facts.get(p,relation['evidence_id'],'EvidenceSpan');links.append((e['id'],'inspects'))
   try:v=self.inspect_span(p,e);citation.append({'evidence_id':e['id'],'rule':'locator_and_fixed_bytes','status':'PASS'})
   except ScienceError as err:citation.append({'evidence_id':e['id'],'rule':'locator_and_fixed_bytes','status':'FAIL','detail':str(err)});continue
   if e['coverage']=='METADATA_ONLY' and claim['claim_type']!='metadata' and relation['relation']=='supports':consistency.append({'rule':'metadata_cannot_support_mechanism','status':'FAIL','evidence_id':e['id']})
   if v and v.get('taxon')!='UNKNOWN' and claim['scope'].get('taxon') and v.get('taxon')!=claim['scope']['taxon']:consistency.append({'rule':'taxon_mismatch','status':'FAIL','evidence_id':e['id']})
   if v and v['status'] in ('RETRACTED','RETRACTION_NOTICE','CORRECTION_NOTICE'):consistency.append({'rule':'publication_status_requires_attention','status':'NEEDS_REVIEW','source_status':v['status']})
   if e['origin']=='SYNTHETIC_COMPUTE':
    if claim['category']!='COMPUTED':consistency.append({'rule':'synthetic_not_mechanism_evidence','status':'FAIL'})
    expected=claim.get('expected_numeric')
    if expected:
     table=e['computed_table'];means=[float(x['mean']) for x in table];actual=means[1]-means[0];unit=table[0].get('unit')
     ok=abs(expected['value']-actual)<=1e-10+1e-8*abs(actual) and expected['unit']==unit and (expected.get('denominator') is None or all(int(x['n'])==expected['denominator'] for x in table))
     consistency.append({'rule':'registered_table_difference_and_unit','status':'PASS' if ok else 'FAIL','actual':actual,'actual_unit':unit,'expected':expected})
  if not claim['relations']:citation.append({'rule':'no_evidence','status':'NOT_ASSESSED'})
  if not consistency:consistency.append({'rule':'scope_fields_not_semantically_inferred','status':'NOT_ASSESSED'})
  consistency.append({'rule':'direction_causality_condition_not_inferred_from_words','status':'NEEDS_REVIEW','scope':'Current deterministic checker does not infer scientific direction, causation or experimental conditions from prose.'})
  return self.facts.put(p,'ReviewRecord',{'claim_id':claim['id'],'mode':'DETERMINISTIC','citation_integrity':citation,'structural_numeric_consistency':consistency,'semantic_support':{'status':'NEEDS_REVIEW' if claim['relations'] else 'NOT_ASSESSED','method':'NOT_PERFORMED','reason':'No live model or independent human semantic review; DOI/hash/keyword checks are not support judgments'},'verified':False,'LLM_REVIEWER_LIVE':'NOT_RUN','created_at':time.time()},links)
 def reviewer_bundle(self,c,a):
  p=self.context(c);claim=self.facts.get(p,a['claim_id'],'ClaimRevision');spans=[];compute=[]
  for relation in claim['relations']:
   e=self.facts.get(p,relation['evidence_id'],'EvidenceSpan');v=self.inspect_span(p,e);spans.append({'source_mode':('SNAPSHOT' if self.facts.get(p,v['query_id'],'SearchRun')['test_mode']=='REAL_PUBLIC_API' else 'FIXTURE') if v else 'FIXTURE','relation':relation['relation'],'span':e,'source':{k:v[k] for k in ['id','title','url','ids','license','source_version','retrieved_coverage','retained_coverage','query_id']} if v else None})
   if e['origin']=='SYNTHETIC_COMPUTE':
    run=self.store.run(p,e['run_id']);recipe=self.store.get(p,run['recipe_id']);code=self.store.get(p,run['code_id']);reproductions=[x for x in self.store.list(p) if x.get('kind')=='ReproductionRecord' and x.get('source_run_id')==run['run_id']]
    compute.append({'receipt':run,'recipe':recipe,'code':self.store.bytes(code['content']).decode(),'table':e['text'],'reproductions':reproductions})
  bundle={'claim':claim,'task':self.task(p,claim['task_id']),'evidence':spans,'compute':compute,'read_only':True,'author_conversation_inherited':False,'access_log':[{'evidence_id':x['span']['id'],'action':'PROVIDED_TO_ISOLATED_CONTEXT_NOT_PROOF_OF_UNDERSTANDING'} for x in spans]}
  encoded=canonical(bundle)
  if len(encoded)>131072:raise ScienceError('SCIENCE_REVIEW_BUNDLE_LIMIT')
  return {'bundle':bundle,'input_manifest_sha256':digest(encoded.encode())}
 def reviewer_commit(self,c,a):
  p=self.context(c);prepared=self.reviewer_bundle(c,{'claim_id':a['claim_id']})
  if a['input_manifest_sha256']!=prepared['input_manifest_sha256'] or a['test_mode'] not in ('SCRIPTED_REVIEWER_PROTOCOL_ONLY','NATIVE_HTTP_FIXTURE_REVIEW','LIVE_MODEL_REVIEW'):raise ScienceError('SCIENCE_REVIEW_MANIFEST_MISMATCH')
  if a['test_mode']=='LIVE_MODEL_REVIEW' and not prepared['bundle']['evidence']:raise ScienceError('SCIENCE_REVIEW_ORIGINAL_EVIDENCE_REQUIRED')
  value=a['response'];allowed={'SUPPORTED','PARTIALLY_SUPPORTED','CONTRADICTED','INSUFFICIENT','OUT_OF_SCOPE'}
  if not isinstance(value,dict) or set(value)!={'assessment','evidence_ids','limitations','suggested_revision'}:raise ScienceError('SCIENCE_REVIEW_OUTPUT_INVALID')
  if not isinstance(value.get('suggested_revision'),str) or len(value['suggested_revision'])>2000 or len(canonical(value))>16384:raise ScienceError('SCIENCE_REVIEW_OUTPUT_INVALID')
  known={x['span']['id'] for x in prepared['bundle']['evidence']}
  if not isinstance(value,dict) or value.get('assessment') not in allowed or not isinstance(value.get('evidence_ids'),list) or not set(value['evidence_ids'])<=known or not isinstance(value.get('limitations'),list) or any(not isinstance(x,str) for x in value['limitations']):raise ScienceError('SCIENCE_REVIEW_OUTPUT_INVALID')
  if value['assessment'] in ('SUPPORTED','PARTIALLY_SUPPORTED','CONTRADICTED') and not value['evidence_ids']:raise ScienceError('SCIENCE_REVIEW_LOCATOR_REQUIRED')
  return self.facts.put(p,'ReviewRecord',{'claim_id':a['claim_id'],'evidence_locations':[{'evidence_id':x['span']['id'],'locator':x['span']['locator']} for x in prepared['bundle']['evidence'] if x['span']['id'] in value['evidence_ids']],'mode':a['test_mode'],'provider':a['provider'],'model':a['model'],'request_id':a['request_id'],'input_manifest_sha256':a['input_manifest_sha256'],'access_log':prepared['bundle']['access_log'],'reviewer_response':value,**({'fixture_response':value} if a['test_mode']=='SCRIPTED_REVIEWER_PROTOCOL_ONLY' else {}),'projected_manifest_sha256':a.get('projected_manifest_sha256'),'author_history_inherited':False,'usage':a.get('usage',{}),'semantic_support':{'status':value['assessment'] if a['test_mode']=='LIVE_MODEL_REVIEW' else 'NOT_ASSESSED','reason':'Model assessment is not scientific verification' if a['test_mode']=='LIVE_MODEL_REVIEW' else 'Synthetic reviewer output tests engineering only'},'verified':False,'LLM_REVIEWER_LIVE':'RUN' if a['test_mode']=='LIVE_MODEL_REVIEW' else 'NOT_RUN','created_at':time.time()},[(a['claim_id'],'protocol_checks')])
 def publication_groups(self,versions,mappings):
  groups=[]
  for ids in [v['ids'] for v in versions if v['provider'] in ('pubmed','pmc')]+[x['ids'] for x in mappings]:
   keys={k+':'+str(v).lower() for k,v in ids.items() if k in ('pmid','pmcid','doi')};overlap=[g for g in groups if g&keys]
   for group in overlap:keys|=group;groups.remove(group)
   if keys:groups.append(keys)
  return [sorted(x) for x in groups]
 def report(self,c,a):
  p=self.context(c);task=self.task(p,a['task_id']);queries=[x for x in self.facts.list(p,'SearchRun') if x['task_id']==task['id']];qids={x['id'] for x in queries};versions=[x for x in self.facts.list(p,'SourceVersion') if x['query_id'] in qids];claims=[x for x in self.facts.list(p,'ClaimRevision') if x['task_id']==task['id']];ids={x['id'] for x in claims};reviews=[x for x in self.facts.list(p,'ReviewRecord') if x['claim_id'] in ids];mappings=[x for x in self.facts.list(p,'IdentifierMapping') if x['query_id'] in qids]
  # Explicit report selection can include cached versions acquired by an earlier task.
  for ident in [*a.get('source_version_ids',[]),*[ident for q in queries for ident in q.get('cached_source_version_ids',[])]]:
   v=self.facts.get(p,ident,'SourceVersion')
   if v['id'] not in {x['id'] for x in versions}:versions.append(v)
  groups=self.publication_groups(versions,mappings)
  version_ids={v['id'] for v in versions};entities=[x for x in self.facts.list(p,'EntityResolution') if any(v['source_version_id'] in version_ids for v in x['candidates'])]
  model_live=any(x['proposer']['mode']=='LIVE_DEEPSEEK' for x in claims);review_live=any(x['mode']=='LIVE_MODEL_REVIEW' for x in reviews)
  lines=['# 公共证据与合成计算研究记录','',f'排版：确定性模板；MODEL_LIVE_TEST: {"RUN" if model_live else "NOT_RUN"}；LLM_REVIEWER_LIVE: {"RUN" if review_live else "NOT_RUN"}。模型参与不等于科学验证。','引用完整性、结构/数字一致性、语义支持与计算复现分别记录；未评估主张不标为已验证。','',f'研究问题：{md(task["question"])}',f'计划：{task["id"]}；revision {task["revision"]}；范围：{md(canonical(task["scope"]))}','', '## 公共文献证据（PUBLIC_LITERATURE）','',f'本次来源版本 {len(versions)}；基于明确 PMID/PMCID/DOI 关系归并的论文组 {len(groups)}；蛋白注释不是额外独立实验。','检索仅覆盖登记查询与页数；未找到不等于全球首次。NLM 不拥有所有摘要版权；出版者/作者条款仍适用。','']
  for q in queries:lines.append(f'- 查询 {q["id"]}：{q["provider"]}/{q["operation"]}；{q["status"]}；cache_hit={q["cache_hit"]}；模式={q["test_mode"]}；页={q["page"]}；截断={q["truncated"]}；时间={q["ended_at"]}')
  lines+=['','### 实体与消歧','','| 查询 / 状态 | 名称空间 / 主标识 | 物种 | gene / 别名 | 蛋白与isoform关系 |','|---|---|---|---|---|']
  for entity in entities:
   for candidate in entity['candidates']:lines.append('| '+md(entity['query'])+' / '+entity['status']+' | UniProtKB / '+candidate['accession']+' | '+str(candidate['taxon'])+' | '+md(', '.join(candidate['gene_symbols']+candidate['aliases']))+' | '+md(canonical(candidate['isoforms']))+'；gene不等于唯一protein/isoform |')
  if not entities:lines.append('| 本报告未登记实体消歧 | UNKNOWN | UNKNOWN | UNKNOWN | 不自动补造 |')
  lines += ['', '### 来源与内容覆盖','']
  for v in versions:
   lines += [f'- [{md(v["title"])}]({v["url"]})；版本 {v["id"]}；标识 {canonical(v["ids"])}；来源版本 {canonical(v["source_version"])}；许可 {v["license"]["id"]}；获取 {v["retrieved_coverage"]}，保留 {v["retained_coverage"]}。撤稿/更正状态：{v["status"]}；未检查原图和补充材料。']
  lines += ['', '### 候选主张、分歧与审查边界','']
  for claim in claims:
   lines += [f'- {claim["id"]} / {claim["category"]} / revision {claim["revision"]}：{md(claim["text"])}；语义支持 NOT_ASSESSED；verified=false。']
   for relation in claim['relations']:
    e=self.facts.get(p,relation['evidence_id'],'EvidenceSpan');self.inspect_span(p,e);lines.append(f'  - 提议关系 {relation["relation"]}：{e["id"]}；定位 {e["locator"]}；覆盖 {e["coverage"]}；字节 hash {e["text_sha256"]}。关系是登记提议，不是语义认证。')
  for review in reviews:lines.append(f'- 审查 {review["id"]}：{review["mode"]}；{canonical(review.get("structural_numeric_consistency",[]))}；语义 {review["semantic_support"]["status"]}。')
  lines += ['', '## 合成计算演示（SYNTHETIC_COMPUTE）','', '公共来源与合成数值是不同证据分区；合成均值差不能验证 TP53、疾病或任何真实机制。']
  compute=[]
  for ident in a.get('run_ids',[]):
   run=self.store.run(p,ident);report=self.b.report(c,{'run_id':ident});compute.append({'run_id':ident,'report_id':report['id'],'recipe_id':run['recipe_id'],'artifact_ids':[x['id'] for x in run['artifacts']]});lines.extend(['',report['markdown']])
  if not compute:lines.append('本报告没有执行计算；不为纯检索问题启动内核。')
  lines += ['', '## 未知与下一步','', '- 模型审查仅以本报告所列 ReviewRecord 为依据；未列出的主张保持未评估。模型意见不替代专家或独立实验验证。','- 人类/物种/体系与条件不能从标题补造；明确歧义后再扩展检索。','- 如需新代码，仅形成待审草案；当前只允许已审核合成 recipe。','- SQLite 历史辅助失败根因 UNKNOWN；本机系统只读 WAL/no-sidecar 条件已重现，产品固定连接库检查通过。','- 真实数据、任意生成代码、硬内存/OOM、远程与跨平台仍未验证。']
  markdown='\n'.join(lines)+'\n';blob=self.store.blob(markdown.encode());links=[(task['id'],'reports'),*[(v['id'],'cites') for v in versions],*[(x['id'],'includes') for x in claims+reviews]]
  record=self.facts.put(p,'ReportVersion',{'task_id':task['id'],'source_version_ids':[v['id'] for v in versions],'entity_resolution_ids':[x['id'] for x in entities],'claim_ids':[x['id'] for x in claims],'review_ids':[x['id'] for x in reviews],'publication_groups':groups,'compute_references':compute,'content':blob,'generator':'SCRIPTED_CHINESE_TEMPLATE_NO_MODEL','MODEL_LIVE_TEST':'RUN' if model_live else 'NOT_RUN','LLM_REVIEWER_LIVE':'RUN' if review_live else 'NOT_RUN','semantic_support':'NOT_ASSESSED','created_at':time.time()},links+[(x['id'],'resolves') for x in entities]);return {**record,'markdown':markdown}
 def history(self,c,a):
  p=self.context(c);records=self.facts.list(p)
  if a.get('record_id'):
   record=self.facts.get(p,a['record_id'])
   if record['kind']=='ReportVersion':return {**record,'markdown':self.store.bytes(record['content']).decode()}
   return record
  return {'records':records,'policy':self.policy,'public_api_budget':self.budget.summary(),'auto_network':False,'auto_model':False,'auto_compute':False}
 async def dispatch(self,op,c,a,cancel):
  if op=='research_plan':return self.plan(c,a)
  if op=='research_query':return await self.query(c,a,cancel)
  if op=='research_entity':return self.entity(c,a)
  if op=='research_evidence':return self.evidence(c,a)
  if op=='research_claim':return self.claim(c,a)
  if op=='research_review':return self.review(c,a)
  if op=='research_reviewer_bundle':return self.reviewer_bundle(c,a)
  if op=='research_reviewer_commit':return self.reviewer_commit(c,a)
  if op=='research_report':return self.report(c,a)
  if op=='research_history':return self.history(c,a)
  raise ScienceError('SCIENCE_RESEARCH_OPERATION_DENIED')
