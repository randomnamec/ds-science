# Science Workbench 0.8.0 · Docker 运行交付

新增 Docker 运行方式，四项 nf-core skills 会引导使用同一个运行镜像。宿主机保留 Docker、Python 3.9+ 和 DSH，Java、Nextflow、nf-core/tools 放在镜像中；分析步骤仍使用所选流程的专用容器。技能总数保持 33。

- [可安装包 0.8.0](../dist/dsh-science-workbench-0.8.0.tgz)
- [Docker 使用说明与命令](../packages/dsh-science-workbench/docs/NFCORE_DOCKER.zh-CN.md)
- [构建配方](../packages/dsh-science-workbench/skills/science-nfcore/docker/Dockerfile) · [调用代码](../packages/dsh-science-workbench/skills/science-nfcore/scripts/docker_runtime.py)
- [完整验证记录](../audit/nfcore-docker/verification.json) · [真实 Docker 测试](../audit/nfcore-docker/smoke-final.json)

## 使用

安装 0.8.0 到自己的 DSH profile，选择 Science。首次构建后，数据分析不再要求宿主机单独安装 Java、Nextflow 和 nf-core/tools：

```sh
science-workbench nfcore docker doctor
science-workbench nfcore docker build --execute
science-workbench nfcore docker smoke --project /absolute/project --execute
```

project 必须是已存在的具体研究目录。当前机器已经构建 `science-nfcore-runtime:0.8.0` 并完成真实小任务测试，可以复用本地镜像；插件只在隔离测试 profile 安装，日常 profile 仍由使用者选择。

准备与执行使用 `science-workbench nfcore docker run --project PROJECT -- prepare/launch/resume ...`，详见使用说明。项目在宿主机和容器里保持相同绝对路径，外部数据目录显式声明；缓存和成果保留在项目中。每个计划绑定实际 image ID、挂载、daemon 与用户身份，恢复时沿用这些记录。

实际镜像内观察到 Nextflow **26.04.6**、nf-core/tools **4.1.0**、Python **3.14.6**。本机验证平台为 Docker Desktop 28.0.4、Linux arm64。其他平台和具体流程的全部任务镜像兼容性仍需各自检查。

## 已验证的行为

|范围|结果|证据|
|---|---|---|
|Docker 适配边界|9 项通过：同路径挂载、只读外部目录、socket 范围、固定镜像、计划变更与远端 daemon 拒绝|[适配测试](../audit/nfcore-docker/adapter-tests.txt)|
|nf-core helper 回归|16 项通过，新增“CLI 返回 0 但参数无效”的拒绝检查|[helper 测试](../audit/nfcore-docker/helper-regression.txt)|
|原核心逻辑|15 项通过|[核心回归](../audit/nfcore-docker/core-regression.txt)|
|最终包 DSH 宿主|31 项通过|[0.8.0 宿主报告](../audit/workbench-history/0.8.0/native-host.json)|
|nf-core 技能和准备集成|13 项通过|[集成报告](../audit/nfcore/native-host.json)|
|DSH → 实际 Docker|7 项通过：容器版本探测、准备、固定镜像、错误参数拦截、成果关联|[Docker 宿主报告](../audit/nfcore-docker/native-host.json)|
|真实 Docker 小任务|nf-core CLI 校验、Nextflow 任务、输出字节、精确 resume 缓存命中均通过|[实际运行](../audit/nfcore-docker/smoke-final.json)|
|发布包和运行代码|71 个安装文件逐一核对；镜像内三个运行文件与发布包哈希一致|[安装核对](../audit/nfcore-docker/release-install.json)、[镜像文件哈希](../audit/nfcore-docker/image-code-hashes.txt)|

当前共 **91 项工程检查**，另有真实 Docker 小任务、四项技能格式校验和安装核对。完整生信分析与真实模型科研质量不包含在这个数字内。

## 实测修复与剩余边界

联调发现 nf-core/tools 4.1.0 的 CLI 在打印参数无效后仍可能返回 0。0.8.0 因此增加独立 JSON Schema 校验，并分别保留两个退出状态。最终版本的实际测试中，错误参数在 Nextflow 启动前被拒绝。

修复前的一次构造参数测试曾意外进入 rnaseq 启动阶段，随后因 nf-schema 插件下载发生 HTTPS/TLS 错误而失败，没有形成完整分析结果。该失败记录保留，不能把最终的小任务通过当成这条完整流程已修复或已验收。正式数据分析前仍需检查所选 release 的插件、镜像、参考数据下载以及 ARM/amd64 兼容性。没有使用用户研究数据或付费模型。

Docker socket 让控制容器可以调用本机 daemon，并非不可信代码隔离。只在执行/恢复或显式小任务测试中挂载；元数据读取和准备不获得 socket。取消会请求停止本次控制容器，分析任务是否全部停止仍需要实际观察。

DSH 测试宿主已关闭；本机 Docker Desktop 保持可用，构建镜像和有归属的测试文件保留。没有全局清理 Docker，也没有更改旧 Phase 3B 预算或模型配置。

包大小 110,370 字节，71 文件，SHA-256：

```text
8f75b4884b8e1b942964cd83a68a88d94b1627cd21c2b974eefe7323792cab89
```

历史 [0.7.0 发布包](../dist/dsh-science-workbench-0.7.0.tgz) 与 [验收快照](../audit/nfcore-history/0.7.0/verification.json) 保留。Docker 镜像为本地构建，未发布到公共仓库。
