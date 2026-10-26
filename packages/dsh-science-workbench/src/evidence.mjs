import { fail, bounded, hash } from './store.mjs';
import { schemas,validate,evidenceDefaults } from './contracts.mjs';
export const splitPair=(text,i)=>i>0&&i<text.length&&text.charCodeAt(i-1)>=0xD800&&text.charCodeAt(i-1)<=0xDBFF&&text.charCodeAt(i)>=0xDC00&&text.charCodeAt(i)<=0xDFFF;
export function textWindow(text,{offset=0,limit=12000}={}) {
  if(typeof text!=='string'||!Number.isSafeInteger(offset)||offset<0||offset>text.length||splitPair(text,offset))fail('SCIENCE_ARTIFACT_OFFSET_INVALID');
  if(!Number.isSafeInteger(limit)||limit<2||limit>24000)fail('SCIENCE_ARTIFACT_LIMIT_INVALID');
  let end=Math.min(text.length,offset+limit);if(splitPair(text,end))end--;
  return {preview:text.slice(offset,end),range:{start:offset,end,unit:'UTF16_CODE_UNIT'},offsetUnit:'UTF16_CODE_UNIT',totalUnits:text.length,nextOffset:end<text.length?end:null,eof:end===text.length,partial:offset>0||end<text.length,truncated:offset>0||end<text.length};
}
export function readArtifact(store,scope,{id,offset,limit},config=evidenceDefaults) {
  const a=store.get(id,scope.project,'artifact');const text=/^(text\/|application\/(json|xml|.*\+xml))/.test(a.mediaType);
  const external=a.storage?.kind==='external';
  const result={artifact:a,artifactId:a.id,sha256:a.sha256,download:`/science?session=${encodeURIComponent(scope.session)}&artifact=${a.id}`,...(text?textWindow(store.readArtifactBytes(a,{maxBytes:external?1024*1024:32*1024*1024}).toString('utf8'),{offset,limit:limit??config.textWindowUnits}):{preview:null,visualInspection:'NOT_RUN'})};
  if(external){if(!text)store.verifyArtifact(a);Object.assign(result,{contentCoverage:text?'FIRST_1MB_PREFIX_ONLY':'HASH_VERIFIED_BINARY_NOT_INSPECTED',partial:true,truncated:true,eof:false,totalUnits:null,readHint:'Create a bounded derived artifact for content beyond the prefix; download returns the external reference manifest.'});}
  if(text)store.create('context-delivery',scope,{artifactId:a.id,sha256:a.sha256,range:result.range,status:'PASSAGE_DELIVERED'});
  return result;
}
export function findText(text,{needle,cursor=0,maxMatches=20,contextUnits=200,caseSensitive=true}) {
  bounded(needle,1000);if(!needle||!Number.isSafeInteger(cursor)||cursor<0||cursor>text.length||splitPair(text,cursor)||!Number.isInteger(maxMatches)||maxMatches<1||maxMatches>100||!Number.isInteger(contextUnits)||contextUnits<0||contextUnits>2000)fail('SCIENCE_FIND_ARGUMENT_INVALID');
  // Compare each original window; Unicode case folding never changes the returned indices.
  const matches=[];let i=cursor;
  for(;i<=text.length-needle.length;i++)if(!splitPair(text,i)&&!splitPair(text,i+needle.length)&&(caseSensitive?text.slice(i,i+needle.length)===needle:text.slice(i,i+needle.length).toLowerCase()===needle.toLowerCase())) {
    let start=Math.max(0,i-contextUnits),end=Math.min(text.length,i+needle.length+contextUnits);if(splitPair(text,start))start--;if(splitPair(text,end))end++;
    matches.push({start:i,end:i+needle.length,quote:text.slice(i,i+needle.length),context:text.slice(start,end),contextRange:{start,end,unit:'UTF16_CODE_UNIT'}});
    if(matches.length===maxMatches){i++;break;}
  }
  if(splitPair(text,i))i++;
  return {matches,nextCursor:i<=text.length-needle.length?i:null,offsetUnit:'UTF16_CODE_UNIT'};
}
export function findArtifact(store,scope,args) {
  const a=store.get(args.id,scope.project,'artifact');if(!/^(text\/|application\/(json|xml|.*\+xml))/.test(a.mediaType))fail('SCIENCE_FIND_TEXT_REQUIRED');
  if(a.storage?.kind==='external')fail('SCIENCE_EXTERNAL_TEXT_SEARCH_REQUIRES_BOUNDED_DERIVED_ARTIFACT');
  const result={artifactId:a.id,sha256:a.sha256,...findText(store.readBlob(a.sha256).toString('utf8'),args)};
  for(const m of result.matches)store.create('context-delivery',scope,{artifactId:a.id,sha256:a.sha256,range:m.contextRange,status:'PASSAGE_DELIVERED'});
  return result;
}
const decode=t=>t.replace(/&(#x[\da-f]+|#\d+|amp|lt|gt|quot|apos);/gi,(_,v)=>v[0]==='#'?String.fromCodePoint(v[1].toLowerCase()==='x'?parseInt(v.slice(2),16):Number(v.slice(1))):({amp:'&',lt:'<',gt:'>',quot:'"',apos:"'"}[v]));
// Non-validating bounded XML parser: no DTD/entity expansion, no URL or filesystem access.
export function parseXML(input) {
  if(/<!ENTITY|<!DOCTYPE[^>]*\[/i.test(input))fail('SCIENCE_XML_ENTITY_DENIED');
  const root={name:'root',children:[]},stack=[root];
  const tokens=input.replace(/<!DOCTYPE[^>]*>/gi,'').match(/<!--[\s\S]*?-->|<!\[CDATA\[[\s\S]*?\]\]>|<[^>]+>|[^<]+/g)??[];
  for(const t of tokens) {
    if(t.startsWith('<?')||t.startsWith('<!--'))continue;
    if(t.startsWith('<![CDATA[')){stack.at(-1).children.push(t.slice(9,-3));continue;}
    if(t.startsWith('</')){if(stack.length===1||stack.at(-1).name!==t.slice(2,-1).trim())fail('SCIENCE_XML_PARSE_FAILED');stack.pop();}
    else if(t.startsWith('<')){const name=t.match(/^<([\w:.-]+)/)?.[1];if(!name||stack.length>200)fail('SCIENCE_XML_PARSE_FAILED');const node={name,children:[],attrs:t};stack.at(-1).children.push(node);if(!t.endsWith('/>'))stack.push(node);}
    else {if(/&(?!(?:#x[\da-f]+|#\d+|amp|lt|gt|quot|apos);)/i.test(t))fail('SCIENCE_XML_ENTITY_DENIED');stack.at(-1).children.push(decode(t));}
  }
  if(stack.length!==1)fail('SCIENCE_XML_PARSE_FAILED');return root;
}
const nodes=(n,name)=>typeof n==='string'?[]:[...(n.name===name?[n]:[]),...n.children.flatMap(c=>nodes(c,name))];
const txt=n=>typeof n==='string'?n:(['p','title','sec','AbstractText','fig','caption'].includes(n.name)?'\n':'')+n.children.map(txt).join('')+(['p','title','sec','AbstractText','fig','caption'].includes(n.name)?'\n':'');
const publicationStatus=types=>({correction:types.includes('Published Erratum')?'CORRECTION_NOTICE':'NOT_CHECKED',retraction:types.includes('Retracted Publication')?'RETRACTED_PUBTYPE':types.includes('Retraction of Publication')?'RETRACTION_NOTICE':'NOT_CHECKED',preprint:types.includes('Preprint')?'PREPRINT_PUBTYPE':'NOT_CHECKED'});
const first=(n,name)=>nodes(n,name).map(txt)[0]??'';
export function parseSources(body,mediaType,provenance={}) {
  if(body.trim().startsWith('<')) {
    const root=parseXML(body);if(nodes(root,'html').length)fail('SCIENCE_SOURCE_HTML_ERROR');
    const pub=nodes(root,'PubmedArticle'),jats=nodes(root,'article');const rows=pub.length?pub:jats;
    if(!rows.length)fail('SCIENCE_SOURCE_FORMAT_UNSUPPORTED');
    return rows.map(n=> {
      const full=!pub.length;const idNodes=nodes(n,full?'article-id':'ArticleId');const id=type=>idNodes.find(x=>new RegExp(`(?:pub-id-type|IdType)=["']${type}["']`,'i').test(x.attrs));
      const title=first(n,full?'article-title':'ArticleTitle');
      const identity={pmid:first(n,'PMID')|| (id('pmid')?txt(id('pmid')):null),pmcid:id('pmc')?txt(id('pmc')):null,doi:id('doi')?txt(id('doi')):null,title,authors:nodes(n,full?'contrib':'Author').map(txt),year:first(n,'Year')||first(n,'year'),originalSource:provenance};
      const parts=full?[...nodes(n,'abstract'),...nodes(n,'body'),...nodes(n,'back')]:nodes(n,'Abstract');
      const supplements=nodes(n,'supplementary-material').map(x=>({title:first(x,'label')||'Supplement',href:x.attrs.match(/(?:xlink:)?href=["']([^"']+)["']/)?.[1]??null}));
      const text=[title,...parts.map(txt),...supplements.filter(x=>x.href).map(x=>`Supplement pointer: ${x.href}`)].join('\n\n');
      const sections=[...supplements];for(const section of nodes(n,full?'sec':'AbstractText')){const quote=txt(section),start=text.indexOf(quote);if(start>=0)sections.push({title:first(section,'title')||'Abstract',start,end:start+quote.length});}
      return {identity,text,sections,publicationStatus:publicationStatus(nodes(n,'PublicationType').map(txt)),level:full&&nodes(n,'body').length?'FULLTEXT':parts.length?'ABSTRACT':'METADATA'};
    });
  }
  if(mediaType==='application/json') {
    let v;try{v=JSON.parse(body);}catch{fail('SCIENCE_SOURCE_JSON_INVALID');}
    if(Array.isArray(v.esearchresult?.idlist))return v.esearchresult.idlist.map(id=>({identity:{pmid:id,title:'',authors:[],year:'',originalSource:{id}},text:`PMID ${id}`,sections:[],level:'SEARCH_RESULT'}));
    if(Array.isArray(v.result?.uids))return v.result.uids.map(id=>{const r=v.result[id];if(!r)fail('SCIENCE_SOURCE_SUMMARY_MISSING');return {identity:{pmid:id,title:r.title??'',authors:r.authors??[],year:r.pubdate??'',originalSource:r},text:r.title??`PMID ${id}`,sections:[],level:'METADATA'};});
    const rows=v.resultList?.result;if(!Array.isArray(rows))fail('SCIENCE_SOURCE_FORMAT_UNSUPPORTED');
    return rows.map(r=>({identity:{pmid:r.source==='MED'?r.id:null,pmcid:r.pmcid??null,doi:r.doi??null,title:r.title??'',authors:r.authorList??r.authorString??'',year:r.pubYear??'',originalSource:r},text:[r.title,r.abstractText].filter(Boolean).join('\n\n'),sections:[],publicationStatus:publicationStatus(r.pubTypeList?.pubType??[]),level:r.abstractText?'ABSTRACT':'METADATA'}));
  }
  if(mediaType.startsWith('text/')&&!/^\s*[{<]/.test(body))return [{identity:{title:'User-provided text',originalSource:provenance},text:body,sections:[],level:'USER_PROVIDED'}];
  fail('SCIENCE_SOURCE_FORMAT_UNSUPPORTED');
}
export function sourceIndex(store,scope,{artifactId,cursor=0,limit=20},config=evidenceDefaults) {
  if(!Number.isInteger(cursor)||cursor<0||!Number.isInteger(limit)||limit<1||limit>100)fail('SCIENCE_INDEX_PAGE_INVALID');
  const raw=store.get(artifactId,scope.project,'artifact');store.verifyArtifact(raw);
  if(raw.bytes>config.maxSourceIndexBytes)return {sourceIds:[],warnings:['SOURCE_INDEX_BYTE_LIMIT'],indexSummary:{status:'UNPARSED'},nextCursor:null};
  const parserVersion='science-source-2.0';let index=store.all(scope.project,'source-index').find(x=>x.rawArtifactId===raw.id&&x.rawSha256===raw.sha256&&x.parserVersion===parserVersion);
  if(!index) {
    let rows;try{rows=parseSources(store.readBlob(raw.sha256).toString('utf8'),raw.mediaType,raw.source);}catch(e){return {sourceIds:[],warnings:[e.code??e.message],indexSummary:{status:'UNPARSED'},nextCursor:null};}
    const sources=rows.map((r,i)=> {
      const a=store.artifact(scope,{name:`normalized/${raw.id}/${i}.txt`,bytes:Buffer.from(r.text),mediaType:'text/plain',inputs:[raw.id],source:{kind:'normalized',parserVersion}});
      const duplicateIds=store.all(scope.project,'source').filter(s=>['pmid','pmcid','doi'].some(k=>r.identity[k]&&s.publicationIdentity[k]?.toLowerCase()===r.identity[k]?.toLowerCase())).map(s=>s.id);
      return store.createDomain('source',scope,{rawArtifactId:raw.id,rawSha256:raw.sha256,normalizedTextArtifactId:a.id,normalizedTextSha256:a.sha256,publicationIdentity:r.identity,retrievedLevel:raw.runId?'GENERATED_OUTPUT':r.level,...(raw.runId?{runId:raw.runId}:{}),sourceClass:raw.runId?'RUN_OUTPUT':r.level==='USER_PROVIDED'?'USER_INPUT':'LITERATURE',retrievalProvenance:raw.source,parserVersion,normalizationVersion:'preserve-text-2.0',warnings:raw.mediaType.includes('xml')?['NON_VALIDATING_XML; EXTERNAL_DOCTYPE_IGNORED; NO_ENTITY_EXPANSION']:[],sections:r.sections,publicationStatus:{...(r.publicationStatus??publicationStatus([])),evidenceArtifactId:raw.id},duplicateIds,contextDelivery:'SEE_CONTEXT_DELIVERY_RECORDS'});
    });
    index=store.createDomain('source-index',scope,{rawArtifactId:raw.id,rawSha256:raw.sha256,parserVersion,sourceIds:sources.map(s=>s.id)});
  }
  const sources=index.sourceIds.slice(cursor,cursor+limit).map(id=>store.get(id,scope.project,'source'));
  return {sourceIds:sources.map(s=>s.id),normalizedTextArtifactIds:sources.map(s=>s.normalizedTextArtifactId),sources,indexSummary:{status:'INDEXED',total:index.sourceIds.length},nextCursor:cursor+limit<index.sourceIds.length?cursor+limit:null,warnings:[]};
}
export function spanRegister(store,scope,args) {
  validate(schemas.evidence,args);bounded(args.quote,4000);
  const s=store.get(args.sourceId,scope.project,'source'),a=store.get(args.textArtifactId,scope.project,'artifact');
  if(s.normalizedTextArtifactId!==a.id||s.normalizedTextSha256!==a.sha256||!a.inputs.includes(s.rawArtifactId)||store.get(s.rawArtifactId,scope.project,'artifact').sha256!==s.rawSha256)fail('SCIENCE_SPAN_SOURCE_CHAIN_INVALID');
  const text=store.readBlob(a.sha256).toString('utf8');
  if(args.start>=args.end||args.end>text.length||splitPair(text,args.start)||splitPair(text,args.end)||text.slice(args.start,args.end)!==args.quote)fail('SCIENCE_SPAN_QUOTE_OR_RANGE_INVALID');
  const delivered=store.all(scope.project,'context-delivery').filter(d=>d.artifactId===a.id&&d.sha256===a.sha256&&d.range.start<=args.start&&d.range.end>=args.end).map(d=>d.id);
  const r=store.createDomain('evidence-span',scope,{...args,role:args.role??'OTHER',sha256:a.sha256,offsetUnit:'UTF16_CODE_UNIT',retrievedLevel:s.retrievedLevel,contextDeliveryIds:delivered,anchorCheck:'EXACT_BINDING_NOT_SEMANTIC_SUPPORT'});
  return {...r,spanId:r.id};
}
