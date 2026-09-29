"""Independent narrow parsers for approved public APIs; source text is never executable."""
import hashlib,json,re,xml.etree.ElementTree as ET
from public_http import PublicError,build_url

PARSER_VERSION='science-public-parsers/3.0.0'
GENES={'TP53','BRCA1','MAPK1'}
FIELDS='accession,id,protein_name,gene_names,organism_id,organism_name,reviewed'

def clean(value,maximum=65536):
 if not isinstance(value,str) or len(value)>maximum:raise PublicError('SCHEMA_CHANGED','invalid or oversized text')
 return ' '.join(value.split())

def bounded_json(body):
 try:obj=json.loads(body)
 except (ValueError,UnicodeError) as e:raise PublicError('SCHEMA_CHANGED','invalid JSON') from e
 count=0
 def walk(x,depth=0):
  nonlocal count
  count+=1
  if depth>32 or count>200000:raise PublicError('LIMIT_REACHED','JSON complexity limit')
  if isinstance(x,str) and len(x)>200000:raise PublicError('LIMIT_REACHED','JSON string limit')
  if isinstance(x,dict):
   for k,v in x.items():walk(k,depth+1);walk(v,depth+1)
  elif isinstance(x,list):
   if len(x)>10000:raise PublicError('LIMIT_REACHED','JSON list limit')
   for v in x:walk(v,depth+1)
 walk(obj);return obj

def bounded_xml(body):
 if len(body)>5*1024*1024:raise PublicError('LIMIT_REACHED','XML bytes')
 # Official external PUBLIC DTD declaration may occur, but is never fetched.
 # Internal subsets/entities are refused before ElementTree can expand them.
 if re.search(br'<!ENTITY|<!DOCTYPE[^>]*\[',body,re.I):raise PublicError('POLICY_DENIED','XML entity/subset refused')
 body=re.sub(br'<!DOCTYPE\s+[^>]*>',b'',body,flags=re.I)
 try:root=ET.fromstring(body)
 except (ET.ParseError,ValueError) as e:raise PublicError('SCHEMA_CHANGED','invalid XML') from e
 count=0
 def walk(node,depth=0):
  nonlocal count
  count+=1
  if count>50000 or depth>64 or len(node.text or '')>200000:raise PublicError('LIMIT_REACHED','XML complexity')
  node.tag=node.tag.split('}')[-1]
  for child in node:walk(child,depth+1)
 walk(root);return root

def text(node):return clean(''.join(node.itertext())) if node is not None else ''
def words_excerpt(value,n=25):return ' '.join(value.split()[:n])
def canonical_id(kind,value):
 value=clean(str(value),256)
 if kind=='doi':
  value=re.sub(r'^https?://(?:dx\.)?doi\.org/','',value,flags=re.I).lower()
  if not re.fullmatch(r'10\.\d{4,9}/[^\s<>"\\]+',value):raise PublicError('SCHEMA_CHANGED','invalid DOI')
 elif kind=='pmid' and not re.fullmatch(r'\d{1,10}',value):raise PublicError('SCHEMA_CHANGED','invalid PMID')
 elif kind=='pmcid':
  value=value.upper()
  if not re.fullmatch(r'PMC\d{1,10}',value):raise PublicError('SCHEMA_CHANGED','invalid PMCID')
 return value

def pmid_search(body):
 obj=bounded_json(body);r=obj.get('esearchresult') if isinstance(obj,dict) else None
 if not isinstance(r,dict) or not isinstance(r.get('idlist'),list) or 'count' not in r:raise PublicError('SCHEMA_CHANGED','missing esearch contract')
 ids=[canonical_id('pmid',x) for x in r['idlist']]
 if len(ids)>20:raise PublicError('LIMIT_REACHED','too many returned PubMed IDs')
 return {'ids':ids,'total':int(r['count']),'query_translation':r.get('querytranslation','UNKNOWN'),'warnings':r.get('warninglist',{}),'source_records':[]}

def pmid_fetch(body):
 root=bounded_xml(body)
 if root.tag!='PubmedArticleSet':raise PublicError('SCHEMA_CHANGED','missing PubmedArticleSet')
 result=[]
 for article in root.findall('PubmedArticle'):
  citation=article.find('MedlineCitation');item=citation.find('Article') if citation is not None else None
  if item is None:raise PublicError('SCHEMA_CHANGED','missing article')
  pmid=canonical_id('pmid',text(citation.find('PMID')));title=text(item.find('ArticleTitle'))
  if not title:raise PublicError('SCHEMA_CHANGED','missing title')
  ids={'pmid':pmid}
  for node in article.findall('.//ArticleIdList/ArticleId'):
   kind={'pubmed':'pmid','pmc':'pmcid','doi':'doi'}.get(node.get('IdType'))
   if kind:ids[kind]=canonical_id(kind,text(node))
  blocks=[]
  for i,node in enumerate(item.findall('Abstract/AbstractText')):
   full=text(node);snippet=words_excerpt(full)
   blocks.append({'locator':f'/PubmedArticleSet/PubmedArticle[PMID={pmid}]/MedlineCitation/Article/Abstract/AbstractText[{i+1}]','label':node.get('Label') or 'Abstract','text':snippet,'full_text_sha256':hashlib.sha256(full.encode()).hexdigest(),'coverage':'ABSTRACT_EXCERPT','retention':'local minimal excerpt; abstract copyright may belong to author/publisher'})
  types=[text(x) for x in item.findall('PublicationTypeList/PublicationType')]
  relations=[{'type':x.get('RefType','UNKNOWN'),'pmid':text(x.find('PMID')) or None,'note':text(x.find('Note'))} for x in citation.findall('CommentsCorrectionsList/CommentsCorrections')]
  status='RETRACTED' if 'Retracted Publication' in types else 'CORRECTION_NOTICE' if any('Erratum' in x for x in types) else 'UNKNOWN'
  result.append({'provider':'pubmed','canonical_id':'pmid:'+pmid,'ids':ids,'title':title,'url':f'https://pubmed.ncbi.nlm.nih.gov/{pmid}/','source_version':{'citation_version':citation.find('PMID').get('Version','UNKNOWN'),'revised_date':text(citation.find('DateRevised')) or 'UNKNOWN'},'published':text(item.find('Journal/JournalIssue/PubDate')) or 'UNKNOWN','indexed':text(citation.find('DateCompleted')) or 'UNKNOWN','publication_types':types,'status':status,'status_relations':relations,'license':{'id':'UNKNOWN','retention':'metadata and <=25-word excerpt per abstract section; no redistribution in product'},'retrieved_coverage':'ABSTRACT' if blocks else 'METADATA_ONLY','retained_coverage':'ABSTRACT_EXCERPTS' if blocks else 'METADATA_ONLY','blocks':blocks or [{'locator':f'/PubmedArticleSet/PubmedArticle[PMID={pmid}]/MedlineCitation/Article/ArticleTitle','text':title,'coverage':'METADATA_ONLY'}],'taxon':'UNKNOWN','annotation_evidence':[]})
 if len(result)>20:raise PublicError('LIMIT_REACHED','too many PubMed records')
 return {'source_records':result,'ids':[x['ids']['pmid'] for x in result]}

def pmc_mapping(body):
 obj=bounded_json(body)
 if not isinstance(obj,dict) or not isinstance(obj.get('records'),list):raise PublicError('SCHEMA_CHANGED','missing ID converter records')
 out=[]
 for value in obj['records']:
  ids={k:canonical_id(k,value[k]) for k in ('pmid','pmcid','doi') if value.get(k)}
  if ids:out.append({'ids':ids,'versions':value.get('versions',[]),'status':value.get('status','OK'),'mapping_basis':'PMC official ID converter explicit relation'})
 return {'mappings':out,'source_records':[],'ids':[x['ids'].get('pmcid') for x in out]}

def license_of(article):
 for node in article.findall('.//permissions/license'):
  href=next((v for k,v in node.attrib.items() if k.endswith('href')),None)
  if href and re.fullmatch(r'https?://creativecommons\.org/licenses/by/(?:1\.0|2\.0|2\.5|3\.0|4\.0)/?',href):return {'id':'CC-BY-'+href.rstrip('/').split('/')[-1],'url':href.replace('http:','https:'),'text':text(node),'fulltext_allowed':True,'attribution_required':True}
  if href and re.fullmatch(r'https?://creativecommons\.org/publicdomain/zero/1\.0/?',href):return {'id':'CC0-1.0','url':href.replace('http:','https:'),'text':text(node),'fulltext_allowed':True}
 return {'id':'UNKNOWN','fulltext_allowed':False,'retention':'metadata only until explicit compatible article license known'}

def pmc_article(body,full=False):
 root=bounded_xml(body);error=root.find('error')
 if error is not None:raise PublicError('NOT_FOUND' if error.get('code')=='idDoesNotExist' else 'CONTENT_RESTRICTED',text(error)[:200])
 node=root.find('.//article')
 if node is None:raise PublicError('SCHEMA_CHANGED','missing JATS article')
 meta=node.find('front/article-meta')
 if meta is None:raise PublicError('SCHEMA_CHANGED','missing JATS metadata')
 ids={}
 for x in meta.findall('article-id'):
  kind={'pmc':'pmcid','pmcid':'pmcid','pmid':'pmid','doi':'doi'}.get(x.get('pub-id-type'))
  if kind:
   value=text(x)
   if kind=='pmcid' and value.isdigit():value='PMC'+value
   ids[kind]=canonical_id(kind,value)
 if 'pmcid' not in ids:
  identifier=text(root.find('.//header/identifier'));m=re.fullmatch(r'oai:pubmedcentral.nih.gov:(\d+)',identifier)
  if m:ids['pmcid']='PMC'+m[1]
 if 'pmcid' not in ids:raise PublicError('SCHEMA_CHANGED','missing PMCID')
 title=text(meta.find('title-group/article-title'));license=license_of(node)
 if full and not license.get('fulltext_allowed'):raise PublicError('CONTENT_RESTRICTED','fulltext license not in approved subset')
 blocks=[]
 if full:
  for i,p in enumerate(node.findall('.//body//p')):
   value=text(p)
   if value:blocks.append({'locator':f'/article/body//p[{i+1}]','xml_id':p.get('id'),'text':value,'coverage':'FULLTEXT_PARAGRAPH'})
   if len(blocks)>=300:break
 else:
  blocks=[{'locator':'/article/front/article-meta/title-group/article-title','text':title,'coverage':'METADATA_ONLY'}]
 if full and not blocks:raise PublicError('SCHEMA_CHANGED','no fulltext paragraphs')
 state='RETRACTION_NOTICE' if node.get('article-type')=='retraction' else 'CORRECTION_NOTICE' if node.get('article-type')=='correction' else 'UNKNOWN'
 relations=[{'type':x.get('related-article-type','UNKNOWN'),'reference':next((v for k,v in x.attrib.items() if k.endswith('href')),None)} for x in meta.findall('related-article')]
 record={'provider':'pmc','canonical_id':'pmcid:'+ids['pmcid'],'ids':ids,'title':title,'url':'https://pmc.ncbi.nlm.nih.gov/articles/'+ids['pmcid']+'/','source_version':{'oai_datestamp':text(root.find('.//header/datestamp')) or 'UNKNOWN','article_version':text(meta.find('article-version')) or 'UNKNOWN'},'published':[text(x) for x in meta.findall('pub-date')],'indexed':'UNKNOWN','license':license,'status':state,'status_relations':relations,'retrieved_coverage':'FULLTEXT_XML' if full else 'FRONT_MATTER','retained_coverage':'BOUNDED_BODY_PARAGRAPHS' if full else 'METADATA_ONLY','blocks':blocks,'taxon':'UNKNOWN','annotation_evidence':[],'figures_consumed':False,'supplements_consumed':False}
 return {'source_records':[record],'ids':[ids['pmcid']]}

def uniprot_entry(obj,headers=None):
 if not isinstance(obj,dict) or not isinstance(obj.get('primaryAccession'),str) or not isinstance(obj.get('organism'),dict) or 'taxonId' not in obj['organism'] or not isinstance(obj.get('entryType'),str):raise PublicError('SCHEMA_CHANGED','invalid UniProt entry')
 acc=obj['primaryAccession'];description=obj.get('proteinDescription',{});recommended=description.get('recommendedName') or next(iter(description.get('submissionNames',[])),{});name=recommended.get('fullName',{}).get('value') or obj.get('uniProtkbId',acc)
 genes=[];aliases=[]
 for g in obj.get('genes',[]):
  if 'geneName' in g:genes.append(g['geneName']['value'])
  aliases.extend(x['value'] for x in g.get('synonyms',[]))
 blocks=[];annotations=[];isoforms=[]
 for i,c in enumerate(obj.get('comments',[])):
  if c.get('commentType')=='FUNCTION':
   for j,t in enumerate(c.get('texts',[])):
    value=clean(t.get('value',''));evidence=t.get('evidences',[]);annotations.extend(evidence)
    blocks.append({'locator':f'/comments/{i}/texts/{j}/value','text':value,'coverage':'ANNOTATION','annotation_evidence':evidence})
  if c.get('commentType')=='ALTERNATIVE PRODUCTS':
   for v in c.get('isoforms',[]):isoforms.append({'ids':v.get('isoformIds',[]),'name':v.get('name',{}).get('value'),'relation':'isoform_of:'+acc})
 if not blocks:blocks=[{'locator':'/primaryAccession','text':acc,'coverage':'METADATA_ONLY'}]
 return {'provider':'uniprot','canonical_id':'uniprot:'+acc,'ids':{'uniprot':acc},'title':clean(name),'url':'https://www.uniprot.org/uniprotkb/'+acc+'/entry','namespace':'UniProtKB','entity_type':'protein','taxon':int(obj['organism']['taxonId']),'organism':obj['organism'].get('scientificName','UNKNOWN'),'gene_symbols':genes,'aliases':aliases,'isoforms':isoforms,'reviewed':obj['entryType']=='UniProtKB reviewed (Swiss-Prot)','annotation_evidence':annotations,'source_version':{**obj.get('entryAudit',{}),'release':(headers or {}).get('x-uniprot-release','UNKNOWN'),'release_date':(headers or {}).get('x-uniprot-release-date','UNKNOWN')},'license':{'id':'CC-BY-4.0','url':'https://www.uniprot.org/help/license','attribution':'UniProt Consortium','fulltext_allowed':False},'published':'NOT_APPLICABLE','indexed':obj.get('entryAudit',{}).get('lastAnnotationUpdateDate','UNKNOWN'),'status':'ANNOTATION_NOT_EXPERIMENTAL_PROOF','status_relations':[],'retrieved_coverage':'ENTRY_JSON','retained_coverage':'SELECTED_ANNOTATIONS_AND_ENTITY_METADATA','blocks':blocks[:30]}

def uniprot(body,headers=None,search=False):
 obj=bounded_json(body)
 if search:
  if not isinstance(obj,dict) or not isinstance(obj.get('results'),list):raise PublicError('SCHEMA_CHANGED','missing UniProt results')
  if len(obj['results'])>20:raise PublicError('LIMIT_REACHED','UniProt entry count')
  entries=[uniprot_entry(x,headers) for x in obj['results']]
 else:entries=[uniprot_entry(obj,headers)]
 return {'source_records':entries,'ids':[x['ids']['uniprot'] for x in entries],'next_link_header':(headers or {}).get('link'),'total':(headers or {}).get('x-total-results','UNKNOWN')}

def parse(operation,body,headers=None):
 if operation=='pubmed.search':return pmid_search(body)
 if operation=='pubmed.fetch':return pmid_fetch(body)
 if operation=='pmc.map':return pmc_mapping(body)
 if operation=='pmc.metadata':return pmc_article(body)
 if operation=='pmc.fulltext':return pmc_article(body,True)
 if operation=='uniprot.search':return uniprot(body,headers,True)
 if operation=='uniprot.fetch':return uniprot(body,headers)
 raise PublicError('POLICY_DENIED','parser operation unknown')

def request_spec(provider,operation,args):
 if operation not in {'pubmed':{'search','fetch'},'pmc':{'map','metadata','fulltext'},'uniprot':{'search','fetch'}}.get(provider,set()):raise PublicError('POLICY_DENIED','provider operation pair denied')
 if operation=='search':
  gene=args.get('gene','TP53').upper()
  if gene not in GENES:raise PublicError('POLICY_DENIED','Phase3A public query catalog only TP53/BRCA1/MAPK1')
  size=args.get('page_size',10);page=args.get('page',0);taxon=args.get('taxon')
  if type(size)!=int or not 1<=size<=20 or type(page)!=int or not 0<=page<3:raise PublicError('LIMIT_REACHED','page cap')
  if taxon is not None and (type(taxon)!=int or taxon not in (9606,10090)):raise PublicError('POLICY_DENIED','approved public species only')
  if provider=='pubmed':
   query=gene+'[Title]'+(' AND humans[MeSH Terms]' if taxon==9606 else ' AND mice[MeSH Terms]' if taxon==10090 else '')
   op='pubmed.search';params={'db':'pubmed','term':query,'retmode':'json','retmax':size,'retstart':page*size,'sort':'pub date','tool':'dsh_lab_science'}
  elif provider=='uniprot':
   query='gene_exact:'+gene+(f' AND organism_id:{taxon}' if taxon else '')
   op='uniprot.search';params={'query':query,'format':'json','size':size,'fields':FIELDS}
   if page:raise PublicError('POLICY_DENIED','Use registered continuation token for UniProt pages')
  else:raise PublicError('POLICY_DENIED','provider has no search operation')
  return op,build_url(op,params),params
 identifier=args.get('identifier','')
 if provider=='pubmed':
  identifier=canonical_id('pmid',identifier);op='pubmed.fetch';params={'db':'pubmed','id':identifier,'retmode':'xml','rettype':'abstract','tool':'dsh_lab_science'}
 elif provider=='pmc':
  if operation=='map':
   if not re.fullmatch(r'(?:PMC\d{1,10}|\d{1,10}|10\.\d{4,9}/[^\s<>"\\]{1,180})',identifier):raise PublicError('POLICY_DENIED','mapping ID denied')
   op='pmc.map';params={'ids':identifier,'format':'json','versions':'yes','tool':'dsh_lab_science'}
  else:
   identifier=canonical_id('pmcid',identifier);op='pmc.fulltext' if operation=='fulltext' else 'pmc.metadata';params={'verb':'GetRecord','identifier':'oai:pubmedcentral.nih.gov:'+identifier[3:],'metadataPrefix':'pmc' if operation=='fulltext' else 'pmc_fm'}
 elif provider=='uniprot':
  op='uniprot.fetch';return op,build_url(op,accession=identifier),{'accession':identifier}
 else:raise PublicError('POLICY_DENIED','provider denied')
 return op,build_url(op,params),params
