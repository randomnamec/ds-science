# Phase 1 本地合成示例

本阶段已完成验证并停止：两个测试宿主均已退出，产品插件与测试 provider 已从两个专用 profile 卸载；源码、安装包、项目 ID 和历史仍保留。这里的命令只用于再次进行本阶段隔离验证，不能复制到生产 DSH_HOME。

宿主来自固定 commit 的本地构建，入口为 `.phase1/upstream/apps/cli/lib/bin.js`；不要直接运行 PATH 中的 `dsh`。现有生产 0.1.1-rc.2 不受这些脚本管理。使用已有 Node v26.5.0，专属 pnpm11.7.0；宿主依赖已安装且 lifecycle 默认禁用。完整来源、构建命令和 hash 见 UPSTREAM_LOCK、DEPENDENCY_REVIEW 与 locks。当前源码构建布局不要添加根 package.json，原因见 COMPATIBILITY。

## 再次安装与启动

在本目录执行以下步骤。`prepare-integration` 会重建小型合成 fixture（包括用于权限失败的 mode000 文件），不读取真实数据；它保留 science-state 与历史。先确认专用实例已经停止。

```sh
cd /Volumes/d/codex/ds_science
python3 scripts/stop-isolated-host.py
python3 scripts/record-command.py prepare-synthetic . node scripts/prepare-integration.mjs
python3 scripts/local-plugin.py pack
python3 scripts/local-plugin.py install
python3 scripts/record-command.py pack-test-driver .phase1/test-driver pnpm pack --pack-destination ../../audit/phase1/artifacts
python3 scripts/record-command.py install-test-driver . node .phase1/upstream/apps/cli/lib/bin.js plugin --profile science add /Volumes/d/codex/ds_science/audit/phase1/artifacts/phase1-test-driver-0.0.6.tgz
python3 scripts/run-isolated-host.py
```

`run-isolated-host.py` 使用必要环境白名单、专属 HOME/DSH_HOME、回环 18971、macOS Seatbelt 与 Node 拦截层。日志中的启动 token 在保存前脱敏。CLI 的认证浏览器链接只能在本机使用；本项目测试从 localhost 的 test-only 入口在内存中取得链接，绝不保存或展示其 token。不要关闭沙盒或向 profile 填入真实凭证来使测试通过。

三个工具的界面由原生通用卡提供。展开“Called tools”及工具行，可查看项目、状态、SHA-256 和时间。测试 provider 的名称明确标注 Scripted fixture (NOT DeepSeek tested)。它只识别下列格式，工具仍由真实宿主执行：

```text
P1_CALL {"tool":"science_doctor","args":{}}
P1_CALL {"tool":"science_project_open","args":{"project":"A"}}
P1_CALL {"tool":"science_file_fingerprint","args":{"project_id":"替换成真实 project_id","relative_path":"known.txt"}}
```

在 workspace A 的 Lab Science · Phase 1 preset 会话内操作；不能把 B 的 project_id 用于 A。启动白名单只含 `.phase1/projects/A` 和 B。默认文件上限16MiB；测试 override 为64KiB、4秒。取消测试仅对小型 cancel.bin 的真实 ReadStream 增加测试专属节流，不伪造字节/取消结果。按“Stop generating”后会话停止，工具显示 SCIENCE_CANCELLED，不能显示成功摘要。

## 测试与回放

另一个终端运行：

```sh
python3 scripts/record-command.py contract-tests . node tests/integration/host-tests.mjs
python3 scripts/record-command.py browser-tests . node tests/integration/browser-tests.mjs call
```

浏览器测试使用本机 Chrome、新临时 profile、回环网络策略；不打开已有浏览器用户资料。每次保存独立日期目录中的截图、可见文本及 JSON。Chromium 启动需要本地 Unix socket；策略仅为这次受限测试进程设置，不改变系统全局安全策略。

回放验证的实际执行顺序是：先完成 browser call → 停宿主 → 改 `.phase1/projects/A/browser.txt` 合成内容 → 用同一专属 DSH_HOME 重启 → `browser-tests.mjs replay`。脚本断言旧摘要仍在、刷新没有增加 calls/streams/tool-result，再显式重算并比较新摘要。`audit/phase1/browser-baseline.json` 与日期目录记录本次已运行结果。不得把单纯刷新页面或相同文件重算称为重启回放测试。

`tests/integration/clean-install.mjs` 对另一个从未使用的 `.phase1/clean-dsh-home`、端口18972验证同一包的全新安装。已用过的 clean home 不会被 prepare-clean-profile 自动覆盖；再次验证需另建明确命名的实例并相应调整脚本，或保留既有结果。

## 卸载与结束

```sh
python3 scripts/record-command.py live-dispose . python3 tests/integration/lifecycle-tests.py disable
python3 scripts/stop-isolated-host.py
python3 scripts/local-plugin.py uninstall
python3 scripts/record-command.py remove-test-driver . node .phase1/upstream/apps/cli/lib/bin.js plugin --profile science remove phase1-test-driver
python3 scripts/record-command.py cleanup-overrides . node scripts/cleanup-profile.mjs
```

卸载前后保留历史和 science-state，不删除整个 DSH_HOME 掩盖问题。清理脚本仅移除本项目的科研 override 和 scripted 默认模型，保留禁止外部 provider/上传等隔离设置。实际卸载后曾重启宿主、创建普通会话并在真浏览器读取旧卡；即使插件缺失，持久结果可由通用卡显示。

不自动删除约数 GiB 的上游构建/开发依赖，避免丢失复核所需环境。`dist/` 只有产品 tarball 及摘要；旧包和测试 provider 位于 `audit/phase1/artifacts/`，不能作为产品科研能力发布。当前 LICENSE 为 UNLICENSED（未获公开发布许可），上游 MIT 声明保留在其独立目录。

MODEL_LIVE_TEST: NOT_RUN。Python/R、文献连接器、Reviewer、远程计算与 Phase 2 均未启动；下一阶段需要另行授权。
