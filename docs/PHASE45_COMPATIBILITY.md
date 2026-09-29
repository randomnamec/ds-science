# 兼容性与发行范围

| 对象 | 已观察结果 | 限制 |
|---|---|---|
| DSH 源码 | 0.1.7-rc.2 / 477b4f420553e8a52c2fbccc464d7561b239c443 | 未切 master/latest |
| 宿主闭包 | 固定 macOS arm64 archive，独立安装、真实启动 | 不等同 npm 官方发行包一致性证明 |
| Node | v26.5.0 | 其他版本 NOT_RUN |
| 官方测试核心 | 0.3.1-phase3b.14，74成员保持冻结；实际15次新增官方请求 | 完整工作流FAILED/PARTIAL |
| 离线候选核心 | 0.3.1-phase3b.16，74成员一致，定向宿主/Python/R/生命周期通过 | 模型NOT_RUN；与alpha.3组合未验证 |
| 可选扩展 | 0.4.0-alpha.3，11发行成员源码/包/安装一致 | 仅合成元数据与方法版本 |
| Python/R | 既有锁定 prefix 的真实执行/核查/干净复跑均通过 | 本轮未重建新的科学 prefix；Phase2 两 prefix 历史保留 |
| native lifecycle | 仓库外 CWD，独立 DSH_HOME；卸载、重装、重启回放 | 同一开发机/用户，不是独立科研人员试用 |
| production DSH | 不修改、不升级 | 0.1.1-rc.2 兼容性 NOT_RUN |
| Linux/Windows/其他CPU | NOT_RUN | 无兼容声明 |
| SSH/Slurm | 本地纯参数/回执解析和模拟调度器 | 无 live transport；远程运行 BLOCKED |
| 内存/OOM | 沿用 NOT_ENFORCED / NOT_RUN | 不声称强沙箱或多用户部署 |

`audit/phase5/SBOM.cdx.json` 枚举独立 profile 已安装的58个包组件及其 manifest hash；不是完整系统、宿主闭包或科学环境的全量 SBOM。后两者另附宿主锁和科学环境锁。许可证字段来自相应 manifest，没有因此主张所有衍生传播义务已完成。源码为项目原创实现及已记录的合法来源；扩展 NOTICE/UNLICENSED 明确为本地私有开发交付，未作正式发布或开源许可承诺。

安装首次确有 npm registry 下载，即使调用环境设置 npm_config_offline。这些版本与前期已安装组件核对，无新领域计算依赖；以后安装仍可能需要 registry/cache。当前包不含模型凭证、生产 auth、测试 driver 或第三方专有实现。
