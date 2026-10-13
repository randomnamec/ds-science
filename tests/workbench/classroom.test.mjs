import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,rmSync,realpathSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {Store} from '../../packages/dsh-science-workbench/src/store.mjs';
import {lessons,lessonById} from '../../packages/dsh-science-workbench/src/classroom/catalog.mjs';
import {ClassroomService,executionPrompt} from '../../packages/dsh-science-workbench/src/classroom/service.mjs';
import {classroomPage} from '../../packages/dsh-science-workbench/src/classroom/view.mjs';

const scope={project:'classroom-project',session:'student-a',root:'/lesson-workspace'};
function fixture(t){
  const directory=realpathSync(mkdtempSync(join(tmpdir(),'science-classroom-'))),store=new Store(directory),calls=[],prompts=[];
  const ctx={sessionController:{projections:async()=>({values:{modelSelection:{next:{provider:'selected-provider',model:'selected-model'}}}}),modelCatalog:async()=>({default:{provider:'default-provider',model:'default-model'}}),prompt:async value=>{prompts.push(value);return {accepted:true};}},
    llm:{async *stream(value){calls.push(value);yield {type:'text-delta',text:'A read is a short measured sequence. Why might a sample label matter?'};yield {type:'finish',reason:{kind:'stop'}};}}};
  const classroom=new ClassroomService(ctx,{store});t.after(async()=>{await classroom.close();store.close();rmSync(directory,{recursive:true,force:true});});return {classroom,store,ctx,calls,prompts};
}
test('seven raw-data cases carry paper provenance, limits and beginner explanations',()=>{
  assert.deepEqual(lessons.map(item=>item.id),['rnaseq','single-cell','spatial','epigenetics','plotting','reconstruction','report']);
  for(const lesson of lessons){
    assert.match(lesson.sourceURL,/^https:\/\/pubmed\.ncbi\.nlm\.nih\.gov\/\d+\/$/);
    assert.equal(lesson.executionValidation,'NOT_RUN');
    assert.equal(lesson.curriculum,'pipeline-v2');
    assert.ok(lesson.steps.length>=8);
    assert.ok(lesson.study.raw.en.includes('FASTQ')||lesson.study.raw.en.includes('reads'));
    for(const step of lesson.steps){
      for(const field of ['title','why','explanation','inspect','principle'])
        for(const lang of ['en','zh'])
          assert.ok(step[field][lang].length>5);
    }
  }
  assert.match(lessonById('rnaseq').recipe,/paired design/);assert.match(lessonById('reconstruction').recipe,/Figure 2a/);
});
test('browsing and learning do not execute, and progress is session-scoped',t=>{
  const f=fixture(t);
    assert.equal(f.classroom.state(scope,'rnaseq').course,null);assert.equal(f.store.list(scope.project).length,0);
    const started=f.classroom.start(scope,'rnaseq');assert.equal(f.classroom.start(scope,'rnaseq').course.id,started.course.id);
    f.classroom.quiz(scope,'rnaseq',1);const state=f.classroom.navigate(scope,'rnaseq',1);
    assert.deepEqual(state.course.reviewedSteps,['design']);assert.equal(state.course.executionStatus,'NOT_REQUESTED');assert.equal(f.calls.length,0);assert.equal(f.prompts.length,0);
    assert.equal(f.classroom.state({...scope,session:'student-b'},'rnaseq').course,null);
    assert.throws(()=>f.classroom.navigate({...scope,session:'student-b'},'rnaseq',2),/START_REQUIRED/);
});
test('teacher uses the selected native model, has no execution tools and deduplicates a request',async t=>{
  const f=fixture(t);f.classroom.start(scope,'rnaseq');
  const args={question:'What is a read?',language:'en',requestId:'teacher-request-1'};
  const first=await f.classroom.teach(scope,'rnaseq',args);assert.equal(first.turn.status,'COMPLETED');
  assert.equal((await f.classroom.teach(scope,'rnaseq',args)).turn.id,first.turn.id);assert.equal(f.calls.length,1);
  assert.equal(f.calls[0].provider,'selected-provider');assert.deepEqual(f.calls[0].tools,[]);assert.match(f.calls[0].system,/NO bioinformatics background/);assert.match(f.calls[0].system,/Never invent measurements/);
  assert.equal(f.prompts.length,0);assert.equal(f.classroom.state(scope,'rnaseq').course.executionStatus,'NOT_REQUESTED');
  await f.classroom.teach(scope,'rnaseq',{question:'Why does the label matter?',language:'zh',requestId:'teacher-request-2'});
  assert.equal(f.calls.length,2);assert.equal(f.calls[1].messages.length,1);assert.equal(f.calls[1].messages[0].role,'user');assert.match(f.calls[1].messages[0].content[0].text,/Previous classroom Q&A/);
});
test('native execution queues one fixed case step and never reports it completed',async t=>{
  const f=fixture(t);f.classroom.start(scope,'spatial');f.classroom.navigate(scope,'spatial',1);
  const args={requestId:'download-request-1',operation:'download',maxDownloadGiB:0.1,language:'zh'};
  const first=await f.classroom.execute(scope,'spatial',args);await f.classroom.execute(scope,'spatial',args);
  assert.equal(f.prompts.length,1);assert.equal(first.execution.status,'ACCEPTED');assert.equal(f.classroom.state(scope,'spatial').course.executionStatus,'REQUEST_ACCEPTED_RESULTS_UNOBSERVED');
  const prompt=f.store.get(first.execution.id,scope.project).instructions;assert.match(prompt,/GSE144136/);assert.match(prompt,/107374182/);assert.match(prompt,/Do only this step/);assert.match(prompt,/do not grant remote\/paid compute/);
  assert.match(f.prompts[0].content[0].text,/AI 生物信息学课堂/);assert.ok(f.prompts[0].content[0].text.includes(first.execution.id));assert.ok(!f.prompts[0].content[0].text.includes('workers/classroom.py'));
  assert.equal(f.calls.length,0);
});
test('a truncated or tool-calling teacher response fails instead of appearing successful',async t=>{
  const f=fixture(t);f.classroom.start(scope,'epigenetics');f.ctx.llm.stream=async function*(){yield {type:'text-delta',text:'unfinished'};yield {type:'finish',reason:{kind:'length'}};};
  await assert.rejects(f.classroom.teach(scope,'epigenetics',{question:'Why check quality?',requestId:'teacher-failed-1'}),/INCOMPLETE/);
  assert.equal(f.classroom.state(scope,'epigenetics').turns[0].status,'FAILED');
  f.ctx.llm.stream=async function*(){yield {type:'tool-call-delta',text:'download'};};
  await assert.rejects(f.classroom.teach(scope,'epigenetics',{question:'Run?',requestId:'teacher-failed-2'}),/TOOLS_DENIED/);
});
test('classroom boot data cannot break out of its JSON script',()=>{
  const page=classroomPage({lesson:lessonById('rnaseq'),state:{turns:[{question:'</script><script>alert(1)</script>'}]},session:'a',language:'zh',csrf:'csrf',nonce:'nonce'});
  assert.ok(!page.includes('<script>alert(1)</script>'));assert.match(page,/\\u003c\/script>/);assert.throws(()=>executionPrompt(lessonById('rnaseq'),1,'en',{operation:'download',maxDownloadGiB:Infinity}),/LIMIT_INVALID/);
});
test('host restart retains lessons and interrupts unfinished classroom requests without replay',()=>{
  const directory=realpathSync(mkdtempSync(join(tmpdir(),'science-classroom-recovery-')));let store=new Store(directory);
  try{
    const course=store.create('classroom-course',scope,{lessonId:'rnaseq',step:2,reviewedSteps:['design'],executionStatus:'NOT_RUN'});
    const turn=store.create('classroom-turn',scope,{courseId:course.id,status:'RUNNING'});
    const execution=store.create('classroom-execution',scope,{courseId:course.id,status:'SUBMITTING'});
    store.close();store=new Store(directory);
    assert.equal(store.get(course.id,scope.project).step,2);assert.equal(store.get(turn.id,scope.project).status,'INTERRUPTED');assert.equal(store.get(execution.id,scope.project).status,'INTERRUPTED');assert.equal(store.get(course.id,scope.project).executionStatus,'NOT_RUN');
  }finally{store.close();rmSync(directory,{recursive:true,force:true});}
});
