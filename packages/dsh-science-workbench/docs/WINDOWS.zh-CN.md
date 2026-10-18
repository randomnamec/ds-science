# Windows 使用指南

Windows 原生运行使用 PowerShell、Python/R、Windows Job Object 和 AppContainer，不需要 WSL。也可以保留 Windows 界面，在工作台选择 WSL2 Ubuntu 24.04 LTS 计算环境，详见 [WSL2 使用指南](WSL2.zh-CN.md)。安装 Node.js 24 或更新版本、pnpm 11、DSH 0.2.1-rc.2、Python 3.12 或更新版本和 R。Python、Rscript、DSH 和 pnpm 应加入 PATH；R 至少安装 `jsonlite`，具体课程所需的分析包另行准备。建议使用 PowerShell 7，系统自带的 Windows PowerShell 也可作为终端。

## 安装与启动

在 PowerShell 中安装：

```powershell
dsh plugin --profile web add "git+https://github.com/randomnamec/ds-science.git#main"
dsh --profile web
```

克隆仓库后可使用 `scripts/windows/install-workbench.ps1` 和 `start-workbench.ps1`，通过 `-Profile` 指定 profile。启动脚本还接受 `-HostAddress`、`-Port` 和 `-NoOpen`。`start-workbench.cmd` 可双击启动。若本机策略限制 `.ps1`，可执行：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\install-workbench.ps1 -Profile web
.\scripts\windows\start-workbench.cmd -Profile web
```

从源码生成并安装当前包：

```powershell
python scripts/workbench/package.py
.\scripts\windows\install-workbench.ps1 -Package (Resolve-Path .\dist\dsh-science-workbench-0.10.0-dev.21.tgz).Path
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

仓库的 [Windows native 工作流](https://github.com/randomnamec/ds-science/actions/workflows/windows-native.yml) 使用真实 Windows Server 2025 x64 托管机器，安装 Node.js 24、Python 3.12、R 和配套 DSH。检查项目包括 PowerShell/ConPTY 输入输出与尺寸调整、中文和空格路径、私有文件与签名密钥读取限制、网络隔离、Python/R 任务、R 绘图、超时与取消、授权撤销、子进程清理、CPU/内存限制、并发任务权限和成果收集。还会实际构建产品包和仓库根包，通过 Windows 脚本安装到干净的 DSH profile，启动服务并检查科研工具注册。

在已有对应环境的 Windows 机器上运行：

```powershell
node --test tests/workbench/platform.test.mjs
python tests/workbench/windows_compute_test.py
node --test tests/workbench/windows-service.test.mjs
python tests/workbench/windows_launcher_test.py
python tests/workbench/windows_host_test.py
```

终端集成测试还需要 `SCIENCE_TEST_DSH_RUNTIME` 指向安装了 DSH subprocess runtime 和 `@xterm/headless` 的测试目录，具体安装命令见工作流。Windows ARM64 尚未纳入测试。
