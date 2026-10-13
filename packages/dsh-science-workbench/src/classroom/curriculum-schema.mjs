// Shared schema for pipeline-style classroom curricula.
// Every user-visible text is bilingual: {en, zh}. Tool names, commands and
// nf-core parameters are plain strings.
//
// step = {
//   id: 'kebab-id', title: T, explanation: T, why: T, inspect: T,
//   position: {inputs: T, outputs: T},
//   background: [{term: T, definition: T}],          // >=1, plain-language terms
//   principle: T,                                      // how it actually works
//   paper: {task: T, solution: T},                     // paper-and-pencil exercise
//   methods?: [{id, name, recommended: bool, principle: T, pros: T, cons: T,
//               suitable: T, unsuitable: T,
//               resources: {ramGB: number, diskGB: number, laptop: bool},
//               nfcore: string}],                      // exactly one recommended
//   branchFrom?: 'step-id',                            // reuse the choice of an earlier step
//   prompts: {default: T, [methodId]: T},              // visible, editable prompts
//   commands: [{cmd: string, explain: T, method?: methodId}],
//   interpretation: {good: T, borderline: T, bad: T},
//   stopIf: [T], errors: [{symptom: T, fix: T}],
//   quiz: {question: T, options: [T], answer: index, feedback: T},
//   actions?: ['inspect','download'],                  // data acquisition step only
//   nfcoreMap?: [{step: T, module: string, param: string, output: string}]
// }
const isText=value=>value&&typeof value==='object'&&typeof value.en==='string'&&typeof value.zh==='string'&&value.en.trim().length>1&&value.zh.trim().length>1;

export function validateSteps(steps,label='curriculum'){
  const errors=[],ids=new Set();
  const need=(ok,message)=>{if(!ok)errors.push(label+': '+message);};
  need(Array.isArray(steps)&&steps.length>=6,'needs at least 6 steps');
  for(const [index,step] of (steps??[]).entries()){
    const at=`step ${index} (${step?.id})`;
    need(typeof step.id==='string'&&/^[a-z0-9-]+$/.test(step.id)&&!ids.has(step.id),at+' id invalid or duplicated');ids.add(step.id);
    for(const field of ['title','explanation','why','inspect','principle'])need(isText(step[field]),at+' '+field);
    need(isText(step.position?.inputs)&&isText(step.position?.outputs),at+' position');
    need(Array.isArray(step.background)&&step.background.length>0&&step.background.every(b=>isText(b.term)&&isText(b.definition)),at+' background');
    need(isText(step.paper?.task)&&isText(step.paper?.solution),at+' paper');
    need(isText(step.prompts?.default),at+' prompts.default');
    for(const [key,value] of Object.entries(step.prompts??{}))need(isText(value),at+' prompt '+key);
    need(Array.isArray(step.commands)&&step.commands.every(c=>typeof c.cmd==='string'&&isText(c.explain)),at+' commands');
    need(['good','borderline','bad'].every(k=>isText(step.interpretation?.[k])),at+' interpretation');
    need(Array.isArray(step.stopIf)&&step.stopIf.every(isText),at+' stopIf');
    need(Array.isArray(step.errors)&&step.errors.every(e=>isText(e.symptom)&&isText(e.fix)),at+' errors');
    const quiz=step.quiz;need(isText(quiz?.question)&&isText(quiz?.feedback)&&Array.isArray(quiz?.options)&&quiz.options.length>=2&&quiz.options.every(isText)&&Number.isInteger(quiz.answer)&&quiz.answer>=0&&quiz.answer<quiz.options.length,at+' quiz');
    if(step.methods){
      need(step.methods.length>=2,at+' methods needs >=2 options');
      need(step.methods.filter(m=>m.recommended).length===1,at+' exactly one recommended method');
      const methodIds=new Set();
      for(const m of step.methods){
        need(typeof m.id==='string'&&/^[a-z0-9_-]+$/.test(m.id)&&!methodIds.has(m.id),at+' method id '+m.id);methodIds.add(m.id);
        need(typeof m.name==='string'&&typeof m.nfcore==='string',at+' method name/nfcore '+m.id);
        for(const field of ['principle','pros','cons','suitable','unsuitable'])need(isText(m[field]),at+' method '+m.id+' '+field);
        need(typeof m.resources?.ramGB==='number'&&typeof m.resources?.diskGB==='number'&&typeof m.resources?.laptop==='boolean',at+' method '+m.id+' resources');
        need(isText(step.prompts?.[m.id]),at+' every method needs its own runnable prompt: '+m.id);
      }
    }
    if(step.branchFrom){const source=steps.slice(0,index).find(s=>s.id===step.branchFrom);need(source?.methods,at+' branchFrom must reference an earlier step with methods');}
    if(step.actions)need(step.actions.every(a=>['inspect','download'].includes(a)),at+' actions');
    if(step.nfcoreMap)need(step.nfcoreMap.every(r=>isText(r.step)&&typeof r.module==='string'&&typeof r.param==='string'&&typeof r.output==='string'),at+' nfcoreMap');
  }
  need((steps??[]).some(s=>s.nfcoreMap)||label.includes('no-nfcore'),'needs a final step with nfcoreMap (or label includes no-nfcore)');
  return errors;
}
