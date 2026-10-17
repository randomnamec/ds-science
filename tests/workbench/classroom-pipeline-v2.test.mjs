import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,rmSync,realpathSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {Store} from '../../packages/dsh-science-workbench/src/store.mjs';
import {lessons,lessonById,chosenMethod} from '../../packages/dsh-science-workbench/src/classroom/catalog.mjs';
import {ClassroomService,executionPrompt,stepPrompt} from '../../packages/dsh-science-workbench/src/classroom/service.mjs';
import {validateSteps} from '../../packages/dsh-science-workbench/src/classroom/curriculum-schema.mjs';
import {teachingPlan} from '../../packages/dsh-science-workbench/src/classroom/lesson-content.mjs';

const scope={project:'pipeline-v2-test',session:'session-1',root:'/workspace'};
function fixture(t){
  const dir=realpathSync(mkdtempSync(join(tmpdir(),'science-pipeline-v2-'))),store=new Store(dir);
  const prompts=[],calls=[];
  const ctx={sessionController:{projections:async()=>({values:{modelSelection:{next:{provider:'test-p',model:'test-m'}}}}),modelCatalog:async()=>({default:{provider:'def-p',model:'def-m'}}),prompt:async v=>{prompts.push(v);return {accepted:true};}},
    llm:{async *stream(value){calls.push(value);yield {type:'text-delta',text:'A read is a sequence.'};yield {type:'finish',reason:{kind:'stop'}};}}};
  const classroom=new ClassroomService(ctx,{store});
  t.after(async()=>{await classroom.close();store.close();rmSync(dir,{recursive:true,force:true});});
  return {classroom,store,ctx,prompts,calls};
}

test('all seven lessons strictly validate against curriculum schema', ()=>{
  assert.equal(lessons.length, 7);
  const expectedSteps = {
    rnaseq: 15,
    'single-cell': 13,
    spatial: 12,
    epigenetics: 13,
    plotting: 8,
    reconstruction: 8,
    report: 9,
  };
  for(const lesson of lessons){
    assert.equal(lesson.curriculum, 'pipeline-v2');
    assert.equal(lesson.executionValidation, 'NOT_RUN');
    assert.equal(lesson.reference?.status, 'NOT_RUN');
    assert.equal(lesson.steps.length, expectedSteps[lesson.id], `Step count mismatch for ${lesson.id}`);
    const errors = validateSteps(lesson.steps, lesson.id);
    assert.deepEqual(errors, [], `Validation errors in ${lesson.id}: ${errors.join('; ')}`);
  }
});

test('every lesson has valid 10-part structure on all steps', ()=>{
  for(const lesson of lessons){
    for(const [idx, step] of lesson.steps.entries()){
      // Position
      assert.ok(step.position?.inputs?.en && step.position?.inputs?.zh, `${lesson.id}:${step.id} position.inputs`);
      assert.ok(step.position?.outputs?.en && step.position?.outputs?.zh, `${lesson.id}:${step.id} position.outputs`);
      // Why, Principle, Paper
      assert.ok(step.why?.en && step.why?.zh, `${lesson.id}:${step.id} why`);
      assert.ok(step.principle?.en && step.principle?.zh, `${lesson.id}:${step.id} principle`);
      assert.ok(step.paper?.task?.en && step.paper?.solution?.zh, `${lesson.id}:${step.id} paper`);
      // Background terms
      assert.ok(Array.isArray(step.background) && step.background.length >= 1, `${lesson.id}:${step.id} background`);
      for(const b of step.background){
        assert.ok(b.term?.en && b.term?.zh, `${lesson.id}:${step.id} background term`);
        assert.ok(b.definition?.en && b.definition?.zh, `${lesson.id}:${step.id} background definition`);
      }
      // Interpretation and stop criteria
      assert.ok(step.interpretation?.good?.en && step.interpretation?.bad?.zh, `${lesson.id}:${step.id} interpretation`);
      assert.ok(Array.isArray(step.stopIf) && step.stopIf.length >= 1, `${lesson.id}:${step.id} stopIf`);
      // Prompts
      assert.ok(step.prompts?.default?.en && step.prompts?.default?.zh, `${lesson.id}:${step.id} prompts.default`);
      // Methods
      if(step.methods){
        assert.ok(step.methods.length >= 2, `${lesson.id}:${step.id} methods >= 2`);
        const recommended = step.methods.filter(m => m.recommended);
        assert.equal(recommended.length, 1, `${lesson.id}:${step.id} exactly 1 recommended`);
        for(const m of step.methods){
          assert.ok(m.resources && typeof m.resources.ramGB === 'number', `${lesson.id}:${step.id}:${m.id} resources`);
          assert.ok(step.prompts[m.id]?.en && step.prompts[m.id]?.zh, `${lesson.id}:${step.id}:${m.id} method prompt`);
        }
      }
    }
    // Capstone nf-core map on final step
    const finalStep = lesson.steps[lesson.steps.length - 1];
    assert.ok(Array.isArray(finalStep.nfcoreMap) && finalStep.nfcoreMap.length >= 4, `${lesson.id} final step nfcoreMap`);
  }
});

test('learner method choices update course state and resolve properly', t=>{
  const f=fixture(t);
  f.classroom.start(scope, 'rnaseq');
  const alignStep = lessonById('rnaseq').steps.find(s => s.id === 'align-quant');
  assert.ok(alignStep);
  assert.equal(alignStep.methods.length, 6);

  // Default recommended method
  const def = chosenMethod(lessonById('rnaseq'), 5, {});
  assert.equal(def.id, 'star_salmon');

  // Change to hisat2_featurecounts
  const updated = f.classroom.choose(scope, 'rnaseq', 'align-quant', 'hisat2_featurecounts');
  assert.equal(updated.course.choices['align-quant'], 'hisat2_featurecounts');

  const chosen = chosenMethod(lessonById('rnaseq'), 5, updated.course.choices);
  assert.equal(chosen.id, 'hisat2_featurecounts');

  // Unknown method throws
  assert.throws(()=>f.classroom.choose(scope, 'rnaseq', 'align-quant', 'non-existent'), /CLASSROOM_METHOD_UNKNOWN/);
});

test('learner compute target and data scope settings update and reflect in prompt', t=>{
  const f=fixture(t);
  f.classroom.start(scope, 'rnaseq');

  // Switch to remote and full data
  const updated = f.classroom.settings(scope, 'rnaseq', {compute: 'remote', dataScope: 'full'});
  assert.equal(updated.course.compute, 'remote');
  assert.equal(updated.course.dataScope, 'full');

  // Invalid compute or scope throws
  assert.throws(()=>f.classroom.settings(scope, 'rnaseq', {compute: 'quantum'}), /CLASSROOM_COMPUTE_INVALID/);
  assert.throws(()=>f.classroom.settings(scope, 'rnaseq', {dataScope: 'infinite'}), /CLASSROOM_SCOPE_INVALID/);

  // Generate prompt reflecting remote and full data
  const prompt = executionPrompt(lessonById('rnaseq'), 5, 'zh', {
    courseId: updated.course.id,
    choices: updated.course.choices,
    compute: updated.course.compute,
    dataScope: updated.course.dataScope,
    learnerPrompt: '我想用 HISAT2 进行比对并统计比对率。'
  });
  assert.match(prompt, /remote backend/);
  assert.match(prompt, /full selected runs/);
  assert.match(prompt, /我想用 HISAT2 进行比对并统计比对率。/);
});

test('learner customized prompt overrides default prompt while keeping guardrails', t=>{
  const f=fixture(t);
  f.classroom.start(scope, 'rnaseq');
  const custom = '请帮我把阈值调整为 padj < 0.01 并额外标注 top 10 显著基因。';
  const prompt = executionPrompt(lessonById('rnaseq'), 10, 'zh', {
    courseId: 'test-course',
    learnerPrompt: custom
  });
  assert.ok(prompt.includes(custom));
  assert.match(prompt, /Do only this step/);
  assert.match(prompt, /Never claim download, analysis or scientific validation completed/);
});

test('each analysis module has its own introduction and practice focus',()=>{
  for(const lesson of lessons){
    for(const lang of ['en','zh']){
      assert.ok(lesson.title[lang].includes(lang==='zh'?'教程':'tutorial'));
      assert.ok(lesson.caseTitle[lang]);
      assert.ok(lesson.inputs[lang]);
      assert.ok(lesson.learningFocus.length>=4);
      assert.ok(lesson.learningFocus.every(item=>item[lang]));
      assert.notEqual(teachingPlan(lesson,{dataScope:'subset'},lang),teachingPlan(lesson,{dataScope:'full'},lang));
    }
  }
  // These modules share a study, but must not inherit the RNA-seq introduction.
  assert.notDeepEqual(lessonById('plotting').learningFocus,lessonById('rnaseq').learningFocus);
  assert.match(lessonById('plotting').inputs.zh,/结果表/);
  assert.match(lessonById('report').inputs.zh,/报告/);
  assert.match(lessonById('reconstruction').learningFocus[0].zh,/参考图/);
});

test('practice settings guide both the tutor and execution without resetting progress or method choices',async t=>{
  const f=fixture(t);
  for(const lesson of lessons){
    f.classroom.start(scope,lesson.id);
    const stepIndex=lesson.steps.findIndex(step=>step.methods?.length);
    const step=lesson.steps[stepIndex],method=step.methods.at(-1);
    f.classroom.navigate(scope,lesson.id,stepIndex);
    f.classroom.choose(scope,lesson.id,step.id,method.id);
    f.classroom.quiz(scope,lesson.id,step.quiz.answer);
    for(const compute of ['local','remote'])for(const dataScope of ['subset','full']){
      const {course}=f.classroom.settings(scope,lesson.id,{compute,dataScope});
      assert.equal(course.step,stepIndex);
      assert.equal(course.choices[step.id],method.id);
      assert.ok(course.reviewedSteps.includes(step.id));
      const plan=teachingPlan(lesson,{compute,dataScope},'zh');
      await f.classroom.teach(scope,lesson.id,{question:'这一设置下怎样练习？',language:'zh',requestId:`settings-${lesson.id}-${compute}-${dataScope}`});
      assert.ok(f.calls.at(-1).system.includes(plan));
      assert.ok(f.calls.at(-1).system.includes(method.name));
      const result=await f.classroom.execute(scope,lesson.id,{language:'zh',requestId:`execute-${lesson.id}-${compute}-${dataScope}`});
      const record=f.store.get(result.execution.id,scope.project);
      assert.ok(record.instructions.includes(plan));
      assert.equal(record.method,method.id);
      assert.equal(record.compute,compute);
      assert.equal(record.dataScope,dataScope);
      if(dataScope==='subset')assert.match(record.instructions,/does not subsample reads/);
    }
  }
});
