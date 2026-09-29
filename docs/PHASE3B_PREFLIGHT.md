2026-09-27 本轮仅离线工程与核账提案；正式预算、请求计数不变。当前启动器不能直接用于未批准的选择性复测，不请求key；先处理指定预留人工核账与冻结规则的具体待决。

2026-09-27 免费续行：调度器新增空证据零预留/零发送保护，本地真实宿主复测通过，入口哈希已更新。官方预算阻断与P3B05冻结次数限制未解除，不再次要求用户输入key。

# 最新准入状态：预算与冻结次数阻断

2026-09-27 已实际发送17次官方请求，认证成功且返回usage。密钥已按内存策略清除，**当前不是缺密钥阻断，不应重跑 live 启动器**。

费用 S=0.045224100、U=0.316972800、R=0 USD；下一次容量预留0.316972800将使累计准入达到0.679169700，超过原0.60总上限，也超过0.48正常计划门。无网络、无凭证的 `--prepare` 已实际返回 `INSUFFICIENT_REMAINING_CUMULATIVE_BUDGET`。P3B05三个正常请求已全部使用，冻结重复上限未改。

`.10` 本地凭证隔离、21项传输绑定、独立认证进程崩溃/账本恢复与完整排练通过；原预留不清零。官方 `.9` 原始失败与 `.10` 本地修复分别记录在[收口总结](PHASE3B_SUMMARY.md)和[判定](../audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/adjudication.json)。`MODEL_LIVE_TEST: RUN`，科学流程未通过；`NEXT_PHASE_AUTHORIZED: NO`。

---

以下为保留的历史记录，其中旧状态与旧操作提示不代表当前状态。以上方最新结论为准。

2026-09-27 继续执行更新：用户已输入密钥并激活原账本容量方法，调度器启动失败后密钥清除。启动失败现已修复并完整排练；当前仅待本地重新输入，不能再表述为用户从未配置。官方请求仍为 0，费用上界与传输绑定核查不变。[证据](../audit/phase3b/continuations/20260927T124908Z-recovery/repair-evidence.json)。

# Phase 3B 启动核对：仅待本地密钥

更新：2026-09-27T05:49:34.494170+00:00。原 USD0.60 累计授权、USD0.48 正常计划门、原任务集和次数上限继续有效，没有重开预算。原授权、方案、计划和补充指令的 SHA-256 见 [容量依据](../audit/phase3b/continuations/20260927T041019Z/capacity-proof.json)；原始核对保存在 [历史快照](../audit/phase3b/continuations/20260927T041019Z/baseline/docs/PHASE3B_PREFLIGHT.md)。

| 启动条件 | 当前结果 | 证据与边界 |
|---|---|---|
| 原正式授权及既有账本 | PASS | 原 grant SHA `394ab327b3b562b67da8090f65043f14c7ef04da5947a98a651fb946a77d4059`；没有重建或重置 |
| 唯一官方路径 | 文档核对 PASS | deepseek / deepseek-flash → DeepSeek-V4.1-Flash；`https://api.deepseek.com/anthropic/v1/messages`；native Messages；thinking disabled；无 beta |
| 凭证引用与无回显启动器 | 实现/合成测试 PASS | `env:DSH_SCIENCE_DEEPSEEK_API_KEY`；仅认证组件解析；实际 PTY 关闭 ECHO，无控制终端则拒绝 |
| 真实凭证就绪 | NO | 唯一启动阻断；没有搜索其他密钥或读取生产 auth |
| 完整输入费用上界 | PASS，保守容量推导 | 官方 1M 取 C=1,048,576；输入输出共用容量仍分别高估，不相减 |
| 全部计费输出上界 | PASS，协议依据 | native `max_tokens=2000`，thinking disabled；拒绝图像、服务工具、beta 和未批准模式 |
| 安装后真实 provider→本地 HTTP→持久账本 | PASS | 21项；实际最终序列化、预留、单次许可、零发送拒绝与崩溃保留预留 |
| 同一路径→官方 DeepSeek | NOT_RUN | 没有真实 key；首次官方调用不要求先有官方调用证明 |

[官方价格/映射/容量](https://api-docs.deepseek.com/quick_start/pricing/) 与 [官方 Messages 兼容说明](https://api-docs.deepseek.com/guides/anthropic_api/) 已重新读取并保存 HTML 哈希。按峰时、缓存未命中输入 USD0.30/M、输出 USD1.20/M：

`reserve = 1,048,576 × 0.30 / 1,000,000 + 2,000 × 1.20 / 1,000,000 = USD0.316972800`。

这是公开容量/计费协议支持的保守推导，并非精确 token 计数、供应商报价或账户硬限额。原 12,000 输入数字保留为规划估计；不使用通用 tokenizer、字符比例或单次 usage 降低预留。原账本 grant 不改写；认证启动时追加容量激活记录。正常准入要求 S+U+R+本次预留 ≤0.48，且累计始终 ≤0.60。真实终态 usage 结算并释放多余预留；取消、断流、崩溃或缺 usage 保留全额未知预留。一次未知 USD0.316972800 即可能使后续请求无法准入，不保证六类测试都能完成。

本地接收端只替代远端服务，合成 token 不代表官方认证。实际宿主及其固定 native DeepSeek adapter、序列化、Unix IPC、预算门均运行。每笔请求绑定 endpoint/model/mode/body SHA/output/owner，消费许可和持久化先于发送；篡改、复用、预算不足和账本写入错误收到零次请求。SDK 重试关闭；Reviewer 共用同一账本；未注册摘要/标题/压缩路径拒绝。官方模式固定 HTTPS 并保留证书校验，不接受本地目标覆盖。

无密钥/无网络的准备检查已通过。用户执行下列唯一 live 命令后，启动器在真实本地终端隐藏输入，复核价格/映射，按原冻结任务自动继续；无需重新批准每个步骤：

```sh
/usr/bin/python3 /Volumes/d/codex/ds_science/scripts/phase3b/launch_live.py --live
```

密钥只进入专用认证进程的内存管道，DSH/worker/kernel/browser 使用显式环境白名单。退出时停止宿主与认证服务、恢复隔离 profile 的 scripted 默认并保留账本。不承诺抵御同 UID 或管理员恶意篡改；计算仍为 SYNTHETIC_DEV_ONLY。


当前补充授权检查（2026-09-27）：.14安装、完整本地HTTP替身工程链、Python/R、只读浏览器和卸载重装已通过；指定第18笔追加式人工释放完成，原18条和17次发送保留。原账本 S=0.045224100、有效U=0、R=0，下一次容量预留0.316972800可由正常门容纳。已确认唯一当前入口条件为本地隐藏输入：获批resolver返回CREDENTIAL_REQUIRES_LOCAL_TTY；不是预算或case批准缺失。启动器--prepare不收费检查通过，--live只执行修复续行任务。证据见 audit/phase3b/continuations/20260927T151458Z-repair/local-results.json 与 credential-boundary.json。
