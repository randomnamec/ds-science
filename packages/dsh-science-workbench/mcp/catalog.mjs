import { createHash } from 'node:crypto';
import { setTimeout as pause } from 'node:timers/promises';
import { version } from '../src/version.mjs';

const enc = value => encodeURIComponent(String(value));
const required = (p, name) => { if (typeof p[name] !== 'string' || !p[name].trim() || p[name].length > 2000) throw new Error(`SCIENCE_PARAMETER_REQUIRED:${name}`); return p[name]; };
const limit = p => Math.min(100, Math.max(1, Number.isInteger(p.limit) ? p.limit : 10));
const url = (base, params = {}) => { const u = new URL(base); for (const [k,v] of Object.entries(params)) if (v !== undefined) u.searchParams.set(k, String(v)); return u.href; };
const ensembl = path => `https://rest.ensembl.org/${path}`;
const eutils = (method, params) => url(`https://eutils.ncbi.nlm.nih.gov/entrez/eutils/${method}.fcgi`, { ...params, tool: 'dsh_science_workbench' });
const search = db => p => eutils('esearch', { db, term: required(p, 'query'), retmode: 'json', retmax: limit(p), retstart: p.offset ?? 0 });
const summary = db => p => eutils('esummary', { db, id: required(p, 'id'), retmode: 'json' });
const op = (description, fields, build) => ({ description, fields, build });
const group = (title, docs, operations) => ({ title, docs, operations });
export const GROUPS = {
  bio: group('NCBI taxonomy and biological records', 'https://www.ncbi.nlm.nih.gov/books/NBK25501/', {
    taxonomy_search: op('Find taxonomy IDs; query is an Entrez expression', ['query','limit?','offset?'], search('taxonomy')),
    taxonomy_record: op('Read taxonomy records by NCBI IDs', ['id'], summary('taxonomy')),
  }),
  biomart: group('Ensembl BioMart and gene identifiers', 'https://www.ensembl.org/info/data/biomart/biomart_restful.html', {
    registry: op('List BioMart registry metadata', [], () => 'https://www.ensembl.org/biomart/martservice?type=registry'),
    lookup_symbol: op('Resolve a gene symbol within an explicit species', ['species','query'], p => ensembl(`lookup/symbol/${enc(required(p,'species'))}/${enc(required(p,'query'))}`)),
  }),
  biorxiv: group('bioRxiv and medRxiv preprints', 'https://api.biorxiv.org/', {
    interval: op('List preprints in YYYY-MM-DD interval, optional cursor', ['from','to','server?','cursor?'], p => {
      for (const k of ['from','to']) if (!/^\d{4}-\d{2}-\d{2}$/.test(required(p,k))) throw new Error('SCIENCE_DATE_REQUIRED');
      if (p.server && !['biorxiv','medrxiv'].includes(p.server)) throw new Error('SCIENCE_PREPRINT_SERVER_INVALID');
      return `https://api.biorxiv.org/details/${p.server ?? 'biorxiv'}/${p.from}/${p.to}/${Math.max(0,Number.isInteger(p.cursor)?p.cursor:0)}`;
    }),
    doi: op('Preprint history for a DOI', ['id'], p => `https://api.biorxiv.org/details/biorxiv/${required(p,'id').split('/').map(enc).join('/')}`),
  }),
  cancer_models: group('Cancer cohorts and model evidence via cBioPortal', 'https://www.cbioportal.org/api/swagger-ui/index.html', {
    studies: op('List public cancer studies (not a cell-line viability claim)', ['limit?'], p => url('https://www.cbioportal.org/api/studies',{pageSize:limit(p),projection:'SUMMARY'})),
    study: op('Read a public study by study ID', ['id'], p => `https://www.cbioportal.org/api/studies/${enc(required(p,'id'))}`),
    profiles: op('List molecular profiles within a study', ['id'], p => `https://www.cbioportal.org/api/studies/${enc(required(p,'id'))}/molecular-profiles`),
  }),
  cellguide: group('CELLxGENE public single-cell collections', 'https://api.cellxgene.cziscience.com/curation/ui/', {
    collections: op('List public collections; may exceed the response cap, prefer a known collection ID', [], () => 'https://api.cellxgene.cziscience.com/curation/v1/collections'),
    collection: op('Get public collection metadata, not the cell matrix', ['id'], p => `https://api.cellxgene.cziscience.com/curation/v1/collections/${enc(required(p,'id'))}`),
  }),
  chembl: group('ChEMBL compounds, activity and mechanisms', 'https://www.ebi.ac.uk/chembl/api/data/docs', {
    molecules: op('Find molecules by preferred name', ['query','limit?'], p => url('https://www.ebi.ac.uk/chembl/api/data/molecule.json',{pref_name__icontains:required(p,'query'),limit:limit(p)})),
    activities: op('Measured activities by target ChEMBL ID; retain assay units and relation', ['id','limit?'], p => url('https://www.ebi.ac.uk/chembl/api/data/activity.json',{target_chembl_id:required(p,'id'),limit:limit(p)})),
    mechanisms: op('Mechanisms by molecule ChEMBL ID', ['id','limit?'], p => url('https://www.ebi.ac.uk/chembl/api/data/mechanism.json',{molecule_chembl_id:required(p,'id'),limit:limit(p)})),
  }),
  chemistry: group('PubChem compound identity and properties', 'https://pubchem.ncbi.nlm.nih.gov/docs/pug-rest', {
    properties: op('Resolve compound name and retrieve formula, mass and connectivity SMILES', ['query'], p => `https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/${enc(required(p,'query'))}/property/MolecularFormula,MolecularWeight,ConnectivitySMILES/JSON`),
    cid: op('Read compound by PubChem CID', ['id'], p => `https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/${enc(required(p,'id'))}/JSON`),
  }),
  clinical_genomics: group('ClinVar clinical variant assertions', 'https://www.ncbi.nlm.nih.gov/clinvar/docs/maintenance_use/', {
    search: op('Search ClinVar; review status and assertion conflicts matter', ['query','limit?','offset?'], search('clinvar')),
    record: op('Read ClinVar summary by UID', ['id'], summary('clinvar')),
  }),
  clinical_trials: group('ClinicalTrials.gov registered studies', 'https://clinicaltrials.gov/data-api/api', {
    search: op('Find trials by condition or intervention text', ['query','limit?'], p => url('https://clinicaltrials.gov/api/v2/studies',{'query.term':required(p,'query'),pageSize:limit(p),format:'json'})),
    study: op('Read a trial by NCT ID', ['id'], p => `https://clinicaltrials.gov/api/v2/studies/${enc(required(p,'id'))}`),
  }),
  drug_regulatory: group('openFDA labels and drug approval records', 'https://open.fda.gov/apis/', {
    labels: op('FDA label search using openFDA query syntax', ['query','limit?'], p => url('https://api.fda.gov/drug/label.json',{search:required(p,'query'),limit:limit(p)})),
    approvals: op('Drugs@FDA search; regulatory status is jurisdiction-specific', ['query','limit?'], p => url('https://api.fda.gov/drug/drugsfda.json',{search:required(p,'query'),limit:limit(p)})),
  }),
  expression: group('Expression and functional genomics study metadata', 'https://www.ebi.ac.uk/biostudies/help', {
    search: op('Search BioStudies / ArrayExpress study metadata', ['query','limit?'], p => url('https://www.ebi.ac.uk/biostudies/api/v1/search',{query:required(p,'query'),pageSize:limit(p)})),
    study: op('Get a study accession and file metadata', ['id'], p => `https://www.ebi.ac.uk/biostudies/api/v1/studies/${enc(required(p,'id'))}`),
  }),
  genes_ontologies: group('Genes and ontology annotations', 'https://rest.ensembl.org/', {
    gene: op('Resolve species-specific gene symbol', ['species','query'], p => ensembl(`lookup/symbol/${enc(required(p,'species'))}/${enc(required(p,'query'))}`)),
    ontology: op('Get an ontology term, for example GO:0008150', ['id'], p => ensembl(`ontology/id/${enc(required(p,'id'))}`)),
    xrefs: op('Find cross-references for a stable Ensembl ID', ['id'], p => ensembl(`xrefs/id/${enc(required(p,'id'))}`)),
  }),
  genomes: group('Reference genomes and sequence', 'https://rest.ensembl.org/', {
    assembly: op('Assembly and coordinate metadata for a species', ['species'], p => ensembl(`info/assembly/${enc(required(p,'species'))}`)),
    sequence: op('Sequence for an Ensembl stable ID', ['id'], p => ensembl(`sequence/id/${enc(required(p,'id'))}`)),
  }),
  human_genetics: group('GWAS Catalog associations and trait discovery', 'https://www.ebi.ac.uk/gwas/rest/docs/api', {
    studies: op('Browse GWAS studies with metadata', ['limit?'], p => url('https://www.ebi.ac.uk/gwas/rest/api/studies',{size:limit(p)})),
    variant_associations: op('GWAS associations for a dbSNP rsID', ['id','limit?'], p => url(`https://www.ebi.ac.uk/gwas/rest/api/singleNucleotidePolymorphisms/${enc(required(p,'id'))}/associations`,{size:limit(p)})),
  }),
  literature: group('Europe PMC literature and full-text availability', 'https://europepmc.org/RestfulWebService', {
    search: op('Search Europe PMC query syntax with structured metadata', ['query','limit?','cursorMark?'], p => url('https://www.ebi.ac.uk/europepmc/webservices/rest/search',{query:required(p,'query'),format:'json',resultType:'core',pageSize:limit(p),cursorMark:p.cursorMark??'*'})),
    fulltext: op('Retrieve available PMC full-text XML; reuse terms vary', ['id'], p => `https://www.ebi.ac.uk/europepmc/webservices/rest/${enc(required(p,'id'))}/fullTextXML`),
  }),
  omics_archives: group('NCBI GEO and SRA public archive discovery', 'https://www.ncbi.nlm.nih.gov/books/NBK25501/', {
    geo_search: op('Search GEO DataSets metadata', ['query','limit?','offset?'], search('gds')),
    sra_search: op('Search SRA sequencing metadata', ['query','limit?','offset?'], search('sra')),
    geo_record: op('Read GEO summary by Entrez UID', ['id'], summary('gds')),
  }),
  protein_annotation: group('UniProt protein records and annotation', 'https://www.uniprot.org/help/api_queries', {
    search: op('Search UniProt query expressions', ['query','limit?'], p => url('https://rest.uniprot.org/uniprotkb/search',{query:required(p,'query'),format:'json',size:limit(p)})),
    entry: op('Read a UniProt accession', ['id'], p => `https://rest.uniprot.org/uniprotkb/${enc(required(p,'id'))}.json`),
  }),
  pubmed: group('PubMed citations and abstracts', 'https://www.ncbi.nlm.nih.gov/books/NBK25501/', {
    search: op('Search PubMed with MeSH/date/field expressions', ['query','limit?','offset?'], search('pubmed')),
    abstracts: op('Retrieve PubMed XML by PMID; retains structured abstract', ['id'], p => eutils('efetch',{db:'pubmed',id:required(p,'id'),retmode:'xml'})),
    summary: op('Get citation metadata by PMID', ['id'], summary('pubmed')),
  }),
  regulation: group('ENCODE regulatory genomics experiments', 'https://www.encodeproject.org/help/rest-api/', {
    search: op('Find released experiments', ['query','limit?'], p => url('https://www.encodeproject.org/search/',{type:'Experiment',searchTerm:required(p,'query'),status:'released',format:'json',limit:limit(p)})),
    experiment: op('Read an ENCODE experiment accession', ['id'], p => url(`https://www.encodeproject.org/experiments/${enc(required(p,'id'))}/`,{format:'json'})),
  }),
  research_resources: group('BioProjects and public research resources', 'https://www.ncbi.nlm.nih.gov/books/NBK25501/', {
    search: op('Search BioProject', ['query','limit?','offset?'], search('bioproject')),
    record: op('Get BioProject summary', ['id'], summary('bioproject')),
  }),
  rna: group('RNAcentral sequence records', 'https://rnacentral.org/api', {
    record: op('Retrieve RNAcentral URS identifier', ['id'], p => `https://rnacentral.org/api/v1/rna/${enc(required(p,'id'))}/?format=json`),
    annotations: op('RNAcentral cross-references', ['id'], p => `https://rnacentral.org/api/v1/rna/${enc(required(p,'id'))}/xrefs/?format=json`),
  }),
  structures_interactions: group('RCSB structures and STRING functional associations', 'https://data.rcsb.org/', {
    structure: op('Read PDB experimental entry metadata', ['id'], p => `https://data.rcsb.org/rest/v1/core/entry/${enc(required(p,'id'))}`),
    interactions: op('STRING associations for identifiers; evidence is not necessarily physical binding', ['query','species','limit?'], p => url('https://string-db.org/api/json/network',{identifiers:required(p,'query'),species:required(p,'species'),limit:limit(p),caller_identity:'dsh_science_workbench'})),
  }),
  variants: group('Ensembl variants and consequences', 'https://rest.ensembl.org/', {
    variant: op('Variant features for species and rsID', ['species','id'], p => ensembl(`variation/${enc(required(p,'species'))}/${enc(required(p,'id'))}`)),
    consequences: op('VEP consequences for species and variant identifier', ['species','id'], p => ensembl(`vep/${enc(required(p,'species'))}/id/${enc(required(p,'id'))}`)),
  }),
  zinc: group('ZINC compound lookup', 'https://zinc15.docking.org/', {
    substance: op('Retrieve a ZINC15 substance identifier; service may be unavailable', ['id'], p => {
      if (!/^ZINC[0-9]{1,12}$/.test(required(p,'id'))) throw new Error('SCIENCE_ZINC_ID_REQUIRED');
      return `https://zinc15.docking.org/substances/${p.id}.json`;
    }),
  }),
};

export function catalog(groupName) {
  return Object.entries(GROUPS).filter(([key]) => !groupName || key === groupName).map(([key,g]) => ({ group:key, title:g.title, docs:g.docs,
    operations:Object.entries(g.operations).map(([name,entry]) => ({ name, description:entry.description, fields:entry.fields })),
    status:'ADAPTER_IMPLEMENTED_AVAILABILITY_REQUIRES_QUERY' }));
}
export function buildRequest(args) {
  const g = GROUPS[args.group]; const operation = g?.operations[args.operation];
  if (!operation) throw new Error('SCIENCE_UNKNOWN_CONNECTOR_OPERATION');
  const params = args.params ?? {};
  if (typeof params !== 'object' || Array.isArray(params) || params === null) throw new Error('SCIENCE_PARAMETERS_INVALID');
  for (const key of Object.keys(params)) if (!operation.fields.map(x=>x.replace(/\?$/,'')).includes(key)) throw new Error(`SCIENCE_PARAMETER_UNKNOWN:${key}`);
  if(params.offset!==undefined&&(!Number.isSafeInteger(params.offset)||params.offset<0||params.offset>9999||(args.group==='pubmed'&&params.offset+limit(params)>10000)))throw new Error('SCIENCE_SEARCH_OFFSET_INVALID:PubMed service retrieval is bounded; narrow the query');
  if(params.cursorMark!==undefined&&(typeof params.cursorMark!=='string'||!params.cursorMark||params.cursorMark.length>2000))throw new Error('SCIENCE_SEARCH_CURSOR_INVALID');
  if(params.limit!==undefined&&(!Number.isInteger(params.limit)||params.limit<1||params.limit>100))throw new Error('SCIENCE_SEARCH_LIMIT_INVALID');
  const target = operation.build(params); const parsed = new URL(target);
  if (parsed.protocol !== 'https:' || parsed.username || parsed.password) throw new Error('SCIENCE_CONNECTOR_URL_DENIED');
  return { target, group:args.group, operation:args.operation, docs:g.docs };
}
const lastByOrigin = new Map();
export async function query(args, { signal, fetchImpl = fetch } = {}) {
  const request = buildRequest(args); const origin = new URL(request.target).origin;
  const due = Math.max(Date.now(), (lastByOrigin.get(origin) ?? 0) + 400); lastByOrigin.set(origin,due);
  if (due > Date.now()) await pause(due-Date.now(),undefined,{signal});
  const effective = AbortSignal.any([...(signal ? [signal] : []),AbortSignal.timeout(30000)]);
  const response = await fetchImpl(request.target,{method:'GET',headers:{Accept:'application/json, application/xml;q=0.9, text/plain;q=0.8','User-Agent':`dsh-science-workbench/${version}`},redirect:'error',signal:effective});
  if (!response.ok) throw new Error(`SCIENCE_CONNECTOR_HTTP_${response.status}:${args.group}`);
  const parts=[];let size=0;
  for await (const chunk of response.body) { size+=chunk.byteLength; if(size>4*1024*1024) { await response.body.cancel?.().catch(()=>{});throw new Error('SCIENCE_PUBLIC_RESPONSE_LIMIT_4MB'); } parts.push(chunk); }
  const body=Buffer.concat(parts).toString('utf8');
  return { body, metadata: queryMetadata(args,body),contentType:response.headers.get('content-type')?.split(';')[0] ?? 'text/plain',requestHash:createHash('sha256').update(request.target).digest('hex'),
    provenance:{kind:'public-api',...request,retrievedAt:new Date().toISOString(),httpStatus:response.status,etag:response.headers.get('etag'),rawBytes:size,contentTrust:'UNTRUSTED_SOURCE_DATA',scientificSupport:'NOT_ASSESSED'} };
}

export function queryMetadata(args,body) {
  const p=args.params??{};let totalHits=null,recordsReturned=null,ids=[],queryTranslation=null,nextCursor=null,warnings=[];
  let coverageStatus='INCONCLUSIVE',stoppingReason='UNKNOWN_RESPONSE';
  try {
    const value=JSON.parse(body);
    if(value.esearchresult){const r=value.esearchresult;if(r.ERROR||!Array.isArray(r.idlist))throw Error('SERVICE_ERROR');totalHits=/^\d+$/.test(String(r.count))?Number(r.count):null;ids=r.idlist;recordsReturned=ids.length;queryTranslation=r.querytranslation??null;warnings=[r.warninglist,r.errorlist].filter(Boolean);nextCursor=totalHits!==null&&(p.offset??0)+recordsReturned<totalHits?(p.offset??0)+recordsReturned:null;if(nextCursor>=9999){nextCursor=null;stoppingReason='SERVICE_RETRIEVAL_LIMIT';}}
    else if(value.resultList&&Array.isArray(value.resultList.result)){totalHits=Number.isSafeInteger(value.hitCount)?value.hitCount:null;ids=value.resultList.result.map(r=>`${r.source}:${r.id}`);recordsReturned=ids.length;nextCursor=value.nextCursorMark??null;queryTranslation=value.request?.queryString??null;if(nextCursor===p.cursorMark){nextCursor=null;stoppingReason='REPEATED_CURSOR';}if(recordsReturned===0)nextCursor=null;}
    else return {totalHits,recordsReturned,coverageStatus,stoppingReason,warnings:['NO_SEARCH_FIELDS'],pagination:{nextCursor:null}};
    coverageStatus=totalHits!==null&&(p.offset??0)+recordsReturned>=totalHits&&!p.cursorMark?'RETRIEVAL_COMPLETE':'PARTIAL';
    if(args.group==='literature'&&totalHits!==null&&(!p.cursorMark||p.cursorMark==='*')&&recordsReturned>=totalHits)coverageStatus='RETRIEVAL_COMPLETE';
    if(stoppingReason==='UNKNOWN_RESPONSE')stoppingReason=coverageStatus==='RETRIEVAL_COMPLETE'?'PAGE_COMPLETE':'BOUNDED_PAGE';
  }catch {warnings=['RESPONSE_PARSE_FAILED'];}
  return {totalHits,recordsReturned,ids,queryTranslation,warnings,coverageStatus,stoppingReason,pagination:{offset:p.offset??0,cursorMark:p.cursorMark??null,nextCursor,requestedLimit:p.limit??10}};
}
