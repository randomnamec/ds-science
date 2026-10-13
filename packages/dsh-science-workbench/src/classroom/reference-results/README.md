# 维护者参考运行结果

每门课一个 `<lessonId>.json`（如 `rnaseq.json`）。维护者**真实运行**课程后填写；没有文件时课堂显示 `NOT_RUN`。格式不合规时显示 `INVALID`，不会展示。

```json
{
  "status": "RECORDED",
  "runAt": "2026-10-20T10:00:00+08:00",
  "operator": "维护者姓名",
  "computeTarget": "local",
  "dataScope": "subset",
  "subsetNote": {"en": "first 2,000,000 read pairs per run", "zh": "每个 run 前 200 万对读段"},
  "pipeline": {"name": "nf-core/rnaseq", "release": "3.x", "commit": "<git sha>"},
  "software": {"STAR": "2.7.x", "salmon": "1.10.x"},
  "inputs": [{"accession": "SRR1039508", "md5": "<32 位官方 MD5>"}],
  "steps": {
    "align-quant": {
      "star_salmon": {
        "summary": {"en": "...实际观察...", "zh": "...实际观察..."},
        "metrics": {"uniquely_mapped_percent": {"SRR1039508": 0}},
        "files": [{"path": "results/multiqc/multiqc_report.html", "sha256": "<64 位>"}]
      }
    }
  }
}
```

`steps` 的键是课程步骤 id，第二层是方法 id（与课程中的方法卡片一致），因此每个分支都可以有自己的参考结果。数字必须来自实际运行文件，并以 `files` 的哈希溯源。
