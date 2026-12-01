---
name: class-report
description: Layer 3 报告生成。输出周报（事实 + 行动项 + 建议）、单挑战小结、预警清单（dry-run 文案）。
---

# class-report

## 输入

`out/linked.jsonl`、`out/submissions.json`、`out/qa_pairs.json`

## 输出

- `out/reports/weekly_report.md`：这周发生了什么 / 提交矩阵 / 活跃度 / FAQ / 需处理 / 下周建议
- `out/reports/weekly_snapshot.json`：同一批数字的结构化快照（供看板或后续对比）
- `out/reports/challenge_C8_summary.md`：单挑战提交小结
- `out/reports/nudges.md` + `nudges.json`：预警与私信文案

## 运行

```bash
python reporter.py --messages out/linked.jsonl --submissions out/submissions.json \
    --qa out/qa_pairs.json --days 7 --challenge C8
python nudger.py --messages out/linked.jsonl --submissions out/submissions.json --lead-days 3
```

## 报告原则

1. 每段先给事实（数字），再给行动项，最后给建议；不写「整体良好」这类没有信息量的句子。
2. 预警按人聚合、每人最多 3 条，避免 224 条提醒等于没有提醒。
3. 催交文案默认 dry-run：自动化发消息有封号与打扰风险，必须人工确认后执行。
