# 架构说明（为什么这么设计）

## 一、三层蛋糕，对应三个失败点

挑战给的架构是：Adapter（传输）→ Runtime（认知）→ Skills（业务）。我按这个分，是因为三层各自会坏在不同地方：

| 层 | 坏了会怎样 | 我的应对 |
|---|---|---|
| L1 传输 | 取不到消息、类型判错、时间窗错 | 三个数据源统一到一个 schema；没有数据源时明确报错，不返回空数组 |
| L2 认知 | 把所有文件都当提交、把闲聊当提问 | 规则版每步输出 `signals`（命中特征），错了能看出错在哪一步 |
| L3 业务 | 报告数字对但没人能用 | 报告先给事实、再给行动项、最后给建议；预警按人聚合、不超过 3 条 |

## 二、几个关键取舍

### 1. 零第三方依赖，而不是「先装 pandas」

理由：这是给班主任用的工具，装环境本身就是门槛。全部用标准库（`json`/`sqlite3`/`re`/`unittest`），
现场答辩机器断网也能跑。代价是自己写了一个 40 行的 JSON Schema 校验器（`schema_check.py`），
而不是用 `jsonschema`——够用，且出错信息是中文。

### 2. 规则分类器而不是一上来上模型

- 规则版在 53 条独立难例上 92.5%，且每条判断可解释（`signals`）。
- 模型版是**可选增强**（`--use-llm`），失败自动回落。这个顺序很重要：如果先做模型，
  没网/没 key 的时候整个系统就废了，而「老师打开就能用」比「模型更聪明」更优先。
- 没有上 embedding / RAG：班级群的问题类型高度集中（8 类），规则路由先跑通；
  等真实提问分布出来再决定要不要替换兜底检索，避免为了「显得先进」上重方案。

### 3. SQLite 存属性图，而不是 Neo4j

20 学生 × 14 挑战 ≈ 240 节点 / 370 边，SQLite 查询是毫秒级。Neo4j 的安装与运维成本
远大于它带来的收益。接口按 property graph 抽象（`add_node`/`add_edge`/`neighbors`），
真要换库只改 `graph_store.py` 一层，`query.py` 不用动。

### 4. 提交判定必须「先认人，再认挑战」

第一版只看「文件名里有没有 C8」，结果 `C8_参考资料.pdf` 被当成提交。
第二版改成：文件名必须以群里某个同学的名字开头 + 含合法挑战 ID（`naming.py`）。
误判从 8 条降到 0 条——这个 bug 是拿 53 条难例测出来的，不是拍脑袋想到的。

### 5. 预警默认 dry-run

自动发消息有两个真实风险：个人号自动化封号、以及「催交」本身是对外行为。
所以 `nudger.py` 只生成文案并打印真实发送命令，发送必须人工执行。
这不是没做完，是刻意不做。

## 三、数据流

```
微信库 / wechat-cli / jsonl
        │  wechat_bridge.py（类型识别、时间窗、teacher 标记）
        ▼
out/messages.jsonl
        │  classifier.py（规则打分 → 七类标签 + signals）
        ▼
out/classified.jsonl
        │  challenge_linker.py（文件名 > 显式 ID > 关键词）
        ▼
out/linked.jsonl
   ├── submission_detector.py → out/submissions.json（矩阵/缺件/命名异常）
   ├── qa_extractor.py        → out/qa_pairs.json（FAQ/未答）
   └── graph_store.py         → out/class_graph.db（属性图）
                                   │
                    reporter.py / nudger.py → out/reports/*.md
                                   │
                              query.py（中文问题 → 8 类查询）
```

`watcher.py` 在这条链路上面包一层 checkpoint：新消息才走分类，派生结果重算（20 人规模是毫秒级）。

## 四、如果要换成多班 / 多学期

现在的假设是「一个群 = 一个班 = 一个学期」。扩展点已经留好：

1. `config/group_config.json` 的 `group_id` 作为图的分区键，`class_graph.db` 改成 `graph_<group_id>.db`；
2. `challenges.json` 的 `due_date` 按学期分组；
3. `query.py` 的路由不变，只需在入口加一个「哪个班」的参数。

没有现在就做，是因为真实需求还没出现——C8 的教训是「不要为想象中的用户写功能」。
