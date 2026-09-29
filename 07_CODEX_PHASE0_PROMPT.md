请开始执行 dsh-lab-science 科研 Harness 插件项目的 Phase 0，设计包目录为我提供的目录。

先读取 06_CODEX_MASTER_PROMPT.md，再阅读其余设计文件。当前只授权 Phase 0：本机有界只读盘点、公开仓库/文档调研、来源/许可核对、组件拆解与设计差距分析。

目标是明确可以真实借鉴和复用哪些组件，以及独立 DSH 插件怎样实现；不是去取得闭源模型源码，不是先复制所有 skills，也不允许先修改生产配置。

重点检查：
1. 当前机器真实安装的 DSH、Claude Science、Codex、科研插件；不存在则如实记录。
2. deepseek-ai/deepseek-harness 的原生扩展点及锁定版本。
3. OpenAI Life Science Research 插件的 README/router/manifest；区分源码可读与复用许可。
4. anthropics/life-sciences 与完整 Claude Science 的区别。
5. 社区 biociao/dsh-science 是否适合做依赖或局部参考；OpenScience 可复用部分与第三方来源风险。

不得读取或输出凭证值、私有会话、用户原始科研数据。排除 conda/pkgs、node_modules、大数据和缓存；不安装依赖、不执行未知脚本、不调用收费模型、不反编译受限软件、不覆盖全局配置。

可以在新项目的 audit/ 和 docs/ 目录生成审计文件及下载明确许可的公开文本用于本地研究；不得把专有第三方代码打入项目发行源码。现有未提交修改保持不动。

交付：ENVIRONMENT_AUDIT.md、SOURCE_ACCESS_MATRIX.md、LICENSE_REUSE_MATRIX.md、REFERENCE_DESIGN_MAP.md、DSH_EXTENSION_VERIFICATION.md、GAP_ANALYSIS.md、IMPLEMENTATION_BACKLOG.md、DECISION_LOG.md、EVIDENCE_MANIFEST.json，并更新 PROJECT_STATE.json。

每个外部设计结论包含 URL/commit/path（可获得时）、证据类别和限制。当前设计中的候选接口不得标成已验证接口；未知项标 UNKNOWN，独立部分继续。

结束时给出一个有依据的推荐：原生独立插件、依赖社区 dsh-science、或局部复用后独立实现；列出理由和 Phase 1 的明确范围，然后停止。不要无期限搜索，也不要自动进入编码/安装阶段。
