# 设计包检查记录

检查对象：设计文档与候选 JSON 格式；不是已实现插件。

实际执行的本地检查：

- 5 个 JSON 文件可解析。
- Draft 2020-12 schema 通过 check_schema。
- 7 个明确标记 synthetic 的样例通过结构校验。
- 非零 exit code 的伪成功样例被 schema 拒绝。
- 34 个验收编号均能在验收计划中找到。
- README 所列 17 个主要引用文件存在；检查记录本身另计。
- 样例内部 record references 可解析。

验证库：jsonschema 4.26.0。

未执行：DSH 安装、模型调用、Python/R 科学内核运行、连接器真实查询、科研分析、复现、隐私渗透测试和 Web UI 端到端测试。所有 runtime 状态维持 NOT_STARTED/NOT_RUN。

样例中的全零 hash 和 urn 地址只是合成 schema fixture，不代表真实文件、工具执行或科学证据。结构校验不保证权限、文件哈希、科学正确性或跨记录业务规则。
