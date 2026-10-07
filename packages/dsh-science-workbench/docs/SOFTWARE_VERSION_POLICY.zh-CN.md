# 实际执行环境与版本选择

未使用时不遍历 195 个技能的依赖。主 science_run、用户接管计算、图形计算和 Shiny UI 分别在实际使用前探测；Shiny 使用 UI role，R 计算使用 COMPUTE role。Python AST 识别直接 import 和字面量 subprocess 命令；R 识别直接 library/require；用户还可声明 packages。动态 import、任意 bash、远程 shell 和未注册程序不是可静态完备检查范围。

| 对象 | 实际观测 | 官方来源与规则 |
|---|---|---|
| Python | sys.executable/realpath/hash/version/prefix/sys.path/import 路径和发行包 | python.org FTP，必须找到精确无 rc/dev 后缀的源码发行文件，不能把数字目录当正式版；PyPI JSON；packaging PEP 440 排除 rc/dev、语义等价比较；requires_python 区分最新稳定与解释器候选 |
| R/包 | Rscript/R.home/hash/.libPaths/包库位置/版本/Bioc release | CRAN R 源码及 DESCRIPTION，R 包的 3.8-6 归一化为数值段 3.8.6；Bioconductor stable config 与当前 release PACKAGES 分开 |
| Shiny | 单独 R UI 环境中的 shiny/jsonlite/httpuv/curl | 同上，打开页面前也经过版本门 |
| CLI | 固定探针 nextflow/nf-core/java/samtools 的 path/hash/实际输出 | Nextflow/samtools 官方 GitHub；nf-core PyPI；Java Adoptium LTS 主版本 |
| nf-core pipeline | 固定 revision 与 commit，真正运行所在主机/容器 | 官方 nf-core GitHub release 与固定计划 |
| Docker | image ID/架构/daemon/project/mount/cache + 容器内版本 | 不以宿主 Python/Java 代替；不 pull 浮动 latest |

状态包含 UP_TO_DATE、UPDATE_AVAILABLE、MISSING、INCOMPATIBLE、UNKNOWN、UNSUPPORTED。核验失败/限流/403/网络错误保留来源和 checkedAt，不拿旧缓存宣布最新版已核验。待 dispatch 的软件检查超过默认一小时会重新核验，适用的明确选择继续复用；ETag/Last-Modified 的 304 是重新验证；缓存错误只显示历史时间。Bioconductor 官方 config 本次遭遇 403，对该查询如实记录 UNKNOWN，不给任意猜测的 stable release。

兼容候选只证明声明的元数据约束，不能证明平台 wheel、系统动态库、所有方法 API 或所有样本可执行。Python requires_python 的不兼容最新版本会明确标记；R/Bioc release 约束与最新 release 分开。当前实际验证的库组合见 CSV；其他组合仍需实际运行检查。

检测到未决新版/未知核验时不创建正式 run/job、不安装、不调用正式 pipeline。选择只有三个真实用户动作：KEEP 保留观测版本；UPDATE 选已解析的稳定版本；SPECIFY 选明确数字版本。沉默、timeout、作者 approved 字段均无效。选择后若环境未匹配，保持 ENVIRONMENT_REQUIRED。

认证 Science 页面提供每个软件的选择和现有解释器绝对路径/R library 激活；没有作者模型批准工具。新的独立环境需由用户准备，例如在新的 venv 安装固定 `package==VERSION`，或在新的 R library 安装匹配版本；doctor、预检和选择本身不安装。不会覆写共享环境。观察到版本完全匹配后才登记 execution-environment，旧持久内核保留。

用户已在原生可信 user/message 中明确写“使用 Python 3.12.10 …”可沿用该具体选择，仍记录新版提示；不会从论文或工具资料伪造用户偏好。普通口语无法无歧义解析时进入实际版本选择表。决定绑定 project/session/task、真实执行器和依赖指纹；增加依赖、换解释器/库/release 或磁盘漂移都会重新检查。

```sh
node bin/science.mjs doctor
node bin/science.mjs software-check --language python --python /absolute/env/bin/python > check.json
node bin/science.mjs software-decide SOFTWARE_CHECK_ID # 使用 check.json 的真实 id、相同 cwd 和 state-root
# software-decide 只接受交互式真实终端
node bin/science.mjs nfcore versions --pipeline rnaseq --revision 3.23.0 --out versions.json
node bin/science.mjs nfcore choose-versions --receipt versions.json --out choice.json
```

CLI 参数以 `--help` 为准。nf-core prepare/launch/resume 均验证签名和环境；模型编辑 source=INTERACTIVE_CLI 不能成为有效选择。签名 authority 默认位于用户私有 local/state，可用 SCIENCE_VERSION_AUTHORITY 指定；新分析容器只挂载公钥。原计划 resume 保持原镜像/代码/输入/cache，变版本创建新运行；新 plot-replay 先校验锁定解释器和依赖，拒绝在别的环境静默重算。

0.9.6 无新版签名的旧 nf-core 计划不能直接用新控制器绕过版本门；保留原安装包与原 runtime 按旧合同继续，或在新候选独立目录重新预检/冻结。复制历史 plan 不会自动改锁。

Docker 首次构建是单独引导安装：`docker build --execute` 还必须在真实用户终端显示官方最新版/未核验状态，明确 keep 固定 digest、update 解析最新 nf-core 镜像 digest，或 specify 固定官方镜像。空输入和自动管道不是选择；已有 tag 拒绝覆盖。选择只授权该固定镜像安装，目标软件尚未实际观测时不报告 UP_TO_DATE；构建后正式计算仍须在实际镜像执行 versions/choose-versions。新 image build 未在本轮运行，不把其单元协议测试当镜像兼容实测。
