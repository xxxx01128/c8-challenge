"""submission_detector.py —— 提交检测器。

输入：带 intent 的消息流（classifier 的输出）
输出：submissions.json —— 学生 × 挑战 的矩阵 + 缺失清单 + 异常提醒

检测逻辑：
  1. 只看 file 消息；文件名必须能解析出「群成员姓名 + 合法挑战 ID」（naming.parse）
  2. 同一学生对同一挑战的多条文件消息合并为一次提交（微信里补交很正常）
  3. 用 config/challenges.json 的 file_patterns 判断资料是否齐全
  4. 齐全 → accepted（资料受理）；缺件 → needs_revision，并列出缺什么
"""
from __future__ import annotations

import argparse
import fnmatch
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import naming
from common import load_challenges, load_group, now_iso, parse_ts, read_jsonl, write_json

GENERIC_FILE_HINTS = (".pdf", ".md", ".zip", ".docx", ".xlsx", ".png", ".txt", ".py", ".csv")


def _pattern_label(pattern: str) -> str:
    """把 *_C8_proposal.md 变成人能看懂的名字。"""
    p = pattern.replace("*_", "").replace("*", "")
    p = p.lstrip("_").rstrip("_.")
    return p or pattern


def detect(messages: list[dict], as_of: str | None = None) -> dict:
    group = load_group()
    cfg = {c["id"]: c for c in load_challenges()["challenges"]}
    students = [s["name"] for s in group["students"]]

    matrix: dict[str, dict[str, dict]] = {s: {} for s in students}
    alerts: list[dict] = []

    for msg in messages:
        if msg["type"] != "file":
            continue
        fname = naming.basename(msg["content"] or msg.get("media_ref") or "")
        parsed = naming.parse(fname)
        if not parsed["ok"]:
            # 像提交、但命名不规范 → 提醒老师，不进矩阵
            if any(fname.lower().endswith(h) for h in GENERIC_FILE_HINTS) and parsed.get("student"):
                alerts.append({
                    "type": "naming",
                    "student": parsed["student"],
                    "msg_id": msg["msg_id"],
                    "detail": f"{fname}：{parsed['reason']}，按规则不算提交",
                })
            continue

        sid, cid = parsed["student"], parsed["challenge"]
        entry = matrix.setdefault(sid, {}).setdefault(cid, {
            "student": sid, "challenge": cid, "files": [],
            "timestamp": msg["timestamp"], "status": "received",
        })
        entry["files"].append({"name": fname, "path": msg.get("media_ref"),
                               "declared_at": msg["timestamp"], "msg_id": msg["msg_id"]})
        entry["timestamp"] = min(entry["timestamp"], msg["timestamp"])

    missing_list = []
    by_challenge: dict[str, dict] = {}
    for cid, c in cfg.items():
        by_challenge[cid] = {"due_date": c.get("due_date"), "submitted": 0, "complete": 0}

    for sid, chs in matrix.items():
        for cid, entry in chs.items():
            c = cfg.get(cid, {})
            patterns = c.get("file_patterns", [])
            names = [f["name"] for f in entry["files"]]
            missing = [ _pattern_label(p) for p in patterns
                        if not any(fnmatch.fnmatch(n, p) for n in names) ]
            total = len(patterns) or 1
            entry["missing"] = missing
            entry["completeness"] = round((total - len(missing)) / total, 2)
            entry["status"] = "accepted" if not missing else "needs_revision"
            entry["required"] = [_pattern_label(p) for p in patterns]
            by_challenge.setdefault(cid, {"submitted": 0, "complete": 0})["submitted"] += 1
            if not missing:
                by_challenge[cid]["complete"] += 1
            if missing:
                missing_list.append({"student": sid, "challenge": cid, "missing": missing,
                                     "due_date": c.get("due_date")})

    submitted_pairs = sum(len(v) for v in matrix.values())
    total_possible = len(students) * len(cfg)
    result = {
        "generated_at": now_iso(),
        "as_of": as_of or now_iso(),
        "group": group["group"]["name"],
        "students": students,
        "challenges": list(cfg.keys()),
        "matrix": {k: v for k, v in matrix.items() if v},
        "missing": missing_list,
        "alerts": alerts,
        "stats": {
            "pairs_submitted": submitted_pairs,
            "pairs_possible": total_possible,
            "coverage": round(submitted_pairs / total_possible, 3),
            "students_active": sum(1 for v in matrix.values() if v),
            "by_challenge": {k: v for k, v in by_challenge.items() if v["submitted"]},
        },
    }
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="提交检测器")
    ap.add_argument("--input", default="out/linked.jsonl")
    ap.add_argument("--output", default="out/submissions.json")
    ap.add_argument("--as-of", default=None)
    args = ap.parse_args(argv)
    messages = read_jsonl(args.input)
    as_of = args.as_of or (max(m["timestamp"] for m in messages) if messages else None)
    result = detect(messages, as_of)
    write_json(args.output, result)
    st = result["stats"]
    print(f"[detector] 提交对 {st['pairs_submitted']} / 可能 {st['pairs_possible']}（覆盖 {st['coverage']:.0%}）")
    print(f"[detector] 有提交的学生 {st['students_active']} 人；缺件记录 {len(result['missing'])} 条；命名异常 {len(result['alerts'])} 条")
    print(f"[detector] → {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
