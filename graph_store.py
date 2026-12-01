"""graph_store.py —— Property Graph 存储（SQLite 单文件，零依赖）。

为什么用 SQLite 而不是 Neo4j：20 人 × 8 挑战的图只有几千个节点，
装 Neo4j 的运维成本远大于收益。接口按 property graph 抽象（add_node/add_edge/neighbors），
以后要换 Neo4j 只替换这一层（见 docs/architecture.md 的「存储可替换」）。
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import load_challenges, load_group, now_iso, parse_ts, read_json, read_jsonl, write_json

DDL = """
CREATE TABLE IF NOT EXISTS nodes (id TEXT PRIMARY KEY, type TEXT, props TEXT);
CREATE TABLE IF NOT EXISTS edges (id INTEGER PRIMARY KEY AUTOINCREMENT, src TEXT, dst TEXT, type TEXT, props TEXT);
CREATE INDEX IF NOT EXISTS idx_edges_src ON edges(src);
CREATE INDEX IF NOT EXISTS idx_edges_dst ON edges(dst);
CREATE INDEX IF NOT EXISTS idx_nodes_type ON nodes(type);
"""


class GraphStore:
    def __init__(self, path: str = "out/class_graph.db", reset: bool = False):
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        if reset and Path(path).exists():
            Path(path).unlink()
        self.conn = sqlite3.connect(path)
        self.conn.executescript(DDL)

    # ---- CRUD ----
    def add_node(self, node_id: str, ntype: str, props: dict | None = None) -> None:
        self.conn.execute(
            "INSERT INTO nodes(id,type,props) VALUES(?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET props=excluded.props, type=excluded.type",
            (node_id, ntype, json.dumps(props or {}, ensure_ascii=False)),
        )

    def add_edge(self, src: str, dst: str, etype: str, props: dict | None = None) -> None:
        self.conn.execute("INSERT INTO edges(src,dst,type,props) VALUES(?,?,?,?)",
                          (src, dst, etype, json.dumps(props or {}, ensure_ascii=False)))

    def get_node(self, node_id: str) -> dict | None:
        row = self.conn.execute("SELECT id,type,props FROM nodes WHERE id=?", (node_id,)).fetchone()
        if not row:
            return None
        return {"id": row[0], "type": row[1], "props": json.loads(row[2])}

    def neighbors(self, node_id: str, etype: str | None = None) -> list[dict]:
        sql = "SELECT src,dst,type,props FROM edges WHERE src=? OR dst=?"
        rows = self.conn.execute(sql, (node_id, node_id)).fetchall()
        out = []
        for src, dst, t, props in rows:
            if etype and t != etype:
                continue
            other = dst if src == node_id else src
            out.append({"edge": t, "other": other, "props": json.loads(props)})
        return out

    def nodes_of(self, ntype: str) -> list[dict]:
        rows = self.conn.execute("SELECT id,type,props FROM nodes WHERE type=?", (ntype,)).fetchall()
        return [{"id": r[0], "type": r[1], "props": json.loads(r[2])} for r in rows]

    def commit(self):
        self.conn.commit()

    def close(self):
        self.conn.commit()
        self.conn.close()

    def stats(self) -> dict:
        n = self.conn.execute("SELECT type, COUNT(*) FROM nodes GROUP BY type").fetchall()
        e = self.conn.execute("SELECT type, COUNT(*) FROM edges GROUP BY type").fetchall()
        return {"nodes": dict(n), "edges": dict(e)}


def build(messages: list[dict], submissions: dict, qa: dict, path: str = "out/class_graph.db") -> GraphStore:
    g = GraphStore(path, reset=True)
    group = load_group()
    cfg = {c["id"]: c for c in load_challenges()["challenges"]}

    for s in group["students"]:
        g.add_node(f"student:{s['name']}", "Student",
                   {"name": s["name"], "wechat_id": s["wechat_id"], "major": s["major"],
                    "enrollment_date": s["enrollment_date"]})
    for c in cfg.values():
        g.add_node(f"challenge:{c['id']}", "Challenge",
                   {"id": c["id"], "name_cn": c["name_cn"], "name_en": c["name_en"],
                    "due_date": c["due_date"], "level": c["level"]})

    # 消息节点 + SENT / ABOUT 边
    for m in messages:
        nick = m["sender"]["nickname"]
        g.add_node(f"message:{m['msg_id']}", "Message",
                   {"timestamp": m["timestamp"], "type": m["type"], "intent": m.get("intent"),
                    "content": m["content"][:120], "sender": nick})
        if nick in {s["name"] for s in group["students"]}:
            g.add_edge(f"student:{nick}", f"message:{m['msg_id']}", "SENT")
        if m.get("challenge_ref"):
            g.add_edge(f"message:{m['msg_id']}", f"challenge:{m['challenge_ref']}", "TAGGED_WITH")

    # 提交：Student → Submission → Challenge
    for sid, chs in submissions["matrix"].items():
        for cid, entry in chs.items():
            sub_id = f"submission:{sid}:{cid}"
            g.add_node(sub_id, "Submission", {
                "student": sid, "challenge": cid, "status": entry["status"],
                "completeness": entry["completeness"], "files": [f["name"] for f in entry["files"]],
                "timestamp": entry["timestamp"], "missing": entry.get("missing", []),
            })
            g.add_edge(f"student:{sid}", sub_id, "SUBMITTED")
            g.add_edge(sub_id, f"challenge:{cid}", "OF")

    # 问答：QA 节点 + ASKED / ANSWERED / MENTORED
    for i, p in enumerate(qa["pairs"]):
        qa_id = f"qa:{p['q_msg_id']}:{p['a_msg_id']}"
        g.add_node(qa_id, "QAPair", {"question": p["question"], "answer": p["answer"],
                                     "topic_tags": p["topic_tags"], "quality_score": p["quality_score"],
                                     "challenge_ref": p.get("challenge_ref")})
        g.add_edge(f"student:{p['asker']}", qa_id, "ASKED")
        if p["answerer"] in {s["name"] for s in group["students"]}:
            g.add_edge(f"student:{p['answerer']}", qa_id, "ANSWERED")
            g.add_edge(f"student:{p['answerer']}", f"student:{p['asker']}", "MENTORED",
                       {"count": 1, "qa_id": qa_id})

    g.commit()
    return g


# ---------------- 查询（供 query.py 调用） ----------------

def student_submissions(g: GraphStore, name: str) -> list[dict]:
    out = []
    for e in g.neighbors(f"student:{name}", "SUBMITTED"):
        node = g.get_node(e["other"])
        if node:
            out.append(node["props"] | {"id": node["id"]})
    return sorted(out, key=lambda d: d["challenge"])


def challenge_submitters(g: GraphStore, cid: str) -> list[str]:
    out = []
    for n in g.neighbors(f"challenge:{cid}", "OF"):
        sub = g.get_node(n["other"])
        if sub:
            out.append(sub["props"]["student"])
    return sorted(out)


def challenge_missing(g: GraphStore, cid: str) -> list[str]:
    students = [s["props"]["name"] for s in g.nodes_of("Student")]
    return sorted(set(students) - set(challenge_submitters(g, cid)))


def activity(g: GraphStore, days: int, as_of: str) -> list[dict]:
    cutoff = parse_ts(as_of)
    from datetime import timedelta
    start = cutoff - timedelta(days=days)
    counts: dict[str, int] = {}
    for n in g.nodes_of("Message"):
        p = n["props"]
        if p.get("sender") and parse_ts(p["timestamp"]) >= start and parse_ts(p["timestamp"]) <= cutoff:
            counts[p["sender"]] = counts.get(p["sender"], 0) + 1
    return sorted(({"name": k, "messages": v} for k, v in counts.items()),
                  key=lambda d: -d["messages"])


def qa_by_tag(g: GraphStore, tag: str) -> list[dict]:
    tag_l = tag.lower()
    res = []
    for n in g.nodes_of("QAPair"):
        p = n["props"]
        hay = (p.get("question", "") + " " + p.get("answer", "") + " " + " ".join(p.get("topic_tags", []))).lower()
        if tag_l in hay:
            res.append(p)
    return sorted(res, key=lambda p: -p.get("quality_score", 0))


def profile(g: GraphStore, name: str) -> dict:
    node = g.get_node(f"student:{name}")
    if not node:
        return {}
    msgs = [n["props"] for n in g.nodes_of("Message") if n["props"].get("sender") == name]
    days = sorted({m["timestamp"][:10] for m in msgs})
    subs = student_submissions(g, name)
    submitted = sorted({s["challenge"] for s in subs})
    missing = sorted({s["challenge"] for s in subs if s.get("status") == "needs_revision"})
    asked = [x for x in g.neighbors(f"student:{name}", "ASKED")]
    answered = [x for x in g.neighbors(f"student:{name}", "ANSWERED")]
    helped = [x for x in g.neighbors(f"student:{name}", "MENTORED")]
    tags: dict[str, int] = {}
    for m in msgs:
        if m.get("intent") == "question" and m.get("challenge_ref"):
            tags[m["challenge_ref"]] = tags.get(m["challenge_ref"], 0) + 1
    return {
        "name": name, "wechat_id": node["props"].get("wechat_id"),
        "major": node["props"].get("major"),
        "messages": len(msgs), "active_days": len(days),
        "first_seen": days[0] if days else None, "last_seen": days[-1] if days else None,
        "submitted": submitted, "needs_revision": missing,
        "asked": len(asked), "answered": len(answered),
        "helped_others": len(helped),
        "question_tags": tags,
    }


def submission_rates(g: GraphStore) -> dict:
    out = {}
    for c in g.nodes_of("Challenge"):
        cid = c["props"]["id"]
        out[cid] = len(challenge_submitters(g, cid))
    return out


def mentor_pairs(g: GraphStore) -> list[dict]:
    agg: dict[tuple[str, str], int] = {}
    for n in g.nodes_of("Student"):
        for e in g.neighbors(n["id"], "MENTORED"):
            src = n["id"].split(":", 1)[1]
            dst = e["other"].split(":", 1)[1]
            if src == dst:
                continue
            agg[(src, dst)] = agg.get((src, dst), 0) + e["props"].get("count", 1)
    return sorted(({"from": k[0], "to": k[1], "count": v} for k, v in agg.items()),
                  key=lambda d: -d["count"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="构建/查看班级属性图")
    ap.add_argument("--messages", default="out/linked.jsonl")
    ap.add_argument("--submissions", default="out/submissions.json")
    ap.add_argument("--qa", default="out/qa_pairs.json")
    ap.add_argument("--db", default="out/class_graph.db")
    ap.add_argument("--dump", default="out/graph_summary.json")
    args = ap.parse_args(argv)
    g = build(read_jsonl(args.messages), read_json(args.submissions), read_json(args.qa), args.db)
    stats = g.stats()
    summary = {"generated_at": now_iso(), "db": args.db, "stats": stats,
               "submission_rates": submission_rates(g), "mentors": mentor_pairs(g)[:10]}
    write_json(args.dump, summary)
    print(f"[graph] 节点 {sum(stats['nodes'].values())} / 边 {sum(stats['edges'].values())} → {args.db}")
    print(f"[graph] 类型：{stats['nodes']}")
    g.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
