# Windows 与 WSL2

工作台界面继续在 Windows 运行。计算环境可以选择 Windows 原生，或 WSL2 中的 **Ubuntu 24.04 LTS**。选择按项目保存，终端、软件检查和新登记的绘图任务使用对应环境。已有绘图和已提交任务保留原来的后端，不随选择迁移。

## 选择环境

普通 R/Python 统计与绘图可以使用 Windows 原生环境。需要 Linux 工具链时，可以选择 WSL2。两套 Python、R 和包库分别安装；Windows 安装的包不能直接作为 Linux 包使用。Windows 端仍需基础 Python 支持宿主服务；选择 WSL2 时可以只在 Ubuntu 安装 R。

在 Science 的“服务器”面板或文件与终端页面，找到“计算环境”：

1. 选择“Windows 原生”或“WSL2 · Ubuntu 24.04 LTS”。
2. 使用 WSL2 时，选择已安装的 Ubuntu 发行版；默认用户为 root 时，填写已有的普通 Linux 用户名。
3. 点击“使用此环境”。检查通过后，文件来源切换到 Linux 项目目录，终端打开 Bash。可以随时选择回 Windows 原生。

环境检查会实际验证 WSL2、Ubuntu 版本、用户服务、文件与网络隔离、CPU 和内存限制。未准备完成时显示原因，不自动切换计算环境。切换不会授予科学任务执行权限；现有任务授权、代码审阅和软件版本选择继续生效。

## 准备 Ubuntu

优先使用 Windows 安装向导：下载仓库 ZIP 并解压后，双击 `scripts/windows/install-workbench.cmd`，选择 WSL2。步骤见 [Windows 安装向导](WINDOWS.zh-CN.md)。向导查找已安装的 Ubuntu 24.04，识别普通用户并检测依赖；缺少 WSL 或 Ubuntu 时提供安装入口，缺少分析和绘图包时可直接运行准备脚本。Windows 端也会检测宿主 Python，不必在 Windows 安装 R。

也可手动安装 WSL2 与 Ubuntu：

```powershell
wsl --install -d Ubuntu-24.04
wsl --list --verbose
```

首次打开 Ubuntu 时建立普通用户。列表中 Ubuntu 的 VERSION 应为 `2`；发行版名称可以不同，但系统必须为 Ubuntu 24.04。向导识别到 WSL1 时会提供转换说明，不自动转换已有发行版。

在 Ubuntu 中，以普通用户运行准备脚本也可完成同样的依赖安装：

```bash
bash scripts/windows/setup-wsl-ubuntu.sh
```

脚本使用 sudo 安装 Python、R、NumPy、SciPy、Matplotlib、scikit-learn、ggplot2、Shiny、Bubblewrap 和用户服务依赖，并启用当前用户的 linger。其他分析模块的软件按任务准备。

若尚未启用 systemd，脚本会备份 `/etc/wsl.conf`，保留其他设置，补上 `[boot] systemd=true`，并以退出码 `10` 提示重启发行版。关闭其中的任务后，在 Windows 执行：

```powershell
wsl --terminate Ubuntu-24.04
```

重新打开安装向导，继续准备与检测。向导不会自动关闭发行版或重启 Windows。微软的 [systemd 指南](https://learn.microsoft.com/en-us/windows/wsl/systemd)说明了运行条件。

## 安装与启动脚本

Windows 原生仍是默认选项：

```powershell
.\scripts\windows\install-workbench.ps1 -Profile web -Runtime Native
.\scripts\windows\start-workbench.ps1 -Profile web
```

为新项目设置 WSL2 启动默认值：

```powershell
.\scripts\windows\install-workbench.ps1 -Profile web -Runtime WSL2 -Distribution Ubuntu-24.04 -LinuxUser yourname
.\scripts\windows\start-workbench.ps1 -Profile web
```

也可仅在本次启动传入 `start-workbench.ps1 -Runtime WSL2 -Distribution Ubuntu-24.04 -LinuxUser yourname`。启动默认值不会覆盖项目已保存的选择。直接运行 `dsh --profile web` 时，项目选择仍保留；脚本默认值保存在 DSH 目录的 `science-windows/<profile>.json` 中。

## 数据与路径

Windows 项目可以包含中文和空格。工作台在 Ubuntu 用户目录下创建独立 Linux 工作目录，文件面板和 Bash 使用该目录。Windows 项目不会整目录自动复制到 WSL。

科学任务的输入通过已登记的成果快照传入 Linux，输出按哈希核验后返回 Windows 成果库。内置绘图还会把 PNG、统计结果等写回 Windows 项目的 `.science-plots` 目录。任务代码使用 `SCIENCE_INPUTS`、`SCIENCE_OUTPUTS`，不要写死 Windows 盘符或另一个环境的绝对路径。

可以在文件面板浏览、预览和下载 Linux 文件。在 Bash 中通过 `/mnt/c` 等挂载路径访问 Windows 文件；大规模计算建议先复制所需数据到 Linux 工作目录。跨系统文件读写可能较慢，详见微软的[文件系统指南](https://learn.microsoft.com/en-us/windows/wsl/filesystems)。本版成果传输沿用现有大小限制；超出内联限制的成果保留远端引用。

Linux 工作目录和计算控制目录分别保存。计算任务只挂载已授权输入、输出和运行库，不挂载控制目录、Windows 盘符或整个用户目录。签名密钥不会写进命令行或成果记录。

## 绘图和长任务

WSL2 终端和 Shiny 编辑器需要允许完整访问的 DSH 会话；科学计算仍按项目授权并在独立隔离环境中运行。WSL2 模式使用 Ubuntu 的 R、ggplot2 与 Shiny。Windows 浏览器通过工作台打开编辑器，控制请求在 WSL 进程的标准输入输出通道中传递，不需要把 Windows 控制端口开放到局域网。Shiny 网页通过 WSL 的 localhost 转发访问；VPN、防火墙或关闭转发可能影响访问，见微软的[网络指南](https://learn.microsoft.com/en-us/windows/wsl/networking)。

科学任务使用 Linux 用户服务和 cgroups 监督，通过 Bubblewrap 限制文件和网络访问。后台保活进程在任务运行时保持 WSL 活动，任务结束且空闲后退出。关闭工作台不会主动取消已提交的计算。取消或超时会停止任务所在的整个进程组。

手动终止 WSL 或重启 Windows 会中断任务。重新连接时，执行器核对 Linux 启动身份；中断任务不会被标记为计算成功，也不会自动重新提交。资源或监督状态无法确认时，仍按现有恢复流程处理。

WSL2 不会自动配齐 nf-core、Nextflow、容器引擎或课程数据。按具体分析模块准备依赖，参考 [nf-core 指南](NFCORE.zh-CN.md)。

## 验证

安装向导测试先在缺少科研依赖的 Ubuntu 中识别缺失项，再实际安装并重新检测。仓库的 `WSL2 Ubuntu` 工作流在真实 Windows 2025 x64 主机安装 Ubuntu 24.04 / WSL2，以普通用户运行集成检查。测试包括环境选择、Linux Python/R、Python 与 R 实际绘图、资源与访问限制、取消及超时、中文路径与文件预览、DSH ConPTY/Bash、内置绘图、Shiny HTTP/WebSocket 与控制通道，以及发行版中断后的状态核对。软件上游版本源使用明确标注的离线测试数据，计算和图像由真实解释器生成。

```powershell
$env:SCIENCE_TEST_WSL = '1'
node --test tests/workbench/wsl.test.mjs tests/workbench/wsl-integration.test.mjs
```

集成检查使用专用的 `Ubuntu-24.04` 发行版与 `science` 普通用户，最后会终止该发行版以检验中断。只在独立测试环境中运行。ConPTY 测试还需按工作流准备 DSH runtime，并设置 `SCIENCE_TEST_DSH_RUNTIME`。其他 Ubuntu LTS 版本与 Windows ARM64 尚未纳入测试。
