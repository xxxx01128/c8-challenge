"""query.py —— 自然语言查询接口（老师用中文问，Agent 回结构化答案）。

支持的问题类型（都有单测 / 演示命令）：
  1. 「张三提交了哪些挑战？」
  2. 「C4 还有谁没交？」
  3. 「最近一周谁最活跃？」
  4. 「关于 GitHub 的常见问题有哪些？」
  5. 「刘衡慧的画像 / 能力情况」
  6. 「C8 的提交率是多少？」
  7. 「谁帮了谁？」（MENTORED 边）
  8. 兜底：关键词检索消息原文

设计取舍：没有上 embedding / RAG。班级群的问题类型高度集中，
先做规则路由（可解释、可测），命中不了再降级到关键词检索；
等真实提问分布出来，再把兜底那一路换成向量检索，而不是一上来就上重方案。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import graph_store
from common import load_challenges, load_group, read_json, read_jsonl


class QueryEngine:
    def __init__(self, db: str = "out/class_graph.db", subs: str = "out/submissions.json",
                 qa: str = "out/qa_pairs.json", messages: str = "out/linked.jsonl"):
        self.g = graph_store.GraphStore(db)
        self.subs = read_json(subs)
        self.qa = read_json(qa)
        self.messages = read_jsonl(messages)
        self.students = [s["name"] for s in load_group()["students"]]
        self.challenges = [c["id"] for c in load_challenges()["challenges"]]

    def close(self):
        self.g.close()

    # ---------- 路由 ----------
    def answer(self, q: str) -> dict:
        q = q.strip()
        for fn in (self._q_student_submissions, self._q_missing, self._q_activity,
                   self._q_faq, self._q_profile, self._q_rate, self._q_mentor):
            res = fn(q)
            if res:
                return res
        return self._q_search(q)

    # ---------- 各类型 ----------
    def _q_student_submissions(self, q: str):
        m = re.match(r"^(.{2,4}?)(提交了|交了|提交过|交过)(哪些|什么|哪几个|几个)?", q)
        if not m:
            return None
        name = m.group(1)
        if name not in self.students:
            return None
        subs = graph_store.student_submissions(self.g, name)
        rows = [{"挑战": s["challenge"], "状态": s["status"], "齐全度": f"{s['completeness']:.0%}",
                 "文件": s.get("files", [])} for s in subs]
        return {"type": "student_submissions", "answer": f"{name} 共提交 {len(subs)} 个挑战", "data": rows}

    def _q_missing(self, q: str):
        m = re.search(r"(C\d{1,2}[A-Z]?)", q)
        if not m or not re.search(r"(没交|未交|还没交|缺交|谁没|还有谁|缺件|不齐|缺什么)", q):
            return None
        cid = m.group(1)
        if cid not in self.challenges:
            return None
        if re.search(r"(缺件|不齐|缺什么)", q):
            rows = {}
            for s, v in self.subs["matrix"].items():
                e = v.get(cid)
                if e and e["status"] != "accepted":
                    rows[s] = e.get("missing", [])
            return {"type": "challenge_incomplete",
                    "answer": f"{cid} 已交但缺件的有 {len(rows)} 人", "data": rows}
        missing = graph_store.challenge_missing(self.g, cid)
        return {"type": "challenge_missing", "answer": f"{cid} 还有 {len(missing)} 人没交",
                "data": missing}

    def _q_activity(self, q: str):
        if not re.search(r"(活跃|话最多|发言最多|谁最积极)", q):
            return None
        days = 7
        m = re.search(r"(最近|近)(\d+)?", q)
        if m and m.group(2):
            days = int(m.group(2))
        as_of = max(x["timestamp"] for x in self.messages)
        rank = graph_store.activity(self.g, days, as_of)
        return {"type": "activity", "answer": f"最近 {days} 天发言最多的是 {rank[0]['name']}（{rank[0]['messages']} 条）" if rank else "无数据",
                "data": rank}

    def _q_faq(self, q: str):
        m = re.search(r"关于(.+?)的(常见问题|高频问题|问题|问答)", q)
        if not m:
            return None
        tag = m.group(1).strip()
        pairs = graph_store.qa_by_tag(self.g, tag)
        return {"type": "faq", "answer": f"关于「{tag}」沉淀了 {len(pairs)} 组问答",
                "data": [{"Q": p["question"], "A": p["answer"], "score": p["quality_score"]}
                         for p in pairs[:8]]}

    def _q_profile(self, q: str):
        m = re.search(r"^(.{2,4}?)的(画像|能力|强项|情况|表现)", q)
        if not m:
            return None
        name = m.group(1)
        if name not in self.students:
            return None
        p = graph_store.profile(self.g, name)
        return {"type": "profile",
                "answer": f"{name}：{p['messages']} 条消息，活跃 {p['active_days']} 天，"
                          f"提交 {len(p['submitted'])} 个挑战，回答他人 {p['answered']} 次",
                "data": p}

    def _q_rate(self, q: str):
        m = re.search(r"(C\d{1,2}[A-Z]?)", q)
        if not m or "提交率" not in q:
            return None
        cid = m.group(1)
        subs = self.subs["matrix"]
        submitted = [s for s, v in subs.items() if cid in v]
        total = len(self.subs["students"])
        return {"type": "rate",
                "answer": f"{cid} 提交率 {len(submitted)}/{total}（{len(submitted)/total:.0%}）",
                "data": {"submitted": sorted(submitted), "missing": sorted(set(self.subs["students"]) - set(submitted))}}

    def _q_mentor(self, q: str):
        if not re.search(r"(谁帮了谁|帮助关系|互助|谁教了谁|mentor)", q, re.I):
            return None
        pairs = graph_store.mentor_pairs(self.g)
        return {"type": "mentor", "answer": f"共 {len(pairs)} 组帮助关系",
                "data": pairs[:10]}

    def _q_search(self, q: str):
        kw = [w for w in re.split(r"[，,。 ?？]", q) if len(w) >= 2]
        hits = []
        for m in self.messages:
            if any(k in m["content"] for k in kw):
                hits.append({"timestamp": m["timestamp"], "sender": m["sender"]["nickname"],
                             "intent": m.get("intent"), "content": m["content"]})
        return {"type": "search", "answer": f"没匹配到固定问法，按关键词检索到 {len(hits)} 条消息",
                "data": hits[-8:]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="自然语言查询")
    ap.add_argument("question", nargs="?", default=None)
    ap.add_argument("--batch", default=None, help="批量演示问题文件（每行一个）")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    eng = QueryEngine()
    try:
        questions = []
        if args.question:
            questions = [args.question]
        if args.batch:
            questions += [l.strip() for l in Path(args.batch).read_text(encoding="utf-8").splitlines() if l.strip()]
        for q in questions:
            res = eng.answer(q)
            if args.json:
                print(json.dumps({"q": q, **res}, ensure_ascii=False, indent=2))
            else:
                print(f"\nQ: {q}\nA: {res['answer']}")
                if isinstance(res["data"], list):
                    for item in res["data"][:5]:
                        print("   -", item if isinstance(item, str) else json.dumps(item, ensure_ascii=False))
                elif res["data"]:
                    compact = {k: v for k, v in res["data"].items() if k not in ("question_tags",)}
                    print("   -", json.dumps(compact, ensure_ascii=False)[:600])
    finally:
        eng.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
