# 十分钟体验

将 `data.csv` 和 `analysis.py` 复制到新的 DSH 工作区，选择 Science preset，然后输入：

> 这是构造的演示数据。请登记 data.csv，执行 analysis.py，保存 summary.json，并展示每组的 n、均值和标准差。不要把它当作真实实验。最后给我成果工作区和复跑包。

此例只需 Python 标准库。预期每组 8 个观测值，control 均值 2.0875，treated 均值 3.0875。标准差使用样本标准差，不进行生物学推断。

进一步尝试：请求生成保留散点的图，并同时交付 PNG、SVG 和绘图脚本；请求对一份原始文献建立逐条主张的证据表；在工作区为某个成果版本添加批注，然后让助手修订。

下载复跑包后，在新目录用 CLI 实际复跑并检查 `replay-report.json`。启用独立模型复核前，先配置 DSH 的 provider 和插件的 reviewer 设置。
