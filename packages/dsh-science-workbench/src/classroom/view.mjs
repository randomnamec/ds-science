import {localize} from './catalog.mjs';
import {teachingPlan} from './lesson-content.mjs';
const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export function classroomPage({lesson,state,session,language='en',csrf,nonce}){
  const teachingPlans=Object.fromEntries(['local','remote'].flatMap(compute=>['subset','full'].map(dataScope=>[compute+':'+dataScope,teachingPlan(lesson,{compute,dataScope},language)])));
  const data=JSON.stringify({lesson,state,session,language,csrf,teachingPlans}).replace(/</g,'\\u003c');
  return `<!doctype html><html lang="${language}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${esc(localize(lesson.title,language))}</title><link rel="stylesheet" href="/science/workspace/classroom.css"></head><body><main id="classroom" aria-label="${esc(localize(lesson.title,language))}"></main><script type="application/json" id="classroom-data" nonce="${nonce}">${data}</script><script src="/science/workspace/theme.js" nonce="${nonce}"></script><script src="/science/workspace/classroom.js" nonce="${nonce}"></script></body></html>`;
}
