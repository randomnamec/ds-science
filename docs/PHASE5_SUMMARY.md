<!-- POST_LIVE_CLOSEOUT_START -->
2026-09-28 当前结论：**Phase3B / Phase3 整体 PARTIAL，已停止模型请求。** `.14` 真实运行新增15次官方发送，检索、可定位证据和初始主张登记成功，但完整科研工作流失败。`.16` 为本轮离线修复候选，真实宿主定向工程测试通过，DeepSeek复测 **NOT_RUN**。下面旧段落是各时点历史，旧启动命令、费用与“待输入key”不再代表当前操作。

本页下方费用、待key和核心版本是先前本地交付时的快照。现已观察到`.14`官方流程失败，最终离线核心候选是`.16`；可选领域包alpha.3仍仅与`.14`组合验证。原本地测试结果保留，未把模型失败改成成功。当前模型累计32发送/33预留，正常门拒绝下一笔，所有测试已停止。详见[Phase3B总结](PHASE3B_SUMMARY.md)。
<!-- POST_LIVE_CLOSEOUT_END -->

# Phase5 本地交付（2026-09-28）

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
