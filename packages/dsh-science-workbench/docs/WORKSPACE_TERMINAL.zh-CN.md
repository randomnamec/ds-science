# 服务器文件与交互终端

这是源码中的新增功能，未覆盖历史 0.10.0-dev.8 安装包。

在 DSH 主聊天页点击会话标题旁的 **服务器**，原生右侧栏会打开 **Science · 文件与终端**。也可以从右侧栏的新标签页选择 **Science · 服务器**。上方浏览文件，下方操作终端；原生侧栏支持移动、拆分和展开这个标签页。

独立 `/science?session=…` 工作区也提供右侧文件面板和底部终端。文件面板、终端可以分别收起；拖动终端顶边调整高度。

## 试用当前源码

历史发行包保持原样。需要 Node.js ≥24 和 DSH 0.2.0-rc.2；在仓库根目录将当前源码打包到新的临时目录，再安装到自己的测试 profile：

```sh
preview_directory=$(mktemp -d)
npm pack ./packages/dsh-science-workbench --ignore-scripts --pack-destination "$preview_directory"
dsh plugin --profile science-files add "$preview_directory/dsh-science-workbench-0.10.0-dev.8.tgz"
dsh --profile science-files
```

`science-files` 示例 profile 需先按 DSH 常规方式创建并配置。使用现有测试 profile 时替换名称。此包来自当前源码，属于功能预览，不继承历史包的发行哈希与验收结论。

## 文件浏览与预览

- 默认浏览当前会话工作区。完整访问权限的会话额外提供 **宿主服务器 /**。
- 点目录进入，点文件预览；使用路径栏前往相对目录，使用 ↑ 返回上一级。
- 支持 PNG/JPEG/GIF/WebP/SVG、PDF、UTF-8 文本、CSV/TSV 表格、JSON 和已保存的 Notebook 单元格/输出。表格可选择数值列进行散点预览。
- 文本预览最多 256 KiB，表格最多 200 行、30 列，图片/PDF 最多 8 MiB，下载最多 32 MiB。更大文件在终端或其他客户端查看。
- 文本与 Notebook 预览不执行脚本或单元格。HTML 作为文本显示；Notebook 的 HTML 输出不作为活动页面运行。PDF 使用随包分发的分页阅读器。
- 本地文件使用 DSH 原生文件服务。工作区之外的符号链接不能从工作区入口读取；SSH/桥接文件操作拒绝路径穿越和符号链接。

## SSH

点击 **添加连接 → SSH 服务器**，输入主机、用户、端口和远端根目录。私钥字段填写 **运行 DSH 的服务器上** 的私钥文件路径，插件不读取或存储私钥正文。已有受信 SSH/Slurm 计算后端也会出现在服务器列表中。

需要服务器已有的 OpenSSH 客户端，且远端安装 Python 3。文件读取程序随只读请求发送，不需要在远端安装本插件。

连接严格检查 `known_hosts`，不自动接受新主机指纹；通过已有可信途径核对并登记主机后再连接。新建连接忽略用户 SSH 配置中的执行性指令，禁用 agent 转发；复杂 ProxyJump 配置使用已有审核过的 SSH 后端。

**连接当前服务器** 打开真实交互式 SSH 终端。支持服务器上的 SSH agent、密钥以及终端内密码登录。密码登录后复用当前连接控制 socket，文件面板刷新即可浏览。密码仅进入终端输入，不写入科研记录。文件浏览不会弹出密码框：若没有密钥或已认证连接，先在下方终端完成登录。

远端根目录只限制文件浏览范围；交互终端使用 SSH 账户本身的权限。断开关闭 SSH 会话，远端脱离会话运行的作业仍需通过自己的调度器或进程管理器停止。

## Colab 与其他 Notebook 服务器

从 **添加连接 → Colab / HTTPS 桥接** 下载 **连接 Notebook**：

1. 在自己的 Colab runtime 中打开该 Notebook，执行启动连接桥的单元格。它只使用 Python 标准库，监听 `127.0.0.1:8765`，显示随机连接令牌。
2. 通过自己的 HTTPS 隧道转发 8765 端口。Notebook 提供可选的 ngrok 单元格，需要自己的账户令牌。已有隧道时跳过它。
3. 将 HTTPS 地址和连接令牌填入 Science 面板。之后可浏览 `/content`、预览文件，并连接该 runtime 的终端。
4. 完成后执行 Notebook 最后一个单元格，关闭桥接、终端和可选隧道。

其他 Linux Notebook/服务器也可以运行安装包中的桥接：

```sh
export SCIENCE_WORKSPACE_TOKEN="自己生成的至少32字符随机令牌"
python3 workers/workspace_bridge.py serve --root /your/data --port 8765 --allow-terminal
```

不传 `--allow-terminal` 时只允许文件访问。根目录是文件访问边界；终端拥有 runtime 用户权限。完整访问权限的 DSH 会话才可连接远端。非本机桥接地址必须使用 HTTPS，重定向不会携带令牌。连接地址和令牌只存于当前插件进程，不写入 Store、模型上下文或日志。

这条连接是用户直接操作的文件/终端通道，与现有官方 Colab MCP 受管计算适配器分开。它不会改变计算授权、自动提交科研作业，或将官方 MCP 的未验收能力标记为已验收。

## 终端与生命周期

本地/SSH 终端使用 DSH 原生 PTY；支持持续工作目录、Tab 补全、Ctrl+C、交互程序、多个终端及尺寸调整。刷新页面可以重新接入仍在运行的终端。每会话最多 4 个活动终端，插件总计最多 32 个；无页面连接的空闲终端在 10 分钟后关闭。

所有入口使用 DSH 登录认证。终端、远端连接绑定创建它的会话，即使另一会话使用相同工作区，也不能读取或操作它。POST 操作校验同源与会话 CSRF；权限变化会停止原有终端。本地受限权限必须通过原生沙箱执行，不自动扩大权限。插件卸载/重载关闭自己的连接和本地终端，终端文本不自动登记为科学证据。

## 本轮验证

已通过 DSH 0.2.0-rc.2 原生文件/PTY/HTTP 生命周期测试、Chromium 桌面与手机布局、受控 SSH 回环连接，以及真实 Python HTTP 桥接的文件/终端测试。SSH 测试使用临时密钥、严格主机验证和隔离回环 sshd。另在隔离 profile 安装实际 npm 包，验证了主聊天页「服务器」按钮、原生右侧栏、CSV 预览和终端操作。

真实外部 SSH 服务器、Google Colab 登录/runtime 和外部 HTTPS 隧道未验收；不将本机桥接测试等同于 Colab 线上验收。文件/终端回归不调用模型；主聊天页验收使用 1 次离线脚本模型协议回复创建会话边界，外部模型和付费调用为 0。

```sh
npm run test:workspace-native -- /absolute/path/to/dsh/package.json --browser --ssh
```

浏览器测试使用 `SCIENCE_PLAYWRIGHT` 和 `SCIENCE_CHROMIUM` 指定安装路径；`--ssh` 需要 OpenSSH 的 sshd、ssh-keygen。终端前端静态资源随包分发，页面运行不访问 CDN；固定版本、哈希和 MIT 许可证保存在 `src/workspace/vendor/`。
