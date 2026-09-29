# Phase 2 测试计划补充（保留初始冻结文件）

初始 24 类范围与容差不变。实现过程中新增以下更具体的测试安排，不降低验收要求。

- P2-01：真实 A/B 使用同一未移动根清单和同一固定宿主。旧读取策略观察到 139 个 failed-to-import；声明唯一 package.json 的读取权限后 ready。CLI 摘要没有展开 ERR_MODULE_NOT_FOUND，因此断言失败插件数，保留原先过窄错误字符串断言的失败记录。
- P2-02/08/20：macOS 禁止嵌套 sandbox-exec；改由安装包显式 launcher 启动受信 broker，给每个 kernel 单独施加 OS 策略。kernel 名必须 science-python/science-r，禁止 Jupyter 的 python→默认 kernelspec 回退。每个 kernel 仅开放自身五个 Jupyter 端口；禁用会重选端口的 Jupyter cache_ports，保留最初端口不匹配的失败记录。broker 无模型入口，Python socket 出口阻断；不宣称同用户攻击面完全隔离。
- P2-15/23：区分 environment_spec_id（锁定软件与设置）和 environment instance ID（实际 prefix、解释器与 R 库路径）。第二个真实安装 prefix 应保持 spec 相同、instance 不同。执行旧配方时回执同时保留 recipe_environment_id 与实际 environment_id，不回写旧配方。
- P2-17：IRkernel 的退出处理使 q()/base::quit() 不能作为确定性进程崩溃 fixture；它们实际完成了请求，因此 succeeded 回执本身不是伪报。改用经审查的 R 自身 PID 的 SIGKILL，断言真实 returncode=-9；Python 使用 os._exit(17)。这仅验证进程崩溃，绝不称为 OOM；OOM 仍 NOT_RUN。
- P2-17/21：权威日志最多 64 KiB；向 DSH 返回单独的 4096 字符日志预览，防止宿主通用输出截断破坏 JSON。预览截断与执行日志超限是不同字段。

- P2-05/16：补充两项目同时真实执行，同语言各用独立 kernel；中断 A 时 B 必须保持 running。首次暴露生命周期循环对其他项目查找抛错，新增项目过滤后复测通过。
- P2-02/22：补充缺失 prefix/stale IPC 的实际 doctor 路径，以及动态卸载时真实 broker、两内核、socket 和连接文件消失；这两项曾触发真实产品故障，所有失败保留。使用 Cordis effect disposer，处理 readline 转发错误，明确关闭 Python 3.12 server 的活动 stream 后再 wait_closed；launcher 单独回收 broker 退出。
- P2-21：历史 session 在真实 sidebar 中分页，测试显式展开 Show more 后定位；不以测试选择器超时判定历史数据消失，也不绕过浏览器展示。错误与取消 UI 分别覆盖 Python 和 R。
