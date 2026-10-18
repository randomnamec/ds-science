# 配置与使用

## 宿主与安装

0.10.0-dev.4 候选针对 DeepSeek Harness `0.2.0-rc.2`，本项目验证的官方宿主 tag commit 为 `639ed015397290b3745d163aafe02ffee4aa3f84`。Node.js 至少 24。安装到已有 profile，例如：

```sh
dsh plugin --profile web add /absolute/path/dsh-science-workbench-0.10.0-dev.4.tgz
dsh --profile web
```

0.9.3 只对应 DSH `0.1.7-rc.2`。DSH 会在导入插件代码前检查所有 `@deepseek-ai/dsh-*` peer；如果版本不匹配，应安装上表对应的 Workbench，而不是执行 `allow-version` 风险豁免。

如果要创建独立 profile，可先用 `dsh science --from-default-profile web --no-open` 初始化，再安装到 `--profile science`。Science 是新增的 agent preset 名称，与 profile 名称不是同一个概念。不要向旧的预算受控验收 profile 自动写入新配置。

### UI 启用时报重复路由

如果 `dsh-science-workbench/ui` 显示异常，并提示 `webserver: duplicate exact route "/science"`，旧版 UI 可能在关闭或重载后遗留了路由。修复版将 `/science` 和 `/science/plots` 的注销函数交给 Cordis 生命周期管理，关闭、重载和启动失败时均清理。

完全退出 DeepSeek Harness 桌面应用后，从已包含修复的当前源码重新安装到原来的 `desktop` profile（私有仓库需要已配置 Git 认证）：

```sh
dsh plugin --profile desktop add "git+https://github.com/randomnamec/ds-science.git#main"
```

也可以安装从修复后源码生成的新 tgz。仓库中历史发行 tgz 的内容保持不变，重新安装旧 tgz 不会包含此修复。

随后重新启动桌面应用，并启用 `science-workbench-ui`。仅切换开关无法清理旧代码已经遗留的路由；需要退出宿主进程。若重启后仍报告冲突，检查当前 profile 是否重复配置了 `dsh-science-workbench/ui`；同一宿主只保留一个 UI 组件。

开发者可运行 `npm run test:workbench-ui` 检查路由生命周期，并用实际安装的 DSH 运行原生 HTTP 回归：

```sh
npm run test:workbench-ui-native -- /absolute/path/to/node_modules/@deepseek-ai/dsh/package.json
```

## 服务设置

在自己的 profile `cordis.patch.yml` 覆盖以下条目。将路径换成实际已有环境；不要照抄占位路径。

```yaml
- id: science-workbench-service
  config:
    stateRoot: /absolute/private/science-state
    python: /absolute/analysis-env/bin/python
    r: /absolute/analysis-env/bin/Rscript
    memoryEnabled: true
    reviewerEnabled: true
    reviewerProvider: deepseek
    reviewerModel: deepseek-flash
    endpoints: []
```

Windows 路径在 YAML 中使用单引号或正斜杠，例如：

```yaml
- id: science-workbench-service
  config:
    stateRoot: 'C:/Users/your-name/.dsh/science-workbench'
    python: 'C:/Users/your-name/AppData/Local/Programs/Python/Python312/python.exe'
    r: 'C:/Program Files/R/R-4.5.2/bin/Rscript.exe'
```

默认会查找 PATH 中的解释器，并读取 Python prefix 与 R.home() 确定本地计算运行目录。自定义 Conda、R 包库或独立运行库时，按照 [Windows 使用指南](WINDOWS.zh-CN.md) 配置 `compute.local_runtime_roots`。

`stateRoot` 保存研究代码、证据快照与元数据，应放在自己管理的本地目录，每个并行宿主使用独立目录。原始文件仍在工作区。每份成果最多 32 MiB；每次公开响应最多 4 MiB。较大数据集保存清单、摘要与分块成果，不要把整套测序原始数据塞进模型上下文。

新安装默认 `reviewerEnabled: true`；已有显式 `false` 保持关闭。完整交付通过 `science_workflow_complete` 调度，`science_synthesis_finalize` 本身仍不调用模型。可以指定 `reviewerReasoningEffort`，但其值必须受当前 provider/model 支持；省略时使用 provider 默认值。审查数据仅包含指定成果、相关运行和待验证的修复，不继承作者完整会话。

`memoryEnabled: false` 停止模型提出与自动使用记忆；用户仍可在 Science 页面查看、编辑和归档已有记录。

## 原生 MCP 与模型端点

Science preset 自动通过 DSH MCP client 启动本包的 stdio MCP 服务，提供 `mcp__science__science_catalog` 和 `mcp__science__science_query`。原生 `science_query` 同时将完整的受限响应保存为成果；MCP 工具仅返回有标记的截取内容，避免把巨量资料直接塞入上下文。

其他科研 MCP 服务由用户通过 DSH 正常配置和授权。例如先配置名为 `protein` 的服务器，再在插件设置登记：

```yaml
- id: science-workbench-service
  config:
    endpoints:
      - name: protein-predictor
        tool: mcp__protein__predict
        description: User-configured protein prediction endpoint
        inputSchema:
          type: object
          properties:
            sequence:
              type: string
          required: [sequence]
```

该示例是配置结构，不代表服务器已经部署。`science_endpoint list` 展示已登记项；`preview` 返回目标工具与参数的哈希，不发送请求；`call` 要求用户批准的计划绑定同一个哈希、端点名称和输入成果 ID。认证由原生 MCP 服务管理；本插件不复制 token，不替远端服务宣称模型版本或推理成功。

## 按对象授权

小任务可以直接执行。复杂的本地计划无需额外批准时省略 `authorization`；需要批准时，`science_plan` 必须包含以下结构：

```json
{
  "title": "对已登记的数据进行一次本地分析",
  "steps": ["使用固定输入，保存结果表"],
  "checks": ["检查输出、单位及统计假设"],
  "stopConditions": "发生错误即停止",
  "authorization": {
    "action": "run",
    "resource": "python",
    "inputs": ["替换为真实成果ID"],
    "outputs": ["results/table.csv"],
    "maxCalls": 1,
    "maxRuntimeMs": 120000,
    "expiresAt": "替换为将来的ISO时间"
  }
}
```

用户在对应会话的成果工作区确认范围。`run` 的 resource 是 `python` 或 `r`；`endpoint` 是配置别名，且需加入 preview 返回的 `payloadHash`，运行时限至少容纳其 180000 毫秒调用合同；`remote` 是登记远程任务的 host，登记动作的运行时限为 1000 毫秒。失败尝试仍消耗次数。分支会话不能复用父会话计划。

## 专家与研究续接

默认 Science 可组合全部方法。默认仅注册 `science`；旧 `science-evidence`、`science-analysis`、`science-review` 可通过专用兼容 profile 的 `docs/legacy-presets.yml` 恢复，继续保持不同工具范围。选择专家不会自动派生代理。

在成果卡建立研究续接，或调用 `science_continue` 并给出 `artifactId`、`question`、`mode: current | fork`。fork 使用宿主已完成回合的历史边界，新内核不会复制原内存，工作区文件共享。插件不会自动发送提示词。`science_artifact_context` 取回证据关系，`science_recover` 找回未完成事项。

页面的内核面板提供接管、交还、软中断和终止重置；用户接管期间，助手不能提交新单元或重置该内核。用户代码通过同一个原生沙箱与任务服务执行，记录 `actor: user`。`science_kernel_inspect` 最多返回 25 个变量摘要；工作区最多显示 100 个，均来自最近完成的单元。

## 权限、内核与远程任务

文件权限跟随 DSH 会话设置。`workspace-write` 限定写入工作区，`read-only` 禁止普通写入，`danger-full-access` 采用宿主明确选择的放宽策略。默认策略由宿主决定；模型参数不能提升策略。文件沙箱不限制所有网络请求，生成的代码应由研究者在合适环境内执行。

每个会话分别保存 Python 与 R 命名空间。Python 的 `science_kernel_interrupt` 请求软中断并尽量保留变量；长时间的原生库调用可能延迟处理中断。R 此版只有完整取消。原生 job kill、超时或 `science_kernel_reset` 会终止该内核并丢失变量，保留已有记录。宿主重启后，未完成计算标记 `INTERRUPTED`，不会伪装恢复成功。

SSH、Slurm 和 Modal 的执行、查询、取消使用宿主原生终端或配置的 MCP。`science_remote_job` 保存远程 ID、计划与状态证据，不代替调度器，也不把失联视为已停止。远程账号、GPU、模型权重与费用需用户自己的运行环境。

## 复跑

从工作区下载 JSON 复跑包：

```sh
node /installed/package/bin/science.mjs unpack science-reproduction.json ./new-review-directory
node /installed/package/bin/science.mjs replay science-reproduction.json ./another-new-directory --execute --python /path/to/python
```

复跑包含本次内核世代此前实际提交的代码与声明输入。目标目录必须不存在。结果写入 `replay-report.json`：只有实际产物哈希比较全部通过才报告 `PASS_EXACT_OUTPUT_BYTES`。浮点、图形时间戳、GPU 随机性可造成字节差异；这需要进一步容差或科学等价性评估。没有输出时不会报告通过。

复跑包可能包含研究资料与实际代码；由项目所有者决定是否共享。当前实现未自动捕捉未声明文件、数据库动态状态、外部网络读写或所有环境依赖。


## 科学证据 V2（0.9.6）

scienceEvidence 子对象定义读取、解析、报告、公开调用与 Reviewer 上限；新候选 reviewerEnabled/reviewerAutoRun 默认 true，显式 false 保留关闭；reviewPolicy 定义有界默认调度。所有默认值、工具示例与兼容说明见下文链接。

参见 [科学证据说明](SCIENCE_EVIDENCE.zh-CN.md)。

版本门与独立环境选择见 [软件政策](SOFTWARE_VERSION_POLICY.zh-CN.md)；Shiny UI 需要 shiny/httpuv/curl/jsonlite，计算库组合见 [图形说明](PLOT_EDITOR.zh-CN.md)。默认本地文件沙箱仍由 DSH 设置，版本选择不授予更大权限。

## Windows 与 WSL2 计算选择

在文件与终端页面选择 Windows 原生或 WSL2 Ubuntu 24.04 LTS。选择按项目保存，新登记的计算和绘图采用所选后端，已有任务继续使用原后端。WSL2 使用独立 Linux 解释器、包库、工作目录和计算控制目录。准备步骤及启动脚本参数见 [WSL2 使用指南](WSL2.zh-CN.md)。
