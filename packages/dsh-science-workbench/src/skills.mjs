import { readdirSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { join } from 'node:path';
import { kdenseSummaries, kdenseProvider } from './kdense.mjs';

const root=fileURLToPath(new URL('../skills/',import.meta.url));
export function skillDefinitions() {
  return readdirSync(root,{withFileTypes:true}).filter(x=>x.isDirectory()).map(item=>{
    const path=join(root,item.name,'SKILL.md');const text=readFileSync(path,'utf8');
    const match=text.match(/^---\nname: ([^\n]+)\ndescription: (.+)\n---\n([\s\S]*)$/);
    if(!match)throw Error(`SCIENCE_SKILL_FRONTMATTER_INVALID:${item.name}`);
    return {name:match[1],description:JSON.parse(match[2]),content:match[3],path,source:'bundled',resourceBase:{kind:'directory',path:join(root,item.name)}};
  });
}
export function skillCatalog(source='all') {
  if(!['all','workbench','kdense'].includes(source))throw Error('SCIENCE_SKILL_SOURCE_INVALID');
  return [...(source==='kdense'?[]:skillDefinitions().map(s=>({...s,source:'workbench'}))),...(source==='workbench'?[]:kdenseSummaries())];
}
export function discover(query,limit=4,source='all') {
  const normalized=query.toLowerCase().trim();
  const tokens=[...new Set(normalized.match(/[a-z0-9-]+|[\u4e00-\u9fff]{1,2}/g)??[])];
  return skillCatalog(source).filter(s=>s.invocation?.modelInvocable!==false).map(s=>({...s,score:
    (s.source==='workbench'&&((/综述|literature|review/.test(normalized)&&s.name==='science-literature-review')||(/靶点|基因|target|dossier/.test(normalized)&&s.name==='science-indication-dossier'))?25:0)+
    (s.name===normalized||s.upstreamName===normalized?10000:0)+
    tokens.reduce((n,t)=>n+(s.name.toLowerCase().includes(t)?5:0)+(s.description.toLowerCase().includes(t)?3:0)+((s.keywords??'').toLowerCase().includes(t)?3:0)+((s.content??'').toLowerCase().includes(t)?1:0),0)}))
    .filter(s=>s.score>0).sort((a,b)=>b.score-a.score||a.name.localeCompare(b.name)).slice(0,Math.min(8,Math.max(1,limit)))
    .map(({name,description,score,source,commit,compatibility})=>({name,description,score,source,...commit?{commit}: {},...compatibility?{compatibility}:{}}));
}
export const name='science-workbench-skills';
export const inject=['skills'];
export function apply(ctx){
  for(const skill of skillDefinitions())ctx.skills.register(skill);
  ctx.skills.registerProvider(()=>kdenseProvider());
}
