"""Additive research contract; persistent kernel receipt v2 is deliberately untouched."""
import json,pathlib
R=pathlib.Path(__file__).resolve().parents[2]
required={
'ResearchTask':['question','scope','revision','steps','budget','stop_conditions','planner'],
'SearchRun':['task_id','provider','operation','status','attempts','cache_hit','response_bytes','parser_version','started_at','ended_at'],
'SourceRecord':['provider','canonical_id'],
'SourceVersion':['source_id','query_id','ids','content','response_sha256','parser_version','retrieved_coverage','retained_coverage','license','blocks','source_version'],
'IdentifierMapping':['ids','query_id','mapping_basis'],
'EntityResolution':['query','status','candidates','selected','gene_is_not_unique_protein_or_isoform'],
'EvidenceSpan':['origin','locator','text','text_sha256','content_sha256','coverage','parser_version','consumed_coverage'],
'ClaimRevision':['task_id','text','category','scope','relations','proposer','revision','semantic_support','verified'],
'ReviewRecord':['claim_id','mode','semantic_support','verified','LLM_REVIEWER_LIVE'],
'ReportVersion':['task_id','source_version_ids','claim_ids','review_ids','compute_references','content','MODEL_LIVE_TEST','LLM_REVIEWER_LIVE','semantic_support']}
s={'$schema':'https://json-schema.org/draft/2020-12/schema','$id':'https://dsh-lab-science.invalid/schemas/science-research-v3.schema.json','title':'Local immutable research facts 3.0; no model semantic certificate','type':'object','required':['id','project_id','kind','schema_version'],'properties':{'id':{'type':'string','minLength':1},'project_id':{'type':'string','minLength':1},'kind':{'enum':list(required)},'schema_version':{'const':'3.0'},'verified':{'const':False},'MODEL_LIVE_TEST':{'const':'NOT_RUN'},'LLM_REVIEWER_LIVE':{'const':'NOT_RUN'}},'allOf':[{'if':{'properties':{'kind':{'const':k}}},'then':{'required':v}} for k,v in required.items()]}
s['allOf'] += [{'if':{'properties':{'kind':{'const':'ClaimRevision'}}},'then':{'properties':{'semantic_support':{'const':'NOT_ASSESSED'},'category':{'enum':['OBSERVED','COMPUTED','LITERATURE','INFERENCE','HYPOTHESIS','USER_SUPPLIED']},'relations':{'type':'array','maxItems':20,'items':{'type':'object','required':['evidence_id','relation'],'properties':{'evidence_id':{'type':'string'},'relation':{'enum':['supports','contradicts','background','limits']}},'additionalProperties':False}}}}},{'if':{'properties':{'kind':{'const':'ReviewRecord'}}},'then':{'properties':{'semantic_support':{'type':'object','required':['status'],'properties':{'status':{'enum':['NOT_ASSESSED','NEEDS_REVIEW']}}}}}}]
for p in [R/'schemas/science-research-v3.schema.json',R/'packages/dsh-lab-science/schemas/science-research-v3.schema.json']:p.write_text(json.dumps(s,indent=2)+'\n')
print('Generated additive research schema; v2 unchanged')
