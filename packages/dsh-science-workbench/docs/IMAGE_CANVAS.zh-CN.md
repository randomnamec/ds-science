# 图片画布与按需 Shiny

运行阶段卡中的图片网格默认打开图片画布。画布读取已登记图片的固定 SHA-256，不自动启动 R、不提交模型请求。支持缩放、点选/框选批注、勾选批注重绘和参考原图并排。

点击「Shiny 实时修图」才为当前图片创建独立 R Shiny 界面。不会打开最近一次无关的示例模板。打开按钮通过原生计算服务登记本机 connect/probe/port_forward 权限，权限仅用于界面，无 execute/upload/外网目的地。软件版本仍走原生人工选择；只读访问模式仍保持只读。关闭工作台时回收本次界面授权。

## 接口

- `GET /science/canvas?session=<id>&artifact=<id>`：画布。
- `GET /science/canvas/context?...`：图片、数据配方、批注、重绘请求、固定结果表与溯源。
- `GET /science/canvas/image?...`：经项目权限和哈希校验的 PNG/JPEG/WebP。
- `POST /science/canvas/action?...`：`annotate` / `redraw` / `shiny`。必须提交当前 SHA-256 与会话 CSRF；原生连接认证和同源检查始终有效。
- 原生工具 `science_image_context`、`science_image_recipe_register`、`science_image_redraw_complete`。

## 数据与运行链

`image-recipe/1` 是不可变记录，绑定图片 SHA、固定 CSV SHA、x/y/SD 列、参考图片/裁切、SSH 后端、外观参数。当前固定表预览支持 `line-band`；没有配方的图片可以批注，但不能据像素推断科学数值。

`annotation` 记录图片 ID、SHA、归一化点或矩形和批注文本。重绘必须显式勾选批注；来自另一图片版本的批注不能混用。

`image-redraw-request/1` 记录旧图片、固定表、批注 ID、配方 ID、原生请求 ID、幂等键和状态。相同键/内容只提交一次；相同键/不同内容拒绝。模型提交失败保留 `DISPATCH_FAILED`；`DISPATCHED` 只表示已交给原生会话，不表示作业或科学验证完成。

画布重绘调用当前原生会话的 `sessionController.prompt`，由原生模型路由（默认 DeepSeek）调用 `science_compute`。保留代码审查、软件版本人工选择、输入分类、精确上传授权、受管 SSH 作业和日志。没有绕过 DSH 原生工具或注入运行事件。

完成工具要求新图片来自已完成且采集 VERIFIED 的受管作业，与指定后端一致，且显式声明旧图和固定表为输入。P1 关联加入 ANNOTATION、IMAGE_RECIPE、COMPUTE_JOB、CODE 及输入/输出记录。旧图、失败和审查记录继续保留。

Shiny 只调整固定结果表的字号、线宽、配色和标签预览。正式导出仍发送到原生 DeepSeek → SSH 流程并登记新版本。界面预览不表示科学正确性已验证。
