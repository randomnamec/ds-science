# 插件更新

当前版本 **0.10.0-dev.18** 对应 **DSH 0.2.1-rc.2**。旧版 dev.16 的 `engines.dsh` 精确要求 0.2.0-rc.2，因此升级宿主后会被拒绝加载；这是版本声明不匹配。安装 dev.18 后重启 DSH，保留原 profile 和科研记录。若旧插件已停用，可直接在宿主插件管理页安装 `git+https://github.com/randomnamec/ds-science.git#main`，或安装下面构建的新 tgz；无需先删除数据目录。

从 0.10.0-dev.9 源码版开始，DSH 左侧导航会在检查到更新后显示 **New version available / 发现新版本** 和 **Update now / 立即更新**。侧栏收起时保留下载图标。使用指南中始终可以检查更新，并查看运行中的版本与仓库中的版本。

页面打开时自动检查，打开的页面每小时重新检查。后台检查只读取固定仓库 `randomnamec/ds-science` 的 `main` 分支和包版本元数据，不安装插件、不请求模型、不下载科研数据。私有仓库使用启动 DSH 的本机 Git 配置与已有凭据，不向浏览器返回凭据。访问失败时显示可重试的提示。

点击 **立即更新** 后，插件通过 DSH 原生插件管理器下载和安装刚检查到的固定 Git 提交，显示下载/安装状态。重复点击不会提交第二次安装。安装仍使用 DSH 的包兼容性检查、配置锁和失败恢复流程；不会自动批准依赖构建脚本，也不会移除研究记录。

从 0.10.0-dev.11 开始，点击更新会先刷新更新状态和页面校验令牌，恢复长时间打开页面后过期的校验信息。若仓库目标已变化，界面展示新版本，需再次点击才会安装。明确的请求拒绝显示失败原因，可重新检查后重试；网络中断、服务端异常或安装响应无法确认时，才显示“更新状态暂不可用”，并只查询状态，避免重复提交安装。使用指南显示中文或英文的连接、访问地址、校验、兼容性及下载失败提示。

从 0.10.0-dev.12 开始，macOS DSH 桌面客户端也可正常更新和开始上课。桌面壳先验证 `dsh-app://app` 来源，再附带宿主认证转发请求，并移除 `Origin` 请求头；旧插件把该正常请求误报为 `SCIENCE_ORIGIN_DENIED`。修复版使用 DSH 的 `connection.requestRejection` 校验宿主与来源，继续要求认证和未过期的 CSRF 令牌。非法来源、跨站请求和未信任的 Host 仍被拒绝。没有该宿主接口的旧运行时保留严格浏览器同源校验，不自动放行缺少 Origin 的请求。

DSH 0.2.0-rc.2 在更新已经运行的包后返回 **需要重启**。界面会显示“更新已安装，重启 DSH 后启用新版本”，并保留该状态；刷新浏览器不能替代重启 DSH。插件不自行结束 DSH 进程或研究任务。重启后按新包重新检查，不把已安装但尚未加载的版本当作当前运行版本。

仓库中的版本低于当前运行版本时，不提供降级安装。通过固定 Git 提交安装的包也能识别相同版本号下的 `main` 提交变化；从本地 tgz 安装且没有 Git 提交身份时，根据版本号判断。因此每次源码发布都应同步提升根 `package.json` 和独立插件 `package.json` 的版本。

历史安装包不能自行获得新增代码。第一次使用需要安装包含本功能的源码版，并重启 DSH：

```bash
science_plugin_ref="$(git ls-remote --exit-code https://github.com/randomnamec/ds-science.git refs/heads/main)" &&
science_plugin_revision="${science_plugin_ref%%[[:space:]]*}" &&
dsh plugin --profile web add "git+https://github.com/randomnamec/ds-science.git#${science_plugin_revision}"
```

请将 `web` 换成自己使用的 profile。后续更新可通过界面完成下载和安装；若仓库访问凭据或 Git 不可用，先修复本机访问，再在指南中检查更新。

也可先构建并安装 `dist/dsh-science-workbench-0.10.0-dev.18.tgz` 并重启 DSH。保留的历史安装包不会被改写。旧版本的更新按钮无法自行修复旧代码；遇到此问题时先手动安装一次修复版。

```bash
python3 scripts/workbench/package.py
dsh plugin --profile web add /absolute/path/dsh-science-workbench-0.10.0-dev.18.tgz
```

验证包括固定提交、版本比较、防降级、并发/过期目标、认证/同源/CSRF、失败与重试，以及隔离原生 DSH 的本地包升级与重启加载。原生浏览器验收使用离线版本发现夹具和受控本地更新包；真实私有仓库的只读版本检查单独实测。此验证不代表科学案例计算或真实私有 Git 下载到安装的全流程已经实跑。
