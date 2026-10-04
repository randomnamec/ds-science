# Git 仓库收录范围

本仓库保存 Science Workbench 0.9.3 服务器修复候选的源码、195 项技能、MCP 接口、Docker/nf-core 支持、测试、架构图、交付文档、选定发布包和工程验证摘要；不可变的 0.9.2 包继续保留。历史独立实现包保留在 `packages/`，当前入口为 [交付索引](DELIVERY_INDEX.md)。

K-Dense 技能固定在 `065b734670d7d990627dbc06a05b5a99be33f1f1`，保留原文件、许可和执行权限；四项有独立分发限制的文档技能未纳入。Git 同步不改变任何第三方许可，也不代表其全部科学流程经过验证。

`.gitignore` 排除本地密钥、宿主配置、运行目录、原始日志、Claude 安装包及提取内容。这些文件仍保留在原工作目录。历史文档中指向未收录审计文件或旧中间包的链接仅在原工作目录可用；不要把缺失的本地证据理解为新的验收结果。

当前发布包与验证摘要已收录，克隆后可执行：

```sh
node --test tests/workbench/unit.test.mjs tests/workbench/kdense.test.mjs
node packages/dsh-science-workbench/bin/science.mjs skills verify
python3 scripts/workbench/package.py
```

重新生成 K-Dense 索引需要 Python 和 PyYAML，输入是已收录的固定上游 Git tree、许可证和原始技能文件：

```sh
python3 scripts/workbench/index_kdense.py
```

原生 DSH 联调脚本依赖本地隔离宿主布局，克隆仓库不会自动安装宿主、恢复会话、启动 Docker 分析或调用付费模型。71 项检查属于 0.9.2 既有工程验收；0.9.3 的服务器摘要和版本化发布/安装清单已收录。完整 nf-core/rnaseq 已在当前服务器以本地真实 FASTQ 跑通，真实模型科研流程仍为 `NOT_RUN`。

首次同步时已从 Git 暂存区导出干净副本，23 项单元检查、技能资源校验和确定性重新打包均通过，生成的 0.9.2 包与既有交付哈希一致。记录见 [Git 快照验证](../audit/git-sync/verification.json)。服务器候选当前为 0.9.3；`scripts/workbench/package.py` 将每个版本的清单写入 `audit/workbench-history/<version>/package.json`，避免覆盖旧审计。
