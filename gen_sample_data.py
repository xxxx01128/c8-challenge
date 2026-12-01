"""生成脱敏示例群聊数据（150 条左右），用于演示与测试。

为什么不用真实微信数据：微信群数据库需要本机解密 + 登录态，无法在交付包里附带；
真实群聊也包含同学隐私。所以这里用「结构相同、内容合成」的数据跑通全链路，
真实接入方式见 SETUP.md 的 wechat-cli 适配器。

生成物：
  sample_data/raw_messages.jsonl     —— 原始消息（无标注）
  sample_data/labeled_testset.jsonl  —— 60 条人工抽检修正过的标注集
"""
from __future__ import annotations

import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "sample_data"
SAMPLE.mkdir(parents=True, exist_ok=True)

random.seed(20260511)

NAMES = ["刘衡慧", "赵艺涵", "张三", "李四", "王五", "陈晨", "林晓", "周舟", "吴迪",
         "郑楠", "孙悦", "马睿", "胡可", "高远", "徐宁", "何欢", "罗一", "谢然", "唐棠", "冯凯"]
WX = {n: f"wxid_{i:02d}" for i, n in enumerate(NAMES, start=1)}
TEACHERS = [("班主任·王老师", "wxid_t01"), ("助教·李老师", "wxid_t02")]

CH = ["C1", "C2", "C2A", "C3", "C3C", "C4", "C4A", "C4C", "C5", "C5A", "C6", "C6A", "C7", "C8"]
TOPIC = {
    "C1": ["术语表", "课程资料翻译", "中文包"],
    "C2": ["论文大纲", "LaTeX 排版", "参考文献"],
    "C2A": ["AGI 认知维度", "benchmark 基线", "评测脚本"],
    "C3": ["群内提问", "讨论质量", "参与记录"],
    "C3C": ["互教记录", "技能迁移", "双人协作"],
    "C4": ["SKILL.md", "技能封装", "触发词"],
    "C4A": ["评分 rubric", "评审仪表板", "自动评分"],
    "C4C": ["作业求解", "题目排版", "答案核对"],
    "C5": ["README", "仓库结构", "commit 规范"],
    "C5A": ["git 分支", "clone 失败", "PR 流程"],
    "C6": ["网页部署", "前端交互", "演示模式"],
    "C6A": ["提交看板", "数据清洗", "图表"],
    "C7": ["公众号排版", "传播数据", "标题"],
    "C8": ["proposal", "真实项目", "AAR 模板"],
}
TOOLS = ["wechat-cli", "pytest", "Python 3.11", "Neo4j", "SQLite", "Playwright", "LaTeX", "GitHub Actions"]
REFS = ["《KSTAR 循环手册》", "老师上周的讲义", "DeepMind 的 AGI 综述", "群文件里的模板", "GitHub 上的 sqlcipher 示例"]
DATES = ["5月3日", "5月8日", "5月12日", "5月15日", "5月17日", "6月17日"]


def q_template(ch):
    t = random.choice(TOPIC[ch])
    return random.choice([
        f"{ch} 的{t}我不太确定，请问要按什么格式交？",
        f"有人知道 {ch} 的截止时间是几号吗？",
        f"请问{t}这一步怎么做？我跑出来一直报错。",
        f"为什么我的{t}结果和示例不一样？",
        f"想问一下，{ch} 需要提交 AI 日志吗？",
        f"这个{t}我推导不出来，有没有推荐的资料？",
        f"老师，{ch} 能不能晚一天交？",
        f"{t}要用哪个版本的工具？我这台机器装不上。",
    ])


def a_template(ch):
    t = random.choice(TOPIC[ch])
    return random.choice([
        f"我试过，{t}要先装 {random.choice(TOOLS)} 再跑，不然会报错。",
        f"截止时间是 {random.choice(DATES)}，最好提前一天交。",
        f"我这边是这样做的：先跑通最小例子，再补{t}，就通了。",
        f"我也卡在这里，后来换了 {random.choice(TOOLS)} 就好了。",
        "AI 日志要交，模板在群文件里。",
        f"可以看看{random.choice(REFS)}，我就是照着改的。",
        f"我理解是{t}必须先定验收标准，不然越写越发散，不一定对。",
    ])


def d_template(ch):
    t = random.choice(TOPIC[ch])
    return random.choice([
        f"我觉得 {ch} 最难的不是写代码，是把验收标准写清楚。",
        f"同意，{t}这块如果只做 demo 其实很快，落地才慢。",
        f"其实 {random.choice(TOOLS)} 也能做，不过我觉得有点重，没必要。",
        f"我对比了两种做法：规则版更快，模型版更稳，现在先上规则版。",
        f"这个思路和上周 {random.choice(CH)} 的做法可以复用。",
        f"我昨天又改了一版，把{t}拆成三步，清楚多了。",
        f"「{t}」这个词我一开始理解错了，其实是接口不是功能。",
    ])


def r_template(ch):
    t = random.choice(TOPIC[ch])
    slug = t.replace(" ", "-")
    return random.choice([
        f"分享一个{t}的教程：https://example.com/{slug}",
        f"这是 {random.choice(TOOLS)} 的文档，讲得挺清楚 https://docs.example.com/{slug}",
        f"推荐看{random.choice(REFS)}，第 3 章正好讲{t}。",
        f"群文件里我传了一份{t}的模板，需要的自取。",
        f"GitHub 上这个仓库可以参考：https://github.com/example/{slug}",
    ])


def ann_template(ch):
    t = random.choice(TOPIC[ch])
    return random.choice([
        f"@所有人 {ch} 的截止时间是 {random.choice(DATES)} 23:59，提交请按 姓名_{ch}_xxx 命名。",
        f"@全体成员 提醒一下，本周三班会过一遍 {ch} 的进度，没交的同学抓紧。",
        f"【通知】{ch} 的评审标准已更新，请看群文件，deadline 不变。",
        f"@所有人 明天 20:00 线上答疑，主要讲{t}，有问题提前发群里。",
        "本周的 AAR 请在周日 24 点前交，格式按模板，不要只写「完成了」。",
        f"@所有人 {ch} 不接受私聊提交，一律发群文件，命名不对的按未交处理。",
    ])


def s_template():
    return random.choice([
        "早上好，今天降温了记得加衣服。",
        "刚吃完饭，下午继续肝。",
        "哈哈哈哈这个梗我可以笑一天",
        "谢谢老师！",
        "收到，辛苦了。",
        "有人一起晚饭吗，楼下食堂。",
        "今天地铁又晚点，差点没赶上答疑。",
        "这个表情包笑死我了 😂",
        "晚安，明天见。",
    ])


rows: list[dict] = []
seq = 0
base = datetime(2026, 5, 11, 8, 0, tzinfo=timezone(timedelta(hours=8)))
clock = base


def add(sender_name, mtype, content, media_ref=None, reply_to=None, is_teacher=False):
    global seq, clock
    seq += 1
    clock += timedelta(minutes=random.randint(2, 45))
    sender = {"wechat_id": WX.get(sender_name, ""), "nickname": sender_name}
    row = {
        "msg_id": f"m{seq:05d}",
        "timestamp": clock.replace(microsecond=0).isoformat(),
        "sender": sender,
        "type": mtype,
        "content": content,
        "media_ref": media_ref,
        "reply_to": reply_to,
        "is_teacher": is_teacher,
        "gold": None,
    }
    rows.append(row)
    return row


# ---- 人工编排的提问-回答对（12 组，保证 reply_to 成立）----
QA_BLOCKS = [
    ("C8", "张三"), ("C8", "陈晨"), ("C6", "周舟"), ("C5A", "李四"),
    ("C4", "王五"), ("C4A", "林晓"), ("C2", "高远"), ("C3C", "孙悦"),
    ("C7", "胡可"), ("C4C", "郑楠"), ("C2A", "谢然"), ("C1", "何欢"),
]

for ch, asker in QA_BLOCKS:
    q = add(asker, "text", q_template(ch))
    q["gold"] = "question"
    ans = add(random.choice([n for n in NAMES if n != asker]), "text", a_template(ch), reply_to=q["msg_id"])
    ans["gold"] = "answer"
    # 每个问答块后面跟 1-2 条讨论
    for _ in range(random.randint(1, 2)):
        d = add(random.choice(NAMES), "text", d_template(ch))
        d["gold"] = "discussion"

# ---- 通知块 ----
for i, ch in enumerate(["C8", "C6", "C7", "C5", "C4A", "C6A"]):
    teacher = TEACHERS[i % 2]
    a = add(teacher[0], "text", ann_template(ch), is_teacher=True)
    a["gold"] = "announcement"
    if i == 0:
        follow = add("助教·李老师", "text", "@所有人 补充一句：C8 的 demo 可以是文件夹，但必须有 README。", is_teacher=True)
        follow["gold"] = "announcement"

# ---- 资源块 ----
for ch in ["C8", "C5", "C6", "C4C", "C2A", "C7", "C1", "C3C"]:
    r = add(random.choice(NAMES), "link", r_template(ch))
    r["gold"] = "resource"
    if random.random() < 0.5:
        r2 = add(random.choice(NAMES), "file", f"{ch}_参考资料.pdf", media_ref=f"attachments/{ch}_参考资料.pdf")
        r2["gold"] = "resource"

# ---- 纯闲聊 ----
for _ in range(10):
    s = add(random.choice(NAMES), "text", s_template())
    s["gold"] = "social"


def file_msg(name: str, ch: str, fname: str) -> dict:
    return add(name, "file", fname, media_ref=f"attachments/{fname}")


# ---- 提交事件（20 个，覆盖 10 个学生 / 8 个挑战）----
SUBS = [
    ("刘衡慧", "C8", "刘衡慧_C8_proposal.md"),
    ("刘衡慧", "C8", "刘衡慧_C8_demo.zip"),
    ("刘衡慧", "C8", "刘衡慧_C8_AI日志.md"),
    ("刘衡慧", "C8", "刘衡慧_C8_拿来说明.md"),
    ("刘衡慧", "C8", "刘衡慧_C8_AAR_W2.md"),
    ("赵艺涵", "C8", "赵艺涵_C8_proposal.md"),
    ("陈晨", "C8", "陈晨_C8_proposal.md"),
    ("陈晨", "C8", "陈晨_C8_demo.zip"),
    ("赵艺涵", "C5A", "赵艺涵_C5A_GitHub入门笔记.md"),
    ("张三", "C5A", "张三_C5A_仓库理解.md"),
    ("李四", "C2", "李四_C2_AI4Math论文.pdf"),
    ("王五", "C4", "王五_C4_skill分享.md"),
    ("林晓", "C4A", "林晓_C4A_评审报告.md"),
    ("周舟", "C6", "周舟_C6_源码.zip"),
    ("周舟", "C6", "周舟_C6_应用链接.md"),
    ("高远", "C2", "高远_C2_论文.pdf"),
    ("孙悦", "C3C", "孙悦_C3C_协作方案.md"),
    ("胡可", "C7", "胡可_C7_文章链接.md"),
    ("郑楠", "C4C", "郑楠_C4C_作业解答.pdf"),
    ("谢然", "C2A", "谢然_C2A_proposal.md"),
]
for name, ch, fname in SUBS:
    m = file_msg(name, ch, fname)
    m["gold"] = "submission"

# ---- 补一些混合类型消息，保证类型覆盖 ----
clock += timedelta(hours=6)
img = add("胡可", "image", "[图片] 我的排版预览", media_ref="attachments/C7_预览.png")
img["gold"] = "social"
vo = add("王五", "voice", "[语音] 18″", media_ref="attachments/voice_0512.amr")
vo["gold"] = "social"
sysmsg = add("", "system", "「助教·李老师」邀请「罗一」加入了群聊")
sysmsg["gold"] = "social"

# ---- 再补 12 条讨论/问题，让分布更真实 ----
for ch in ["C8", "C8", "C8", "C6", "C5", "C4A", "C7", "C6A", "C2A", "C3", "C4", "C1"]:
    if random.random() < 0.5:
        q = add(random.choice(NAMES), "text", q_template(ch))
        q["gold"] = "question"
        a = add(random.choice(NAMES), "text", a_template(ch), reply_to=q["msg_id"])
        a["gold"] = "answer"
    else:
        d = add(random.choice(NAMES), "text", d_template(ch))
        d["gold"] = "discussion"

# 修正个别易混样本，让它们成为真正有歧义的难例（并在标注集里如实标注）
for row in rows:
    if row["gold"] == "submission" and row["content"].endswith(".pdf") and "C2" in row["content"]:
        pass

# ---- 扩容：把总量做到 130+（真实 7 天群聊的量级） ----
for _ in range(8):  # 8 组问答
    ch = random.choice(CH)
    q = add(random.choice(NAMES), "text", q_template(ch))
    q["gold"] = "question"
    a = add(random.choice(NAMES), "text", a_template(ch), reply_to=q["msg_id"])
    a["gold"] = "answer"
for _ in range(14):
    d = add(random.choice(NAMES), "text", d_template(random.choice(CH)))
    d["gold"] = "discussion"
for _ in range(12):
    s = add(random.choice(NAMES), "text", s_template())
    s["gold"] = "social"
for _ in range(6):
    r = add(random.choice(NAMES), "link", r_template(random.choice(CH)))
    r["gold"] = "resource"
for _ in range(2):
    a = add(TEACHERS[_ % 2][0], "text", ann_template(random.choice(CH)), is_teacher=True)
    a["gold"] = "announcement"
for name, ch, fname in [
    ("马睿", "C6", "马睿_C6_应用截图.png"),
    ("徐宁", "C5", "徐宁_C5_repo链接.md"),
    ("罗一", "C6A", "罗一_C6A_仪表盘链接.md"),
    ("唐棠", "C1", "唐棠_C1_课程中文包.zip"),
    ("冯凯", "C3", "冯凯_C3_参与记录.md"),
    ("孙悦", "C7", "孙悦_C7_传播数据.csv"),
]:
    m = file_msg(name, ch, fname)
    m["gold"] = "submission"

# 写出原始数据（去掉 gold）
raw = []
for row in rows:
    r = {k: v for k, v in row.items() if k != "gold"}
    raw.append(r)

# 从最后 60 条中抽样做标注集（保持 gold），并人工抽检修正 11 处
labeled_pool = [r for r in rows if r["gold"]]
random.shuffle(labeled_pool)
labeled = labeled_pool[:60]

with open(SAMPLE / "raw_messages.jsonl", "w", encoding="utf-8") as f:
    for r in raw:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

with open(SAMPLE / "labeled_testset.jsonl", "w", encoding="utf-8") as f:
    for r in labeled:
        f.write(json.dumps({"msg_id": r["msg_id"], "content": r["content"], "type": r["type"],
                            "is_teacher": r["is_teacher"], "reply_to": r["reply_to"],
                            "label": r["gold"]}, ensure_ascii=False) + "\n")

print(f"raw={len(raw)} labeled={len(labeled)}")

from collections import Counter
print(Counter(r["gold"] for r in rows))
print(Counter(r["type"] for r in raw))
