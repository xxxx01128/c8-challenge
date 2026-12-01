"""qa_extractor.py —— 把聊天里的「提问 → 回答」沉淀成课程 FAQ。

配对规则（从可靠到宽松）：
  1. 回答消息的 reply_to 正好指向一条 question 消息 → 直接配对
  2. 一条 question 之后的 45 分钟内，第一条由别人发出、且带回答特征的消息 → 弱配对
  3. 配不上的提问单独进 unanswered 列表，交给老师（这比编一个假答案有用）

quality_score 是「这条问答值不值得进 FAQ」的粗筛，不参与对错判断：
  长度、是否给出具体工具/链接、是否只是「同问/我也不知道」。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import load_challenges, normalize, parse_ts, read_jsonl, write_json, write_jsonl

WEAK_ANSWER = ["同问", "我也不知道", "不清楚", "不知道", "有人知道吗"]

TOPIC_KEYWORDS = {
    "环境配置": ["安装", "pip", "报错", "版本", "环境", "module"],
    "命名规范": ["命名", "文件名", "格式", "提交"],
    "GitHub": ["git", "github", "commit", "分支", "repo", "仓库"],
    "评测标准": ["rubric", "评分", "验收", "标准", "分"],
    "数据导出": ["导出", "数据库", "sqlcipher", "wechat-cli", "消息"],
    "文档写作": ["proposal", "拿来说明", "aAR".lower(), "文档", "模板"],
}


def score(q: str, a: str) -> float:
    s = 0.3
    if len(a) >= 15:
        s += 0.1
    if len(a) >= 25:
        s += 0.1
    if len(a) >= 35:
        s += 0.05
    if re.search(r"https?://|`|pip |python |sqlite|^\d|\d{2}", a):
        s += 0.15
    if any(w in normalize(a) for w in WEAK_ANSWER):
        s -= 0.35
    if "?" in q or "？" in q:
        s += 0.05
    return round(min(1.0, max(0.0, s)), 2)


def tags_for(text: str) -> list[str]:
    text_l = text.lower()
    tags = [t for t, kws in TOPIC_KEYWORDS.items() if any(k in text_l for k in kws)]
    for c in load_challenges()["challenges"]:
        if c["id"].lower() in text_l:
            tags.append(c["id"])
    return tags[:4]


def run(messages: list[dict], window_minutes: int = 45) -> dict:
    by_id = {m["msg_id"]: m for m in messages}
    answers_by_parent: dict[str, list[dict]] = {}
    for m in messages:
        if m.get("reply_to"):
            answers_by_parent.setdefault(m["reply_to"], []).append(m)

    pairs, unanswered = [], []
    for q in messages:
        if q.get("intent") != "question":
            continue
        cand = answers_by_parent.get(q["msg_id"], [])
        chosen = None
        link = None
        for a in cand:
            if a["sender"]["nickname"] != q["sender"]["nickname"] and a["type"] == "text":
                chosen, link = a, "reply_to"
                break
        if chosen is None:
            qts = parse_ts(q["timestamp"])
            for m in messages:
                if m["msg_id"] == q["msg_id"] or m["type"] != "text":
                    continue
                if m["sender"]["nickname"] == q["sender"]["nickname"]:
                    continue
                delta = (parse_ts(m["timestamp"]) - qts).total_seconds() / 60
                if 0 < delta <= window_minutes and m.get("intent") in ("answer", "discussion"):
                    chosen, link = m, "time_window"
                    break
        if chosen is None:
            unanswered.append({"msg_id": q["msg_id"], "question": q["content"],
                               "asker": q["sender"]["nickname"], "timestamp": q["timestamp"]})
            continue
        pairs.append({
            "question": q["content"],
            "answer": chosen["content"],
            "asker": q["sender"]["nickname"],
            "answerer": chosen["sender"]["nickname"],
            "topic_tags": tags_for(q["content"] + " " + chosen["content"]),
            "quality_score": score(q["content"], chosen["content"]),
            "link": link,
            "challenge_ref": q.get("challenge_ref") or chosen.get("challenge_ref"),
            "asked_at": q["timestamp"],
            "answered_at": chosen["timestamp"],
            "q_msg_id": q["msg_id"],
            "a_msg_id": chosen["msg_id"],
        })

    pairs.sort(key=lambda p: (-p["quality_score"], p["asked_at"]))
    return {
        "total": len(pairs),
        "high_quality": sum(1 for p in pairs if p["quality_score"] >= 0.6),
        "by_tag": {t: sum(1 for p in pairs if t in p["topic_tags"])
                   for t in sorted({t for p in pairs for t in p["topic_tags"]})},
        "pairs": pairs,
        "unanswered": unanswered,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Q&A 抽取")
    ap.add_argument("--input", default="out/linked.jsonl")
    ap.add_argument("--output", default="out/qa_pairs.json")
    ap.add_argument("--window", type=int, default=45)
    args = ap.parse_args(argv)
    res = run(read_jsonl(args.input), args.window)
    res["generated_at"] = __import__("common").now_iso()
    write_json(args.output, res)
    print(f"[qa] 抽出 {res['total']} 组问答（高质量 {res['high_quality']}），未答提问 {len(res['unanswered'])} 条 → {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
