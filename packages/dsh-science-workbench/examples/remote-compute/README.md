# 本地受控代表例

需要 Node 24、Linux、可用的用户级 systemd/cgroup 和 Bubblewrap。只计算代码内的模拟数值，使用新的临时项目与独立策略目录，不读取真实科研数据，不连接远端，不使用账户算力。

```sh
node examples/remote-compute/local-demo.mjs --execute --keep-current --output /absolute/new/python-demo
node examples/remote-compute/local-demo.mjs --execute --keep-current --r --output /absolute/new/r-demo
```

两个参数明确允许这个本地模拟例及保留当前已安装版本。例子经过项目授权、独立代码审查记录、真实执行器版本门、不可变计划、签名 permit、持久作业、监控、退出与工件校验，输出 `result.json` 与 `evidence.json`。科学审查仍为 NOT_RUN。展示代码只是一个可自行审阅的代表例，CLI 审查记录不是独立审查者的科学认证。

新目录必须不存在。用户级 systemd 单元及策略目录保留用于证据核对；完成后资源已释放。没有安装器、sudo、Colab 登录或真实 SSH 验收。
