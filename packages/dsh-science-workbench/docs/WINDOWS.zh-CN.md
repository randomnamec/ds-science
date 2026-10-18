# Windows 使用指南

Windows 原生运行使用 PowerShell、Python/R、Windows Job Object 和 AppContainer。也可以保留 Windows 界面，选择 WSL2 Ubuntu 24.04 LTS 计算环境，详见 [WSL2 使用指南](WSL2.zh-CN.md)。

## 安装向导

下载仓库 ZIP 并解压，双击 `scripts/windows/install-workbench.cmd`。也可在 PowerShell 中运行：

```powershell
.\scripts\windows\install-workbench.cmd -Profile web
```

发布包解压后的 `bin/windows/install-workbench.cmd` 提供同一套向导。`.cmd` 入口调用系统自带 Windows PowerShell，无需先调整执行策略。

1. **选择环境**：输入 `1` 使用 Windows 原生，输入 `2` 使用 WSL2。WSL2 使用 Ubuntu 24.04 LTS；自动查找已有 Ubuntu，发现多个发行版时允许选择。
2. **检查依赖**：两种模式都检查 Node.js ≥24、pnpm 11、DSH 0.2.1-rc.2 和宿主 Python ≥3.12 / packaging；从 GitHub 安装时检查 Git。原生模式继续检查 NumPy、SciPy、Matplotlib、scikit-learn、R、jsonlite、ggplot2、Shiny、httpuv 和 curl。WSL2 模式检查 Ubuntu 内的对应依赖、普通用户、systemd、用户服务、CPU/内存控制和 Bubblewrap。
3. **补齐缺失项**：选择对应编号调用安装。Node.js、Python、R 和 Git 优先使用 winget；缺少 winget 时打开官方页面。pnpm / DSH 使用固定版本 npm 安装，Python 和 R 分析包由对应包管理器安装。Ubuntu 准备会调用 sudo，终端中直接输入密码。安装完成后自动重新检测；安装失败可以重试，也可输入 `Q` 退出后继续。
4. **安装并保存**：检查全部通过后确认安装插件。成功后才保存默认环境和解释器目录。关闭正在运行的 DSH，再双击 `start-workbench.cmd`。

安装器会刷新当前进程 PATH，识别常见安装目录、Python 和 R 注册表记录，并将检测到的目录供启动脚本使用。无需修改系统 PATH；已配置的 profile 解释器设置仍优先。R 包检测和安装使用工作台的默认 R 环境，基础包放在该版本的默认用户包库，安装和检测时自动处理含空格的临时目录；额外的自定义包库仍按下文配置。具体课程的额外包、Docker、Nextflow 和参考数据按模块另行准备。

WSL 安装可能触发系统管理员提示或要求重启 Windows。向导不会替你重启 Windows、关闭已有 WSL 任务或转换 WSL1。重启后重新打开向导。Ubuntu 首次启动需创建普通账号；已有普通用户会被识别，只有一个时自动采用，多个时让你选择。默认用户为 root 且没有普通账号时，向导提供创建入口，并为新账号启用 sudo 以便安装依赖。

如果 Ubuntu 尚未启用 systemd，准备脚本保留现有 `/etc/wsl.conf` 配置并生成一次备份，补上 `systemd=true`，随后提示关闭 Ubuntu 任务、重启该发行版，再继续检测。详情见 [WSL2 准备步骤](WSL2.zh-CN.md)。

## 命令行和自动化

只检测，不安装、不保存设置：

```powershell
.\scripts\windows\install-workbench.ps1 -Runtime Native -CheckOnly -Json
.\scripts\windows\install-workbench.ps1 -Runtime WSL2 -Distribution Ubuntu-24.04 -LinuxUser yourname -CheckOnly -Json
```

退出码 `0` 表示本轮检测通过，`2` 表示需要准备环境或用户退出。JSON 按检查项给出 `ok`、原因、安装动作标识和官方入口，缺失项不会被当成已就绪。检测仅使用本机状态，不查询软件最新版本。

已准备环境可无交互安装；任一依赖缺失即停止，不会代替用户安装系统组件：

```powershell
.\scripts\windows\install-workbench.ps1 -Profile web -Runtime Native -NonInteractive
.\scripts\windows\install-workbench.ps1 -Profile web -Runtime WSL2 -Distribution Ubuntu-24.04 -LinuxUser yourname -NonInteractive
```

安装本地包可加 `-Package C:\path\workbench.tgz`。启动脚本接受 `-Profile`、`-HostAddress`、`-Port`、`-NoOpen`，也可为本次启动指定 `-Runtime`。默认环境保存在 DSH 目录的 `science-windows/<profile>.json`，不会覆盖项目已保存的计算环境。

从源码生成并安装当前包：

```powershell
python scripts/workbench/package.py
.\scripts\windows\install-workbench.cmd -Package (Resolve-Path .\dist\dsh-science-workbench-0.10.0-dev.23.tgz).Path
```

## 路径与运行环境

项目路径可以包含中文和空格。YAML 使用单引号或正斜杠；终端中使用 PowerShell 的路径写法，例如 `Set-Location -LiteralPath 'D:\研究项目\单细胞分析'`。工作区文件标识和任务输出使用相对路径，例如 `results/细胞统计.json`，不使用盘符、反斜杠、`..`、设备名或 NTFS 数据流名称。

默认自动查找解释器并读取运行目录。使用 Conda 或额外 R 包库时，显式列出计算可读取的运行目录：

```yaml
- id: science-workbench-service
  config:
    stateRoot: 'C:/Users/your-name/.dsh/science-workbench'
    python: 'C:/Users/your-name/miniconda3/envs/science/python.exe'
    r: 'C:/Program Files/R/R-4.5.2/bin/Rscript.exe'
    compute:
      local_executables:
        - 'C:/Users/your-name/miniconda3/envs/science/python.exe'
        - 'C:/Program Files/R/R-4.5.2/bin/Rscript.exe'
      local_runtime_roots:
        - 'C:/Users/your-name/miniconda3/envs/science'
        - 'C:/Program Files/R/R-4.5.2'
        - 'C:/Users/your-name/AppData/Local/R/win-library/4.5'
```

填入已有目录。不要把整个盘符、用户目录、研究项目或 `stateRoot` 放入运行目录。工作台的签名密钥、策略和任务记录保存在任务可访问的输入、输出目录之外，这些文件的 ACL 仅允许当前用户、SYSTEM 和管理员访问。

任务的当前目录是输出目录。R 不接受含空格的临时目录，工作台会在 Windows 临时目录建立当前任务专用目录，结束后删除；不依赖 NTFS 短文件名。项目和成果路径仍可包含中文与空格。跨平台代码通过环境变量找到输入和输出：

```python
import os
from pathlib import Path
inputs = Path(os.environ['SCIENCE_INPUTS'])
outputs = Path(os.environ['SCIENCE_OUTPUTS'])
# 输入文件名使用本任务登记的 artifact ID。
```

```r
inputs <- Sys.getenv("SCIENCE_INPUTS")
outputs <- Sys.getenv("SCIENCE_OUTPUTS")
```

内置绘图适配器会自动转换 `/inputs`、`/outputs`。自写代码使用上述变量，不把 Linux 绝对路径写死在代码中。

## 终端与计算

本地终端通过 DSH ConPTY 打开 PowerShell，启用 UTF-8，支持输入、输出、窗口大小调整和关闭。终端沿用当前 DSH 会话的权限设置。

本地计算保留代码审阅、对象授权、环境检查和结果校验。AppContainer 不授予网络能力，运行库和输入只读，本任务输出与临时目录可写。为解析 Windows 路径，还会给祖先目录本身添加读取和遍历权限；这些权限不继承到其他文件。目录权限通过 Windows 原生 API 更新，多个任务并发时分别添加和清理各自的身份。

运行账号需要能够设置这些目录的 ACL，或使用 Windows 已允许 AppContainer 读取的运行目录。如果出现 `Runtime read permission could not be added` 和目录访问拒绝，请由管理员为日志列出的运行库及其祖先目录配置相应只读权限，再启动工作台。程序不会自动提升权限。系统对应用公开的运行文件仍遵循 Windows 自身的访问规则；任务结束后会移除为该任务添加的权限。

Job Object 限制 CPU、内存和进程数量，取消或超时会停止整个任务进程树，包括脱离父进程的子进程。后台监督进程会记录状态，任务结束后核对输出哈希。探测未通过时不会将后端标为可用。GPU 隔离、硬盘写入配额和目标地址网络白名单不在当前实现范围，要求这些强制限制的任务会被阻止。

Windows OpenSSH 用于连接已配置的 Linux SSH/Slurm 后端。身份文件与本机配置使用 Windows 绝对路径，远端路径保持 Linux 写法。需先通过系统 OpenSSH 确认主机密钥。Windows 不启用 ControlMaster。nf-core 使用配置好的 Linux 计算目标或 Docker Linux 容器，具体依赖见 [nf-core 指南](NFCORE.zh-CN.md)。

绘图工作室在系统临时目录保存状态，输出目录提供 `.cmd`、`.ps1` 和 HTML 重开入口。脚本通过 JSON 读取模板、参数及解释器路径，支持中文、空格和引号。

## 测试

仓库的 [Windows native 工作流](https://github.com/randomnamec/ds-science/actions/workflows/windows-native.yml) 使用真实 Windows Server 2025 x64 托管机器，安装 Node.js 24、Python 3.12、R 和配套 DSH。安装向导检查包含真实依赖检测、原生/WSL2 选择、缺失依赖和不兼容版本、只读 JSON 检查、取消安装、中文及特殊字符参数和探测超时。检查项目还包括 PowerShell/ConPTY 输入输出与尺寸调整、中文和空格路径、私有文件与签名密钥读取限制、网络隔离、Python/R 任务、R 绘图、超时与取消、授权撤销、子进程清理、CPU/内存限制、并发任务权限和成果收集。还会实际构建产品包和仓库根包，通过 Windows 脚本安装到干净的 DSH profile，启动服务并检查科研工具注册。

在已有对应环境的 Windows 机器上运行：

```powershell
node --test tests/workbench/platform.test.mjs
python tests/workbench/windows_compute_test.py
node --test tests/workbench/windows-service.test.mjs
python tests/workbench/windows_setup_test.py
python tests/workbench/windows_launcher_test.py
python tests/workbench/windows_host_test.py
```

终端集成测试还需要 `SCIENCE_TEST_DSH_RUNTIME` 指向安装了 DSH subprocess runtime 和 `@xterm/headless` 的测试目录，具体安装命令见工作流。Windows ARM64 尚未纳入测试。
