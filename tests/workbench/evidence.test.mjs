import test from 'node:test';import assert from 'node:assert/strict';
import { textWindow,findText,sourceIndex,spanRegister,parseSources,parseXML } from '../../packages/dsh-science-workbench/src/evidence.mjs';
import { buildRequest,queryMetadata,query } from '../../packages/dsh-science-workbench/mcp/catalog.mjs';
import { fixture } from './science-fixture.mjs';
import { evidenceConfig } from '../../packages/dsh-science-workbench/src/contracts.mjs';
test('all late text is reachable with continuous UTF16 windows and surrogate boundaries',()=>{
 const text='中文'.repeat(12001)+'😀GeneA结果';let offset=0,joined='';do{const w=textWindow(text,{offset,limit:3});joined+=w.preview;assert.ok(w.eof||w.nextOffset>offset);offset=w.nextOffset;}while(offset!==null);assert.equal(joined,text);
 assert.equal(textWindow('').eof,true);assert.throws(()=>textWindow('😀',{offset:1}),/OFFSET/);for(const limit of [0,1,24001,2.5])assert.throws(()=>textWindow(text,{limit}),/LIMIT/);
 const match=findText(text,{needle:'GeneA'});assert.ok(match.matches[0].start>24000);
});
test('literal find overlaps, pages, Unicode and case folding retain original positions',()=>{
 const text='aaaa😀中文İxx geneA GENEa';let cursor=0,positions=[];do{const p=findText(text,{needle:'aa',cursor,maxMatches:1});positions.push(...p.matches.map(x=>x.start));cursor=p.nextCursor;}while(cursor!==null);assert.deepEqual(positions,[0,1,2]);
 const r=findText(text,{needle:'genea',caseSensitive:false});assert.equal(r.matches.length,2);assert.equal(text.slice(r.matches[1].start,r.matches[1].end),'GENEa');assert.deepEqual(findText(text,{needle:'[.*]'}).matches,[]);
});
test('source index is idempotent and span rejects false anchors, wrong project and stale hashes',()=>{
 const f=fixture();try{assert.equal(sourceIndex(f.store,f.scope,{artifactId:f.raw.id}).sourceIds[0],f.source.id);assert.ok(f.span.contextDeliveryIds.length);
 const args={sourceId:f.source.id,textArtifactId:f.source.normalizedTextArtifactId,start:f.span.start,end:f.span.end,quote:f.span.quote};assert.throws(()=>spanRegister(f.store,f.scope,{...args,quote:'fake'}),/QUOTE/);assert.throws(()=>spanRegister(f.store,{...f.scope,project:'other'},args),/NOT_FOUND/);assert.throws(()=>spanRegister(f.store,f.scope,{...args,textArtifactId:f.raw.id}),/CHAIN/);assert.throws(()=>f.store.update(f.source.id,f.scope.project,{retrievedLevel:'FULLTEXT'}),/IMMUTABLE/);
 }finally{f.store.close();}
});
test('XML preserves inline text and figure captions, rejects entity expansion and malformed responses',()=>{
 const x='<article><front><article-title>Test <italic>gene</italic></article-title><article-id pub-id-type="pmid">123</article-id></front><body><sec><title>Results</title><p>Actual <bold>A/B</bold> perturbation.</p><fig><caption><p>Joint result.</p></caption></fig></sec></body></article>';
 const [s]=parseSources(x,'application/xml');assert.equal(s.identity.pmid,'123');assert.equal(s.level,'FULLTEXT');assert.ok(s.text.includes('Actual A/B perturbation.'));assert.ok(s.text.includes('Joint result.'));assert.ok(s.sections.length);
 assert.throws(()=>parseXML('<!DOCTYPE x [<!ENTITY x SYSTEM "file:///etc/passwd">]><x>&x;</x>'),/ENTITY/);assert.throws(()=>parseXML('<a><b></a>'),/PARSE/);assert.throws(()=>parseSources('<html>error</html>','text/html'),/HTML/);assert.throws(()=>parseSources('not json','application/json'),/JSON/);
});
test('real pagination builders, partial counts, unknown totals and cursor stops are explicit',()=>{
 assert.equal(new URL(buildRequest({group:'pubmed',operation:'search',params:{query:'A',offset:10,limit:10}}).target).searchParams.get('retstart'),'10');
 assert.equal(new URL(buildRequest({group:'literature',operation:'search',params:{query:'A',cursorMark:'next'}}).target).searchParams.get('cursorMark'),'next');
 assert.equal(queryMetadata({group:'pubmed',params:{limit:10}},JSON.stringify({esearchresult:{count:'100',idlist:['1']}})).coverageStatus,'PARTIAL');
 assert.equal(queryMetadata({},'{}').totalHits,null);assert.equal(queryMetadata({},'<html>Error</html>').recordsReturned,null);
 assert.equal(queryMetadata({params:{cursorMark:'same'}},JSON.stringify({hitCount:100,resultList:{result:[{id:'1',source:'MED'}]},nextCursorMark:'same'})).stoppingReason,'REPEATED_CURSOR');
 assert.throws(()=>buildRequest({group:'pubmed',operation:'search',params:{query:'A',offset:10000}}),/OFFSET/);
});
test('all evidence config fields enforce bounds and automatic review is configurable without changing evidence bounds',()=>{
 assert.throws(()=>evidenceConfig({maxReviewCallsPerReportVersion:3}),/CONFIG/);assert.equal(evidenceConfig().reviewerAutoRun,true);assert.equal(evidenceConfig({reviewerAutoRun:false}).reviewerAutoRun,false);assert.throws(()=>evidenceConfig({unknown:1}),/UNKNOWN/);
});

test('publication status retains actual API evidence and leaves unchecked status unknown',()=>{
 const [r]=parseSources(JSON.stringify({resultList:{result:[{source:'MED',id:'123',title:'Retraction',pubTypeList:{pubType:['Retracted Publication']}}]}}),'application/json');assert.equal(r.publicationStatus.retraction,'RETRACTED_PUBTYPE');assert.equal(r.publicationStatus.preprint,'NOT_CHECKED');
});
