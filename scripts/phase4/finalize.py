# -*- coding: utf-8 -*-
"""Append local Phase4/5 results without changing historical Phase0-3 acceptance."""
import datetime,hashlib,json,pathlib
from record import ROOT as R,AREA as A,LAYOUT as L
def read(p):return json.loads((R/p).read_text())
def save(p,x):
 q=R/p;q.parent.mkdir(parents=True,exist_ok=True);q.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n' if not isinstance(x,str) else x)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
at=datetime.datetime.now(datetime.timezone.utc).isoformat();plan=read('docs/PHASE45_TEST_PLAN.json');unit=read('audit/phase4/latest-unit.json');host=read('audit/phase4/latest-host.json');pkg=read('audit/phase4/package.json')
for index in [unit,host]:assert read(index['path'])['status']=='PASS'
assert read('audit/phase4/lifecycle-v2-closedown.json')['status']=='PASS'
assert read('audit/phase4/package-verification.json')['status']=='PASS'
closed=read('audit/phase4/closedown.json');assert closed['status']=='PASS'
observations={'at':at,'status':'PASS_OBSERVED','evidence_class':'OBSERVED_BROWSER_CUA','method':'Agent inspection of actual accessibility tree and screenshots; manually transcribed observations, not an exported DOM file','url':'http://127.0.0.1:19011/','session':host['session'],'before_restart':{'tool':'science_design_check','record':'record-73b26ffb-185e-4363-a07c-da4ddb19b339','finding':'PSEUDOREPLICATION','field':'replicate_level','status':'NEEDS_CORRECTION','scientific_validity':'NOT_ASSESSED'},'after_uninstall_reinstall_restart_and_reload':{'rounds':23,'steps':46,'tool_error':'REMOTE_LIVE_BLOCKED_NO_APPROVED_HOST_OR_BUDGET','model_label':'Scripted fixture (NOT DeepSeek tested)','old_events_visible':True},'before':read('audit/phase4/browser-before.json'),'after':{'models':{'requests':18,'events':77},'public':{'attempts':50},'facts':{'runs':4,'research_records':0},'domain_records':14},'comparison':'audit/phase4/lifecycle-v2-after.json and lifecycle-v2-closedown.json','screenshot_note':'Two CUA screenshots retained in task transcript; in-app content.export was unsupported. No PNG file export is claimed.','tab_closed':True}
assert observations['before']==observations['after'];save('audit/phase4/browser-observations.json',observations)
relay={'url':'https://chatgpt.com/c/6ab7a8ab-ef8c-83ea-99f0-cee65e718cee','authority':'User explicitly requested technical consultation after repeated errors; replies are not authorization','completed_consultations':[{'issue':'Unit ID regex, canonical temporary roots, profile YAML parse, remote uncertainty','advice':'Separate bounded unit grammar; exact semantic codes/fields; canonical normal fixture only; real config loader; atomic identity-bound dedup; lost response stays UNKNOWN; remote fixture is not live','applied':['unit.mjs','src/design.mjs','configure.py','src/remote.mjs']},{'issue':'Two real host tools never started failures, installed module syntax error','advice':'Final archive file-set syntax gate must stop packaging; bad alpha1 negative; fresh-process installed import/hash; actual preset normal+negative tools','applied':['pack-install.py','check-package.py','host.mjs'],'evidence':'audit/phase4/package-verification.json'},{'issue':'Repeated whole-database lifecycle hash mismatch','advice':'Attribute exact row differences; consistent ordered snapshot; separate stopped baseline/uninstall/restart; enumerate rather than ignore audit changes; preserve old SQLite UNKNOWN','applied':'Only extra audit row24 explains the original full dump hash; subsequent ordered-row exact comparison permits only explicit empty startup recovery/orphan checks and shutdown=true additions. No source rows modified.','evidence':['audit/phase4/lifecycle-first-diagnosis.json','audit/phase4/lifecycle-v2-uninstall.json','audit/phase4/lifecycle-v2-after.json','audit/phase4/lifecycle-v2-closedown.json']}],'private_conversation_exported':False,'credentials_or_research_data_sent':False}
save('audit/phase4/gpt-consultations.json',relay)
fail=read('audit/phase4/failures.json')
extra=[{'step':'Initial host launcher','error':'canonical host CLI path assertion','repair':'Resolve owned archive symlink to canonical CLI; retain locked bytes','status':'RETEST_PASS_REAL_HOST'}, {'step':'alpha1 installed tools import and two session starts','evidence':['audit/phase4/20260927T160212.533983Z-domain-host.log','audit/phase4/20260927T160330.204809Z-domain-host.log','audit/phase4/20260927T160330.087622Z-module-import.log'],'cause':'Missing register object closing brace; component tests had not imported tools entry','repair':'alpha2 fixes brace; final file-set syntax gate; alpha1 negative blocked; new-process installed import','retest':'audit/phase4/package-verification.json'}, {'step':'alpha2 native host remote error assertion','cause':'HarnessError public message hid REMOTE_LIVE_BLOCKED reason','repair':'alpha3 exposes bounded known DOMAIN_/REMOTE_ codes and compact history index','retest':host['path']}, {'step':'First lifecycle auxiliary read','error':'sqlite3.OperationalError: unable to open database file','evidence_class':'Transcribed tool output; current owned WAL database after close, no side files','repair':'Use existing project-locked Python for subsequent bounded auxiliary snapshots; do not alter DB journal mode','historical_SQLite_root_cause':'UNKNOWN'}, {'step':'Two lifecycle whole-dump equality assertions','cause':'Baseline preceded normal shutdown; shutdown appended audit row24','evidence':'audit/phase4/lifecycle-first-diagnosis.json','proof':'Omitting exactly that row from read-only serialized comparison yields original SHA; stored row never deleted','repair':'Separate stopped baseline and enumerate full ordered rows plus permitted audit additions','retest':'audit/phase4/lifecycle-v2-closedown.json'}]
for e in extra:
 if not any(x['step']==e['step'] for x in fail):fail.append(e)
save('audit/phase4/failures.json',fail)
tests=[]
for t in plan['tests']:
 e=[unit['path']] if t['id'] not in ['P4-08','P4-16','P4-17','P5-01','P5-02','P5-03'] else []
 if t['id'] in ['P4-07','P4-08','P4-09','P4-10','P4-11','P4-16']:e.append(host['path'])
 if t['id']=='P4-16':e+=['audit/phase4/lifecycle-v2-uninstall.json','audit/phase4/lifecycle-v2-closedown.json','audit/phase4/package-verification.json']
 if t['id']=='P4-17':e+=['audit/phase4/browser-observations.json','audit/phase4/lifecycle-v2-after.json']
 if t['id']=='P5-01':e+=['audit/phase4/host-lock.json','audit/phase5/examples/results.json','audit/phase4/package-verification.json','audit/phase4/lifecycle-v2-uninstall.json']
 if t['id']=='P5-02':e+=['audit/phase5/SBOM.cdx.json','audit/phase5/package-privacy.json','audit/phase4/package-verification.json','packages/dsh-lab-science-domains/NOTICE','audit/phase5/locks/pnpm-lock.yaml']
 if t['id']=='P5-03':e+=['docs/PHASE45_GETTING_STARTED.md','docs/PHASE45_COMPATIBILITY.md','docs/PHASE5_EVALUATION_PLAN.md']
 assert e and all((R/p).is_file() for p in e)
 tests.append({**t,'result':'PASS_LOCAL_SCOPE','evidence':e,'limitations':'No model, domain expert, live remote, independent researcher or general scientific PASS inferred'})
save('docs/PHASE4_TEST_RESULTS.json',{'at':at,'status':'PARTIAL','local_frozen_scope':'PASS','version':'0.4.0-alpha.3','core_version':'0.3.1-phase3b.14','plan_sha256':sha(R/'audit/phase4/frozen-plan.json'),'tests':[t for t in tests if t['id'].startswith('P4')],'unit_groups':len(read(unit['path'])['results']),'native_host_groups':len(read(host['path'])['results']),'REMOTE_SUBMIT_LIVE':'NOT_RUN','REMOTE_RECONCILIATION_LIVE':'NOT_RUN','REMOTE_EXECUTION_LIVE':'NOT_RUN','REMOTE_RUNTIME_ENABLED':False,'MODEL_LIVE_TEST':'NOT_RUN_THIS_PHASE','DOMAIN_SCIENTIFIC_EXPERT_REVIEW':'NOT_RUN','failures':'audit/phase4/failures.json'})
save('docs/PHASE5_TEST_RESULTS.json',{'at':at,'status':'PARTIAL','local_delivery_scope':'PASS','tests':[t for t in tests if t['id'].startswith('P5')],'same_model_three_arm_evaluation':'NOT_RUN','independent_researcher_trial':'NOT_RUN','new_scientific_prefix_rebuild_this_phase':'NOT_RUN_PHASE2_HISTORY_RETAINED','cross_platform':'NOT_RUN','release_or_push':'NOT_DONE','public_endpoint':'NOT_OPENED'})
state=read('PROJECT_STATE.json');parents=state['phase3']['original_parent_results'];assert len(parents)==34
save('docs/PHASE45_ACCEPTANCE_MAP.json',{'at':at,'original_34_preserved':parents,'original_parent_status_upgraded':False,'supplemental_tests':tests,'full_domain_methods':'NOT_IMPLEMENTED; bounded metadata methods only','three_arm_and_human_trial':'NOT_RUN','phase3b_current_official_retest':'NOT_RUN; historical failures unchanged'})
phase4_summary='''# Phase4 本地工程交付（2026-09-28）

**Phase4 整体 PARTIAL；已冻结的本地工程范围 PASS。** 最新用户指令授权继续后续阶段；旧 Phase3B 核心和验收身份不变。没有将 GPT 回复当作新增预算/主机授权。

新增可选原生包 `dsh-lab-science-domains@0.4.0-alpha.3`，5个工具与 `research-domains` preset。肿瘤、单细胞、转录组目录实现合成元数据检查、可追溯设计记录和不可变方法修订；缺字段、伪重复、配对缺失、组别/批次混杂、单位/物种不一致及确认性参数缺失均有明确负例。参数保留，不自动删除不利样本或决定确认性阈值。

Slurm 部分实现纯参数、回执解析及本地持久作业状态。并发同请求、写入失败零提交、提交响应丢失、重建 Journal 后对账、零/多/错误身份匹配、取消与失败均实际测试。产品没有可启用的远程 transport；默认拒绝，不能用工具参数传主机或绕过权限。模拟状态不构成 SSH/Slurm live 证据，也不保证远端 exactly-once。进程在持锁写入中崩溃后 stale lock 会拒绝继续；没有宣称自动恢复所有崩溃。

最终17组组件/模拟调度器测试与6组真实安装 DSH 工具测试通过。源码、发行包和安装文件11成员一致；在新 Node 进程导入实际安装入口；alpha1错误源码会阻断打包。真实浏览器显示具体设计错误和远程拒绝；卸载重装、重启、刷新回放后4个计算运行、14个领域记录和正式预算均未新增。关机/启动的审计追加逐条保留。见 [测试结果](PHASE4_TEST_RESULTS.json)、[验收映射](PHASE45_ACCEPTANCE_MAP.json)、[浏览器观察](../audit/phase4/browser-observations.json)。

原14组组件通过但alpha1宿主失败的历史未改；单位校验、临时路径、YAML读法、工具入口语法、错误码显示与生命周期校验失败均保留并定向复测。重复错误按用户要求向指定GPT咨询三次并落实有用建议，见 [往返记录](../audit/phase4/gpt-consultations.json)。首次整库摘要差异已精确定位为新增关机审计行；旧 SQLite 辅助错误仍为 UNKNOWN，不能混成同一已修复问题。

这些是开发者审查的有界元数据方法；不含 DESeq2/scRNA 数据分析方法依赖、不等于独立领域专家认可或完整研究设计能力。远程 live、模型领域选择和科学质量验收未运行，原34项父验收不升级。测试实例、端口、内核/认证入口已关闭，安装和证据保留。

安装包：[0.4.0-alpha.3](../dist/dsh-lab-science-domains-0.4.0-alpha.3.tgz)，SHA256 `'''+pkg['sha256']+'''`。核心仍 `.14`，源 commit 477b4f420553e8a52c2fbccc464d7561b239c443 的 DSH 0.1.7-rc.2。未修改生产版本、未发布、未 push。
'''
save('docs/PHASE4_SUMMARY.md',phase4_summary)
save('docs/PHASE5_SUMMARY.md','''# Phase5 本地交付（2026-09-28）

**Phase5 整体 PARTIAL；本机交付检查 PASS。** 本轮完成源码/包/安装一致性、隔离 profile 实际安装/卸载/重装、仓库外 CWD、Python/R真实计算和干净复跑、浏览器历史回放、依赖锁/限定范围SBOM、NOTICE与中文说明。不是整套科研产品发布候选通过。

Python/R均输出表和图，核查与干净复跑通过；沿用 Phase2 已锁定科学环境，未声称本轮再建第二prefix。[实际图表、回执与复跑](../audit/phase5/examples/results.json)、[合成示例报告](PHASE45_SYNTHETIC_REPORT.md)。合成示例由真实工具计算，报告由开发者整理，不是修复版 DeepSeek 验收成果。

[依赖清单](../audit/phase5/SBOM.cdx.json)列出58个当前独立profile组件；宿主及Python/R由附带锁定记录另行描述，不伪称完整系统SBOM。新增包只含11个发行成员，无测试driver；选定隐私标记和文件清单检查通过，不构成穷尽秘密扫描。首次原生安装实际发生npm下载，不能宣称全离线。

**尚未完成：** Phase3B修复版真实模型工作流、同模型/同任务/同资源三组比较、独立科研人员新用户试用、跨平台及生产兼容性、远程live、强内存/OOM保障。三组测试与具体未启用预算见 [评估方案](PHASE5_EVALUATION_PLAN.md)；原0.60未增加或挪用，模型新请求0。不能用开发者/fixture结果代替这些观察。

本轮累计账本不变：17次官方发送，18条请求预留记录；S=USD0.045224100，有效U=0，R=0。原指定USD0.316972800已按此前用户批准一次性核账释放，历史UNKNOWN/usage=null及槽位保留，非供应商零费用确认。正常剩余准入USD0.434775900，总批准剩余USD0.554775900；下一笔仍须预留USD0.316972800，62个剩余槽位不保证都可运行。

Phase3B `.14`入口无费用准备再次通过；当前认证进程已退出，密钥未保存。继续真实验收只需用户在本地终端隐藏输入，不需再批准同一预算：

```sh
/usr/bin/python3 /Volumes/d/codex/ds_science/scripts/phase3b/launch_live.py --live
```

入口按状态续行并跳过已完成项。不能恢复已清除密钥。所有旧失败、34项父验收、SQLite UNKNOWN和冻结历史保持。新扩展未加入冻结Phase3B安装。

测试实例及模型/公共API访问关闭；数据和已安装包停用保留。没有发布、push、开公网或修改生产DSH。完整用法与限制见 [中文说明](PHASE45_GETTING_STARTED.md)、[兼容矩阵](PHASE45_COMPATIBILITY.md)、[逐项结果](PHASE5_TEST_RESULTS.json)。
''')
save('docs/DELIVERY_INDEX.md','''# 当前交付入口

**整体状态 PARTIAL。** 原生核心 `.14` 与可选领域包 `0.4.0-alpha.3` 已形成可安装本地交付。Phase0—2和3A的历史成果保留；后续工程通过不等于真实科研验收完成。

- [Phase3B 最新修复状态与历史](PHASE3B_SUMMARY.md)：原失败未改；修复版真实模型测试仍待本地key。
- [Phase4 已实现和未实现的范围](PHASE4_SUMMARY.md)。
- [Phase5 本地交付与缺失评估](PHASE5_SUMMARY.md)。
- [实际合成图表与设计版本报告](PHASE45_SYNTHETIC_REPORT.md)。
- [中文运行说明](PHASE45_GETTING_STARTED.md)、[兼容矩阵](PHASE45_COMPATIBILITY.md)、[未启用模型对照方案](PHASE5_EVALUATION_PLAN.md)。
- [核心安装包](../dist/dsh-lab-science-0.3.1-phase3b.14.tgz)、[可选领域安装包](../dist/dsh-lab-science-domains-0.4.0-alpha.3.tgz)、[依赖清单](../audit/phase5/SBOM.cdx.json)。
- [当前34项映射及新增局部证据](PHASE45_ACCEPTANCE_MAP.json)、[Phase4证据清单](../audit/phase4/EVIDENCE_MANIFEST.json)、[Phase5证据清单](../audit/phase5/EVIDENCE_MANIFEST.json)。

产品没有声称与完整Claude Science等效。没有对外发布；所有运行只在隔离开发环境。完整真实科研工作流、独立Reviewer促成的真实模型修订仍须通过Phase3B，不应从本报告或本地脚本推断成功。
''')
state['implementation_status']='PARTIAL_PHASE4_LOCAL_ENGINEERING_AND_PHASE5_LOCAL_DELIVERY_COMPLETE_PHASE3B_REPAIR_LIVE_PENDING'
state['authorized_phase']='EXISTING_PHASE3B_REPAIR_PLUS_PHASE4_5_LOCAL_WORK_PER_LATEST_DIRECT_USER_REQUEST'
state['latest_authorization']={'source':'Latest direct user instruction to continue subsequent phases until completion','observed_at':at,'phase4_5_local':True,'phase3b_budget_unchanged_USD':'0.60','publication_push_or_public_service':False,'remote_host_or_resource_budget':False,'gpt_role':'Technical advice only, never authorization'}
state['next_action']='Local hidden-input Phase3B continuation; independent model comparison, expert trial and remote resources remain separately unrun'
state['NEXT_PHASE_AUTHORIZED']=False
state['next_phase_field_scope']='No further unplanned phase/public release; latest authorized Phase4/5 local work has been executed, incomplete scientific/remote evaluations remain explicit'
state['missing_or_unknown']=[
 'Current repaired core .14 official model retest NOT_RUN; authentication process exited and credential was deliberately not retained. Safe stateful continuation is ready.',
 'Historical 17 official sends / 18 reservations; P3B01 partial, P3B02/04/05/06 failed. Specified reservation18 was manually reconciled once under user approval; original UNKNOWN and consumed slots preserved. No budget blocker for one next request at this snapshot.',
 'SQLite historical auxiliary root cause remains UNKNOWN. Current Phase4 whole-dump difference separately proved to be shutdown audit row24, with original failure retained.',
 'Phase4 metadata/method tooling is bounded developer-reviewed synthetic design support; no independently expert-reviewed full domain analysis, remote live transport or model evaluation.',
 'Phase5 same-model three-arm comparison, independent new-user trial, other platforms, production0.1.1-rc.2 compatibility and general scientific competence NOT_RUN.',
 'SYNTHETIC_DEV_ONLY; reviewed recipes only; no real private/clinical data, arbitrary generated code, strong same-UID isolation or hard memory/OOM guarantee.',
 'Phase3 first-release sources and entity catalog remain bounded; NCBI contact registration needed before distribution; no new public API requests in Phase4/5.',
 'Claude Science restricted internals/licensing and full inventory remain UNKNOWN outside Phase0 bounded review; no proprietary implementation copied.' ]
state['phase4']={'status':'PARTIAL','local_engineering':'PASS','source_version':'0.4.0-alpha.3','package':'dist/dsh-lab-science-domains-0.4.0-alpha.3.tgz','sha256':pkg['sha256'],'summary':'docs/PHASE4_SUMMARY.md','tests':'docs/PHASE4_TEST_RESULTS.json','manifest':'audit/phase4/EVIDENCE_MANIFEST.json','domain_scope':'Bounded synthetic metadata and method versions','remote_live':'BLOCKED_NO_APPROVED_HOST_OR_BUDGET','MODEL_LIVE_TEST':'NOT_RUN_THIS_PHASE','test_instances_stopped':True,'closed_at':at}
state['phase5']={'status':'PARTIAL','local_delivery':'PASS','summary':'docs/PHASE5_SUMMARY.md','tests':'docs/PHASE5_TEST_RESULTS.json','manifest':'audit/phase5/EVIDENCE_MANIFEST.json','three_arm_comparison':'NOT_RUN','independent_user_trial':'NOT_RUN','publication':'NOT_DONE','new_model_requests':0,'closed_at':at}
state['phase3']['current_build']='0.3.1-phase3b.14';state['phase3']['technical_readiness_scope']='Repaired core .14 local checks pass; official repaired workflow still NOT_RUN. Later local Phase4/5 work is separately authorized and recorded.'
save('PROJECT_STATE.json',state)
for file,entry in [('docs/DECISION_LOG.md','''\n## Phase4/5 续行决定（2026-09-28）

最新直接用户指令授权后续阶段；保留已有预算、数据和发布边界。将可选领域能力放到独立原生addon，冻结的核心.14、提示、测试身份与Phase3B profile不变。addon的4.0记录命名空间不替换核心执行schema2.0/科研schema3.x。远程transport保持禁用；纯Slurm参数和模拟调度状态不算live。先做可独立的工程交付，模型、领域专家、远程和独立用户缺口不掩盖。具体实现与证据见PHASE4_SUMMARY/PHASE5_SUMMARY。GPT三次技术咨询只用于诊断，未授予预算/主机或改变验收标准。
'''),('docs/IMPLEMENTATION_BACKLOG.md','''\n## 2026-09-28 当前待办与已完成增量

- 已完成：可选三领域合成元数据检查、不可变方法修订、默认拒绝的远程接口及本地状态测试；native install/call/uninstall/reinstall/restart/browser；Python/R真实计算复跑；源码/包校验、依赖清单、中文说明。
- 立即可续：用户本地隐藏输入后，运行现有Phase3B修复验收；原0.60/0.48/80门不变。完整真实工作流、Reviewer、ClaimRevision和20语义观察尚不能标PASS。
- 尚未完成：领域专家方法审查和完整领域分析；批准主机上的SSH/Slurm；同模型三组评估；独立新用户/跨平台/生产兼容；硬内存/OOM。原34项不删除、不降标准。
- 交付仍为本地开发版本，不发布、不push、不开放公网。详见DELIVERY_INDEX.md。
''')]:
 q=R/file
 if entry not in q.read_text():q.write_text(q.read_text()+entry)
for phase in [4,5]:
 paths=set((R/f'audit/phase{phase}').rglob('*'))
 if phase==4:paths.update((R/'packages/dsh-lab-science-domains').rglob('*'));paths.update((R/'scripts/phase4').rglob('*'));paths.update((R/'tests/phase4').rglob('*'))
 paths.update(p for p in (R/'docs').glob('PHASE4*'));paths.update(p for p in (R/'docs').glob('PHASE5*'));paths.add(R/'docs/DELIVERY_INDEX.md')
 selected=[p for p in paths if p.is_file() and p.name!='EVIDENCE_MANIFEST.json' and '__pycache__' not in p.parts]
 save(f'audit/phase{phase}/EVIDENCE_MANIFEST.json',{'schema_version':'1.0','phase':phase,'at':at,'status':'PARTIAL','evidence_class':'LOCAL_EXECUTION_AND_BROWSER_OBSERVATION_WITH_DECLARED_FIXTURES','upstream_commit':'477b4f420553e8a52c2fbccc464d7561b239c443','core_package_sha256':'9c39d5bf5606e8d87899205549a7991e6341cc88df329ac7ad2ac310222bfdab','addon_package_sha256':pkg['sha256'],'original_acceptance_unchanged':True,'files':[{'path':str(p.relative_to(R)),'sha256':sha(p),'bytes':p.stat().st_size} for p in sorted(selected)],'limitations':['No new official model or public scientific API requests','Local scheduler fixtures are not SSH/Slurm live','No independent expert or new-user evaluation','Browser accessibility/screenshot observations are transcribed; screenshots exist only in tool transcript']})
root=read('audit/EVIDENCE_MANIFEST.json')
for phase in [4,5]:root['phase'+str(phase)]={'status':'PARTIAL','manifest':f'audit/phase{phase}/EVIDENCE_MANIFEST.json','manifest_sha256':sha(R/f'audit/phase{phase}/EVIDENCE_MANIFEST.json'),'summary':f'docs/PHASE{phase}_SUMMARY.md'}
root['latest_project_state_sha256']=sha(R/'PROJECT_STATE.json');root['latest_snapshot_at']=at;save('audit/EVIDENCE_MANIFEST.json',root)
print('PASS Phase4/5 results, parent mapping, summaries, state and evidence manifests; overall remains PARTIAL')
