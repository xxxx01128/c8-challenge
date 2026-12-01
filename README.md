# wechat-class-manager

> 把微信群变成班级管理系统。不是替代微信，而是在消息流上加一层「可查、可追、可行动」的结构。
>
> C8 真实项目落地 · 作者：刘衡慧 · Python 3.9+ · 零第三方依赖 · 44 条单测 · 53 条难例分类准确率 92.5%

---

## 1. 它解决什么问题

| 课程管理现状 | 这个系统做的事 |
|---|---|
| 老师手动翻群文件找提交 | 命名规范的文件消息自动识别为提交，生成学生×挑战矩阵 |
| 考勤/活跃「全凭感觉」 | 每人消息数、活跃天数、提问/回答次数可查 |
| 好问题淹在聊天流里 | 提问与回答按 `reply_to`/时间窗配对，沉淀成 FAQ |
| 发了通知不知道谁看了 | 提交矩阵 + 缺件清单 + 预警（截止前 3 天未交） |
| 不了解每个学生卡在哪 | 画像：发言、提交、提问主题、帮助他人次数（只描述行为，不评价人） |

一句话：**老师问「C4 还有谁没交」，Agent 直接给名单和缺件项，不用再翻 300 条聊天记录。**

## 2. 快速开始（3 条命令）

```bash
cd 刘衡慧_C8_demo

# 1) 用自带脱敏样本跑完整链路（不需要微信、不需要联网）
python pipeline.py

# 2) 问问题
python query.py "C4 还有谁没交？"
python query.py --batch demo_questions.txt

# 3) 跑测试
python -m unittest discover -s tests -v
```

产物全部在 `out/`：

| 文件 | 内容 |
|---|---|
| `out/messages.jsonl` | 标准消息流（schema 见 `schemas/message.schema.json`） |
| `out/classified.jsonl` | 每条消息的意图标签 + 命中特征 |
| `out/linked.jsonl` | 消息与挑战的关联 |
| `out/submissions.json` | 学生×挑战矩阵、缺件清单、命名异常 |
| `out/qa_pairs.json` | 问答沉淀 + 未答提问 |
| `out/class_graph.db` | Property Graph（SQLite） |
| `out/reports/weekly_report.md` | 班级周报（事实 / 行动项 / 建议） |
| `out/reports/challenge_C8_summary.md` | 单挑战提交小结 |
| `out/reports/nudges.md` | 预警清单 + 私信文案（dry-run） |

接入真实微信见 [SETUP.md](SETUP.md)；接不上也没关系，回放 JSONL 就能跑通全部功能。

## 3. 架构：三层

```
Layer 3  CLASS MANAGEMENT SKILLS   submission-tracker / qa-sink / student-profile / class-report
              ↑ 读图、写报告          （query.py 把中文问题路由到这些查询）
Layer 2  AGENT RUNTIME             classifier → challenge_linker → graph_store；watcher 做增量
              ↑ 分类 / 关联 / 推理    （OpenClaw / Claude Code 通过 SKILL.md 发现并调用）
Layer 1  WECHAT CHANNEL ADAPTER    wechat-cli / sqlcipher / jsonl → 标准 JSONL
              ↑ 传输
```

设计取舍写在 [docs/architecture.md](docs/architecture.md)，已知边界写在 [docs/limits.md](docs/limits.md)。

## 4. 模块清单

| 文件 | 层 | 职责 |
|---|---|---|
| `wechat_bridge.py` | L1 | 三个数据源 → 标准 JSONL；类型识别；时间窗过滤 |
| `classifier.py` | L2 | 七类意图分类（规则版 + 可选 LLM），输出命中特征 |
| `challenge_linker.py` | L2 | 消息 → C1…C8 关联（文件名 > 显式 ID > 关键词） |
| `submission_detector.py` | L3 | 提交矩阵、缺件、命名异常 |
| `qa_extractor.py` | L3 | 问答配对、FAQ、未答提问 |
| `graph_store.py` | L3 | Property Graph CRUD + 查询（学生提交、缺交、活跃、FAQ、画像、互助） |
| `reporter.py` | L3 | 周报 / 单挑战小结 / 快照 |
| `nudger.py` | L4 | 截止预警、沉默学生、提交率预警（dry-run 文案） |
| `watcher.py` | L4 | 增量处理：只跑 checkpoint 之后的新消息 |
| `query.py` | L3 | 中文问题 → 8 种查询类型 + 关键词兜底 |

每个模块都能单独当 CLI 跑（`python <module>.py --help`），也能被 `pipeline.py` 串起来——这就是验收要求里的「可独立运行，也可 pipeline 组合」。

## 5. 验收对照（对应挑战 PDF 的四级）

| Level | 要求 | 本仓库的实现 | 证据 |
|---|---|---|---|
| L1 Bronze | ≥100 条消息、符合 schema、区分类型、支持时间范围 | 163 条；6 种类型；`--days/--since/--until`（**合成数据达成 / 真实群接入未达成**） | `test_bridge.py` 7 条；`out/messages.jsonl` |
| L2 Silver | 分类准确率 >70%、≥5 个提交、≥10 组 Q&A、模块独立可跑 | 92.5%（53 条独立难例）；20 个提交对；23 组问答 | `out/hard_metrics.json`；`test_classifier.py` |
| L3 Gold | Skill 目录 + SKILL.md、属性图 ≥20 学生 × 8 挑战、≥5 类自然语言查询、测试通过 | 6 个子技能；20 学生 × 14 挑战 / 240 节点 / 370 边；8 类查询；44 测试 | `skills/*/SKILL.md`；`test_graph.py`、`test_query.py` |
| L4 Platinum | 定时监控、增量处理、告警、报告 | `watcher.py`（checkpoint 增量）、`nudger.py`（3 类告警）、`reporter.py` | `test_watcher.py`；`out/reports/` |

> 诚实声明：L1 的「从本地微信库提取」这一段，交付包里跑的是**合成但结构相同**的样本数据（真实微信库需要本机登录态解密，也不能带同学隐私出门）。适配器代码是真的，`--source wechat-cli` 找不到工具会明确报错而不是假装成功。

## 6. 目录

```
刘衡慧_C8_demo/
├── README.md / SETUP.md / SKILL.md / LICENSE
├── 各模块 .py（见上表） + pipeline.py
├── skills/            # 6 个子技能，每个都有 SKILL.md + 可调用 .py
├── schemas/           # message / submission / student schema + domain-graph.yaml
├── config/            # challenges(.json/.yaml) / group_config(.json/.yaml)
├── sample_data/       # raw_messages.jsonl（163 条）+ hard_testset.jsonl（53 条人工标注）
├── tests/             # 44 条单测
├── tools/             # 数据生成、配置渲染（可复现）
├── docs/              # architecture.md / limits.md
└── out/               # 全部产物（可删除重建）
```

## 7. 许可

MIT。样本数据为合成数据，人物姓名取自课程同学名单但对话内容全部生成，不含真实聊天记录。
