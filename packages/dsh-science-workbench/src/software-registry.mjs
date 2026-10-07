import { fail } from './store.mjs';
export const softwareStates=Object.freeze(['UP_TO_DATE','UPDATE_AVAILABLE','MISSING','INCOMPATIBLE','UNKNOWN','UNSUPPORTED']);
export const registry=Object.freeze({
  python:{ecosystem:'runtime',url:'https://www.python.org/ftp/python/',format:'python-runtime'},
  r:{ecosystem:'runtime',url:'https://cran.r-project.org/src/base/R-4/',format:'r-runtime'},
  nextflow:{ecosystem:'cli',url:'https://api.github.com/repos/nextflow-io/nextflow/releases',format:'github',argv:['-version']},
  'nf-core':{ecosystem:'cli',url:'https://pypi.org/pypi/nf-core/json',format:'pypi',argv:['--version']},
  samtools:{ecosystem:'cli',url:'https://api.github.com/repos/samtools/samtools/releases',format:'github',argv:['--version']},
  java:{ecosystem:'runtime',url:'https://api.adoptium.net/v3/info/available_releases',format:'java',argv:['-version']},
});
export function releaseSource(row,environment={}) {
  if(registry[row.id])return registry[row.id];
  if(row.ecosystem==='pypi'&&/^[a-z0-9._-]+$/i.test(row.name))return {url:`https://pypi.org/pypi/${encodeURIComponent(row.name)}/json`,format:'pypi'};
  if(row.ecosystem==='cran'&&/^[a-z][a-z0-9.]+$/i.test(row.name))return {url:`https://cran.r-project.org/web/packages/${row.name}/DESCRIPTION`,format:'description'};
  if(row.ecosystem==='bioconductor'&&environment.bioconductorRelease)return {url:`https://bioconductor.org/packages/${environment.bioconductorRelease}/bioc/src/contrib/PACKAGES`,format:'bioc',release:environment.bioconductorRelease};
  if(row.id?.startsWith('nf-core/')&&/^nf-core\/[a-z0-9-]+$/.test(row.id))return {url:`https://api.github.com/repos/${row.id}/releases`,format:'github'};
  fail('SCIENCE_SOFTWARE_UNSUPPORTED:'+row.id);
}
export function releaseVersions(source,body,row) {
  if(source.format==='github')return JSON.parse(body).filter(x=>!x.draft&&!x.prerelease).map(x=>x.tag_name);
  if(source.format==='pypi')return Object.entries(JSON.parse(body).releases).filter(([,files])=>files.some(f=>!f.yanked)).map(([v])=>v);
  if(source.format==='python-runtime')return [...body.matchAll(/href="(\d+\.\d+\.\d+)\//g)].map(m=>m[1]);
  if(source.format==='r-runtime')return [...body.matchAll(/R-(\d+\.\d+\.\d+)\.tar\.gz/g)].map(m=>m[1]);
  if(source.format==='java')return JSON.parse(body).available_lts_releases.map(String);
  if(source.format==='bioc')return body.split(/\n\n/).filter(s=>s.startsWith('Package: '+row.name+'\n')).map(s=>s.match(/^Version: (.+)$/m)?.[1]).filter(Boolean).map(v=>v.replaceAll('-','.'));
  return [body.match(/^Version:\s*(\S+)/m)?.[1]].filter(Boolean).map(v=>v.replaceAll('-','.'));
}
