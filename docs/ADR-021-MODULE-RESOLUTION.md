# ADR-021：根开发清单、权限与可移植安装

采用：保留根 `package.json`，修正隔离启动策略的声明读取权限；不修改上游、不关闭 peer/兼容检查、不通过移走清单启动。

上游固定为 `477b4f420553e8a52c2fbccc464d7561b239c443`。`packages/boot/app-boot/src/profile-resolution/resolver.ts` 的 self-reference 判断读取最近的祖先清单。旧隔离策略允许文件元数据探测，却拒绝开发根清单内容；存在但不可读的清单使 self-reference 分支返回空值，影响原生解析。Phase 1 的“新增清单后失败”是事实，但“有清单就不能运行”不是根因。

同一源码、同一 CLI 字节、同一根清单的真实 A/B：旧策略 139 项插件导入失败；只增补该 `package.json` 的 literal 读取许可后 ready，失败导入为零。见 `audit/phase2/module-resolution-runtime.json`。未授权整个开发仓库读取。安装包 launcher 用 `declared_manifests` 明确声明这一读取需求；无关 CWD 不依赖开发根文件。

原有固定构建依赖闭包被整理到仓库外的独立宿主目录，保留 591 个已安装依赖与必要 hoisted 别名、许可证文件，所有闭包链接留在安装目录内。CLI SHA-256 与 Phase 1 相同。此方法不把 npm 同名版本当作相同产物，不解析 master/latest，也不把失败的 `pnpm deploy --offline` 当成功。闭包可追溯到 `audit/phase2/host-closure.json` 和 `docs/UPSTREAM_LOCK.json`，不代表已经测试任意机器/平台上的可分发宿主。

产品 tarball 分别经原生 CLI 安装到仓库外两个 profile；真实宿主从开发根和无关 CWD 启动。运行代码、内核入口、配方、schema、锁与 launcher 来自安装包；环境和项目根通过显式配置给定，无 NODE_PATH 或未声明开发源路径。单独用裸 Node 导入需要宿主 peer resolver 的插件模块不是原生 DSH 加载测试；该失败也保留在契约测试日志中。

证据类别：固定上游源码静态分析 + 真实策略 A/B + 原生安装/执行。限制：本机 macOS arm64、Node 26.5.0、固定构建；生产 0.1.1-rc.2 和其他发布包仍 NOT_RUN。

源码依据：[固定 resolver](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/boot/app-boot/src/profile-resolution/resolver.ts)。
