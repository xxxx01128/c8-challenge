"""手工撰写 54 条「难例」标注集（与生成器的模板完全不同）。

上一版评估用的是生成器模板抽出来的 60 条，规则几乎必然全中（100%），
这个数字没有意义——它测的是「规则能不能记住模板」，不是「规则能不能泛化」。
所以这里另写一份：换说法、带错别字、老师参与讨论、命名不规范、链接但其实是提问等。
标注由作者逐条给，拿不准的先标成 gold，再用 --explain 复核。
"""
from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "sample_data" / "hard_testset.jsonl"

T = "班主任·王老师"
H = "助教·李老师"

CASES = [
    # ---- 通知 6 ----
    ("a1", T, "text", "@所有人 明天 20:00 答疑改到 21:00，腾讯会议号不变。", "announcement"),
    ("a2", T, "text", "【重要】C8 的 proposal 提交后不允许再改文件名，评审系统按名字匹配。", "announcement"),
    ("a3", H, "text", "@全体成员 群文件已更新《周会记录》，没参会的补看。", "announcement"),
    ("a4", T, "text", "下周三班会主题：项目落地卡点复盘，每人准备 3 分钟。", "announcement"),
    ("a5", H, "text", "提醒：本周日 24 点前交 AAR，逾期按未交处理。", "announcement"),
    ("a6", T, "text", "C8 的 demo 请打包成 zip，不要发网盘链接。", "announcement"),
    ("a7", T, "text", "这条我补一句：命名不规范的一律按未交处理，不要私下通融。", "announcement"),

    # ---- 提问 9 ----
    ("q1", "张三", "text", "C4 的 SKILL.md 触发词写几个合适？", "question"),
    ("q2", "李四", "text", "有人知道 C5 的 repo 要不要公开吗", "question"),
    ("q3", "王五", "text", "为什么我的 classifier 准确率只有 60%？", "question"),
    ("q4", "陈晨", "text", "请问 C6A 的看板用 Excel 做可以吗", "question"),
    ("q5", "林晓", "text", "这个报错怎么解决？ModuleNotFoundError: No module named 'yaml'", "question"),
    ("q6", "周舟", "text", "C8 的 proposal 有没有字数要求？", "question"),
    ("q7", "吴迪", "text", "求一个能把 Markdown 转公众号排版的工具", "question"),
    ("q8", "郑楠", "text", "微信群消息怎么导出？我不想装客户端。", "question"),
    ("q9", "孙悦", "text", "AAR 里 ΔR 要写数字还是百分比？", "question"),
    ("q10", "赵艺涵", "text", "我这边 L1 导出总是缺图片消息，有没有人遇到过", "question"),

    # ---- 回答 9（reply_to 指向上面的提问）----
    ("an1", "马睿", "text", "我写了 5 个，触发词太多反而容易误触，3 到 5 个够用。", "answer", "q1"),
    ("an2", "胡可", "text", "老师说可以公开，但里面不要有同学的真实信息。", "answer", "q2"),
    ("an3", "刘衡慧", "text", "60% 一般是测试集和训练集重了，换个独立样本再测一次。", "answer", "q3"),
    ("an4", "高远", "text", "pip install pyyaml 就行，或者干脆别用 yaml，直接读 json。", "answer", "q5"),
    ("an5", "徐宁", "text", "没有字数要求，但要包含 5 个部分，写清楚比写长重要。", "answer", "q6"),
    ("an6", "何欢", "text", "C5 那个 wechat-publisher-pro 就是干这个的，可以直接拿来用。", "answer", "q7"),
    ("an7", "罗一", "text", "wechat-cli 可以导出 JSONL，不用装客户端，但要本机登录态。", "answer", "q8"),
    ("an8", "唐棠", "text", "我写的是具体条数，比如计划 5 项实际 3 项，ΔR=2。", "answer", "q9"),
    ("an9", "赵艺涵", "text", "图片消息在媒体表里，文本表只有文字，要 join 一下。", "answer", "q10"),

    # ---- 提交 5 ----
    ("s1", "刘衡慧", "file", "刘衡慧_C8_proposal_final.md", "submission"),
    ("s2", "张三", "file", "张三_C4A_评审报告_v2.md", "submission"),
    ("s3", "李四", "file", "李四_C2_论文终稿.pdf", "submission"),
    ("s4", "王五", "file", "王五_C5A_git笔记.txt", "submission"),
    ("s5", "陈晨", "file", "陈晨_C6A_仪表盘截图.png", "submission"),

    # ---- 资源 6 ----
    ("r1", "林晓", "link", "这个 AAR 模板可以直接抄：https://example.com/tpl/aar", "resource"),
    ("r2", "周舟", "text", "群文件里那份《AAR 模板》挺好用，建议大家都用同一份。", "resource"),
    ("r3", "吴迪", "link", "推荐一个图数据库入门：https://neo4j.com/docs/getting-started/", "resource"),
    ("r4", "郑楠", "file", "知识图谱入门.pdf", "resource"),
    ("r5", "孙悦", "text", "我把上周的答疑录屏放群文件了，需要的自取。", "resource"),
    ("r6", "马睿", "text", "我整理了一份 C1 术语表，已经放群文件，需要的自取。", "resource"),

    # ---- 讨论 9 ----
    ("d1", "胡可", "text", "我觉得 C8 最难的是拿来说明，写参考容易，写取舍难。", "discussion"),
    ("d2", "高远", "text", "同意，尤其是 adopted 和 removed 那一段，不写清楚就是抄。", "discussion"),
    ("d3", "徐宁", "text", "其实规则版分类器比 LLM 稳，至少不会今天对明天错。", "discussion"),
    ("d4", "何欢", "text", "我对比了 SQLite 和 Neo4j，20 人的班 SQLite 完全够。", "discussion"),
    ("d5", "罗一", "text", "这个思路和 C4A 的评审脚本可以复用，都是先定 rubric 再打分。", "discussion"),
    ("d6", "唐棠", "text", "我昨天把 watcher 改成增量读，速度快了不少。", "discussion"),
    ("d7", "冯凯", "text", "C6 的仪表盘我看了，数据是对的，但图表颜色对比度太低。", "discussion"),
    ("d8", "刘衡慧", "text", "我把提交检测从「看文件名」改成「先认人再认挑战」，误判少了。", "discussion"),
    ("d9", T, "text", "拿来说明写成书单是最常见的问题，我看了三份都是这样。", "discussion", "d1"),

    # ---- 闲聊 7 ----
    ("s1x", "王五", "text", "今天食堂的麻辣香锅排队排到楼梯口", "social"),
    ("s2x", "陈晨", "text", "晚安各位，明天早八", "social"),
    ("s3x", "林晓", "text", "谢谢老师，辛苦了！", "social"),
    ("s4x", "周舟", "text", "哈哈哈 这个截图太真实了", "social"),
    ("s5x", "吴迪", "text", "我请个假，下午去医院", "social"),
    ("s6x", "郑楠", "text", "收到", "social"),
    ("s7x", "孙悦", "image", "[图片] 我的工位", "social"),
]

rows = []
for case in CASES:
    cid, nick, mtype, content, label = case[:5]
    reply = case[5] if len(case) > 5 else None
    rows.append({
        "msg_id": f"h_{cid}",
        "timestamp": "2026-05-15T09:00:00+08:00",
        "sender": {"wechat_id": "wxid_t01" if nick in (T, H) else "wxid_h", "nickname": nick},
        "type": mtype,
        "content": content,
        "media_ref": f"attachments/{content}" if mtype == "file" else None,
        "reply_to": f"h_{reply}" if reply else None,
        "group": "AI+X 实验班 Elite20｜2026 春季班",
        "is_teacher": nick in (T, H),
        "label": label,
    })

with open(OUT, "w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

from collections import Counter
print(OUT, len(rows), Counter(r["label"] for r in rows))
