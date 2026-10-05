# 依赖锁说明

- `upstream.pnpm-lock.yaml` 是固定宿主commit的原文件副本；与源码锁SHA-256完全一致。构建依赖版本由此锁定，未修改解析规则或自动放行安装脚本。
- `phase1-installed-profile.pnpm-lock.yaml` 是主隔离profile在产品0.1.0-phase1.2 + test-driver0.0.5安装阶段的真实pnpm锁快照，不是当前已卸载profile的锁。它包含当时本机file:路径；旧测试tarball现保存在audit/phase1/artifacts。后续driver0.0.6只增加测试控制所需inject声明，精确tarball与hash由证据清单固定，真实clean install命令另有记录。
- 当前 0.9.4 产品没有非 peer 运行依赖，DSH peers 精确固定 0.2.0-rc.2，Cordis 精确固定 4.0.4；peer 由正在运行的同版宿主原生 profile resolver 提供。0.9.3 的 DSH 0.1.7-rc.2 声明和包继续作为不可变历史版本保留。
- `docs/UPSTREAM_LOCK.json`、`upstream.pnpm-lock.yaml`、Node 26.5.0 和 Phase 1 宿主构建完整性记录描述的是 0.1.7 历史基线。当前 DSH 0.2.0-rc.2 的官方 tag、npm 产物、运行环境和安装证据单独记录在 `audit/workbench-history/0.9.4/dsh-0.2-compatibility-20261005.json`；不伪造一个新的仓库内宿主 lockfile。
