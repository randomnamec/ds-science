# Phase 2 子测试计划（冻结 JSON 的可读视图）

原始可执行计划在 2026-09-26T14:57:12.818990+00:00、实现前冻结为 `docs/PHASE2_TEST_PLAN.json`；摘要见 `audit/phase2/frozen-plan.sha256`。本 Markdown 在收尾时生成，不能代替原始冻结时间证据。24 类不是测试总数；每一类的具体断言、模式和证据由结果文件逐项列出。

数值容差：绝对 `1e-10`、相对 `1e-8`；计数、表头、样本/组、单位与排序精确比较；禁止非预期 NaN/Infinity。图像验证真实 PNG 解码、至少 320×240 和非均匀像素；比较底表数值，不声明像素/字节相等。

OOM 在实现前已经列为条件 NOT_RUN：没有安全硬内存配额，不通过耗尽主机强行测试。其余必需断言不能被测试总数替代。

| ID | 类别 | 冻结断言 | 原父项 |
|---|---|---|---|
|P2-01|安装与解析|保留根清单；旧策略真实失败、新声明可读策略成功；tarball 在仓库外安装；开发/无关 CWD 同入口启动；全部运行资源位于安装闭包|A01|
|P2-02|环境|独立 Python/R prefix 实际版本和 ready 握手；白名单环境、全局元数据不变；缺依赖 doctor 明确失败|C01,C02,F04|
|P2-03|Python 持久|相同 kernel 连续写读变量且 PID/generation 不变；另一项目与 agent 读不到|C01,A03|
|P2-04|R 持久|真实 IRkernel 连续写读变量且 PID/generation 不变；另一项目与 agent 读不到|C02,A03|
|P2-05|调度与归属|同 kernel 串行；并发不同 scope 无串线；request key 幂等；旧 generation/msg_id/迟到输出不改变已封存回执|E03,C08|
|P2-06|完成语义|Python raise/R stop 失败且 kernel 存活；warning/stderr 区分；伪造成功 stdout 无效；成功 request 的进程退出码 null|C05,C08|
|P2-07|输入登记|实际字节快照/hash；源文件变更/删除后旧 recipe 仍可运行；读取竞态拒绝；代码同样冻结|C06,E02|
|P2-08|文件边界|绝对/../跨项目/symlink/hardlink/FIFO/超限拒绝；执行只接受审核目录清单内代码；kernel 对外文件访问拒绝|A03,E02,E06|
|P2-09|成果封存|staging→hash manifest→seal→登记；缺输出不得 succeeded；旧版本不覆写；篡改后新 check 失败且旧回执不变|E04,C06|
|P2-10|事务恢复|revision 冲突；并发/重复提交；staging、seal 后、DB 提交前后故障；对账孤儿/不完整，不伪称 exactly-once|E03,C07|
|P2-11|Python 完整示例|安装插件经真实 DSH 工具计算 12 行 CSV，汇总/绘图数据/PNG、receipt、版本、oracle check；首次 reproduction NOT_RUN|C03,F02|
|P2-12|R 完整示例|同 11 但真实 R/IRkernel，不由 Python 代算|C02,C03,F02|
|P2-13|干净复跑|两语言新 kernel 新工作目录；仅登记输入/代码/参数/环境；比较表格与绘图数据及解码 PNG 结构|C03|
|P2-14|脏状态负例|初始化隐藏变量后交互执行成功；同 recipe 干净失败；补全初始化产生新 recipe，复跑成功，旧失败保持|C04|
|P2-15|身份与环境|数据/代码/参数/环境各变更生成新标识；实际解释器/包信息登记，与声明分开|C06|
|P2-16|取消|两语言执行前、排队、运行中取消；中断→最多 5s 宽限→拥有进程终止；terminal 不翻转、旧 kernel 不复用|C05|
|P2-17|限额与崩溃|两语言超时、日志限额、进程崩溃；输出文件限额；OOM 仅硬内存限额可安全验证时执行否则 NOT_RUN|C05,E06|
|P2-18|宿主恢复|执行中宿主/worker 退出；重启恢复持久事实；不自动执行；未完成 unknown；孤儿只按拥有身份清理|C07|
|P2-19|反伪报|未运行/运行错误/缺输入/缺产物/伪造 receipt 均不能签发成功或 reproduced；模型不能写状态/hash|C08|
|P2-20|有限隐私|审环境、日志、发行物；外网探针与合成秘密 canary；拒绝富 HTML/SVG/外链；连接密钥/token 不入日志/包|E01,E05,E06,E07|
|P2-21|浏览器与回放|真实浏览器显示两语言成功/错误/取消/版本/图/复跑；移动原工作文件并重启后历史一致；无隐式重算|A04|
|P2-22|卸载重装|真实卸载清理注册/worker/kernel/listener/连接文件；保留数据；重装恢复项目和历史|A02,C07|
|P2-23|第二 prefix|由环境锁重新安装到独立 prefix；从发行包运行两语言示例与 check；不依赖开发源码/CWD|C03,F01|
|P2-24|回归与证据|当前包回归 Phase1 三工具及 A01/A02/A04；schema v1/v2 兼容；报告 synthetic/所有 ID；历史 hash 保持|A01,A02,A04|

测试覆盖补充见 [PHASE2_TEST_PLAN_ADDENDUM.md](PHASE2_TEST_PLAN_ADDENDUM.md)，不改变原始阈值或必需性。
