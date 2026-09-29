# 依赖锁说明

- `upstream.pnpm-lock.yaml` 是固定宿主commit的原文件副本；与源码锁SHA-256完全一致。构建依赖版本由此锁定，未修改解析规则或自动放行安装脚本。
- `phase1-installed-profile.pnpm-lock.yaml` 是主隔离profile在产品0.1.0-phase1.2 + test-driver0.0.5安装阶段的真实pnpm锁快照，不是当前已卸载profile的锁。它包含当时本机file:路径；旧测试tarball现保存在audit/phase1/artifacts。后续driver0.0.6只增加测试控制所需inject声明，精确tarball与hash由证据清单固定，真实clean install命令另有记录。
- 产品没有非peer运行依赖，DSH peers精确固定0.1.7-rc.2，Cordis精确4.0.4。peer由正在运行的同一锁定宿主原生profile resolver提供；产品本体来自tarball而非workspace/link。本轮不生成虚构的npm版本/发布物锁来代替源码与实际安装证据。
- Node26.5.0、pnpm11.7.0和宿主构建产物完整性在docs/UPSTREAM_LOCK.json及audit/phase1/host-build-integrity.json。未升级全局包。
