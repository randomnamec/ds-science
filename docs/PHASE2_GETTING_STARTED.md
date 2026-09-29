# Phase 2 本地复核说明

已测试平台：macOS arm64 15.6.1、Node 26.5.0，固定 DSH 0.1.7-rc.2 / `477b4f420553e8a52c2fbccc464d7561b239c443`。当前所有本阶段实例已停止；以下是可重复的复核步骤，不会自动执行。生产 DSH 0.1.1-rc.2 不在这些命令的目标内。

发行候选是 `dist/dsh-lab-science-0.2.0-phase2.14.tgz`，SHA-256 为 `c9cde6b4eefb7bfc8a0c2b1287139556b84cb9ca2d2275e225451b6559462978`。本项目尚未公开发布。产品 tarball 包含运行模块、worker、schema、合成代码、环境锁与显式 launcher/bootstrap；不含测试 provider、运行密钥或 Python/R 二进制。

## 安装布局

本次实际隔离根为 `/Volumes/d/dsh-science-phase2-jk64pmrh`，在开发仓库之外。`host/` 是固定源码构建的依赖闭包；`env1/`、`env2/` 是独立的真实安装；`dsh-home/` 和 `second/dsh-home/` 为两个独立 profile。源码运行不依赖此特定目录名，但配置必须是实际 canonical 绝对路径。

可用 `dist/dsh-host-0.1.7-rc.2-477b4f4-osx-arm64.tgz` 在新的专属目录解包相同宿主闭包，验证 CLI SHA-256 `935e95d05f4dc70a8a013eea59da80028946b5c139e45c6351dcaf2810ca00a1`，再用其 `cli/lib/bin.js`。此闭包是本地验证产物；Node 本身须另有已验证版本，不自动安装系统软件。

在专属 `DSH_HOME/profiles/science/package.json` 声明原生 base/web bundles，之后用固定宿主原生命令安装：

```sh
DSH_HOME="$DEV/dsh-home" HOME="$DEV/home" "$NODE" "$DEV/host/cli/lib/bin.js" plugin --profile science add "$DEV/releases/dsh-lab-science-0.2.0-phase2.14.tgz"
```

`DEV`、`NODE` 是任务专用变量，分别指向已创建的隔离根和已验证的 Node 路径。不要把 `HOME` 设置为真实用户目录来复用登录状态。profile 的 `lab-science-projects` 明确给出 stateRoot、A/B 合成项目根及 `SYNTHETIC_DEV_ONLY`；不能由模型参数新增目录权限。

固定版本不会因为已有依赖重新安装而自动重新启用被停用的 bundle。必要时通过原生插件管理器明确启用；broker 被停用后应重新运行显式 launcher，doctor 不会后台创建环境或执行器。

## 环境和启动

审核后的 micromamba 2.3.3 二进制 hash 保存在安装包内的 [locks/micromamba-binary.json](../packages/dsh-lab-science/locks/micromamba-binary.json)。从安装包显式运行：

```sh
python3 "$INSTALLED/runtime/bootstrap.py" --area "$DEV" --prefix "$DEV/env" --micromamba "$DEV/bin/micromamba"
```

默认离线，使用该专属根的包缓存。需要重新下载时可显式指定 `--allow-download`，URL/版本/build/SHA-256 已固定；环境创建仅限隔离子目录。运行时、doctor 和插件加载均不下载。193 个包的归档 hash、许可和 lifecycle 检查证据在 `audit/phase2/environment-lifecycle-review.json`；第二 prefix 的实际重建日志为 `audit/phase2/logs/20260926T154355.269499Z-packaged-bootstrap-env2.json`。早期直接安装的 env2 已移为 `env2-initial-unused`，不拿它冒充发行包 bootstrap 的验证。

`launch.json` 使用包 README 中列出的字段：`mode`、`area`、`prefix`、`dsh_home`、`host_cli`、`node`、`profile`、`port`、`project_roots`。示例结构：

```json
{
  "mode": "SYNTHETIC_DEV_ONLY",
  "area": "/absolute/dedicated-area",
  "prefix": "/absolute/dedicated-area/env",
  "dsh_home": "/absolute/dedicated-area/dsh-home",
  "host_cli": "/absolute/dedicated-area/host/.packages/d5208b8b70885425/lib/bin.js",
  "node": "/absolute/verified-node/bin/node",
  "profile": "science",
  "port": 18981,
  "project_roots": ["/absolute/dedicated-area/projects/A"]
}
```

示例路径是占位符，必须换成实际路径；`host_cli` 取 `realpath` 后的入口。profile 的目录授予须与配置一致。开发 CWD 的祖先 `package.json` 若受策略限制，用 `declared_manifests` 明确授予该文件读取权限；不移走清单，不设置 NODE_PATH。

```sh
python3 "$INSTALLED/runtime/launch.py" --config "$DEV/launch.json"
```

宿主只监听 loopback；broker 经私有 Unix socket 通信；每个内核有单独的 OS 文件/网络策略。Web token 只用于本地浏览器认证，不复制到证据、日志或聊天。缺 prefix、R 或 Python 时 doctor 应报告 UNAVAILABLE；先修复显式环境配置，不使用外部模型兜底。

## 实际合成流程

依次调用 `science_project_open`、`science_snapshot_register`，然后分别以 `language: python/r`、`code_id: analysis`、`parameters: {seed: 7, scale: 1}` 创建配方。执行时给新的 request_key；同 key 重试返回已登记运行。再调用 `science_check`、`science_reproduce` 和 `science_report`。首次成功的 reproduction 仍为 NOT_RUN，直到有独立复跑记录。

输入位于包内 `examples/data.csv`。真实算法从 CSV 计算 n=6、100/70、差值 -30；输出为 summary.csv、plotdata.csv、plot.png。检查和报告不能当成生物学结论。可对照 `audit/phase2/example-artifacts/index.json` 中两处环境、两语言、初次与干净复跑共八个导出的运行。

本阶段离线自动测试另装 `audit/phase2/phase2-test-driver-0.0.3.tgz`；其 scripted provider 无任何模型推理，绝不可用于宣称 DeepSeek 已验证。源代码在 `tests/phase2/driver/`，测试入口/命令与所有失败重试在 `docs/PHASE2_TEST_RESULTS.json`。测试 harness 的 `.phase2/layout.json` 只用于本仓库复核，产品 launcher 不读取它。

现有隔离数据要再次复核，可原生安装产品/driver，再恢复 `audit/phase2/lifecycle-profile-main/active.yml` 到**该专属** profile；用 `scripts/phase2/host.py start <label> <cwd>` 启动。测试会新增合成运行，须使用新标签并保留旧证据。不要运行初始准备脚本覆盖已经存在的审计或 profile。

## 停止、卸载与保留数据

通过原生插件管理器停用产品 bundle，可观察科研工具撤销、broker/两内核退出、socket/连接文件删除。停止 launcher/宿主后，用同一个专属 `DSH_HOME` 的固定 CLI 执行 `plugin --profile science remove dsh-lab-science phase2-test-driver`。`scripts/phase2/native-package.py`、`profile-config.mjs` 是本次已测试的隔离安装/卸载记录入口；恢复 unrelated offline 配置，不删除科学事实和 sealed 成果。

不手工读取 Jupyter connection JSON、真实用户 Cookie、凭证或私有会话。服务停止并不删除 SQLite、快照、图表、原始失败记录和测试日志。敏感数据、任意生成代码、强内存隔离和跨平台使用仍不在本阶段支持范围。
