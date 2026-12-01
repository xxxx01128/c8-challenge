"""nudger.py —— 预警与催办（默认 dry-run，只生成文案，不真发消息）。

三类预警：
  1. 截止前 3 天仍未交 → 提醒（按挑战聚合，避免一个人被刷屏）
  2. 连续 48 小时零发言 → 沉默学生，建议私信关怀（不是群发催交）
  3. 某挑战提交率 < 30% → 老师层面预警，说明大概率是任务描述有问题

为什么默认不真发：QQ/微信个人号自动化有封号风险，且催交通知属于对外行为，
必须由作者本人确认后调用 wechat-cli 发送。--send 只打印实际执行方式，不代发。
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import load_challenges, now_iso, parse_ts, read_json, read_jsonl, write_json


def build_alerts(subs: dict, messages: list[dict], as_of: str, lead_days: int = 3,
                 silence_hours: int = 48) -> dict:
    cfg = {c["id"]: c for c in load_challenges()["challenges"]}
    as_of_dt = parse_ts(as_of)
    alerts = []

    # 1) 临近截止未交（含缺件）
    # 第一版把每个挑战×每个学生都报出来，一次 224 条，等于没预警。
    # 第二版：每个学生只保留最紧急的 3 个挑战，其余计入 suppressed，避免信息过载。
    deadline_raw: list[dict] = []
    for cid, c in cfg.items():
        if not c.get("due_date"):
            continue
        due = datetime.fromisoformat(c["due_date"]).replace(tzinfo=as_of_dt.tzinfo)
        left = (due - as_of_dt).days
        if -7 <= left <= lead_days:
            for s in subs["students"]:
                e = subs["matrix"].get(s, {}).get(cid)
                if e is None:
                    deadline_raw.append({"type": "deadline", "challenge": cid, "student": s,
                                         "severity": "high" if left <= 1 else "medium",
                                         "due_date": c["due_date"], "days_left": left,
                                         "detail": f"{cid} 距截止 {left} 天仍未提交"})
                elif e["status"] != "accepted":
                    deadline_raw.append({"type": "incomplete", "challenge": cid, "student": s,
                                         "severity": "medium", "due_date": c["due_date"],
                                         "days_left": left,
                                         "detail": f"{cid} 已交但缺：{'、'.join(e['missing'])}"})
    deadline_raw.sort(key=lambda a: (a["student"], a["days_left"]))
    kept: list[dict] = []
    suppressed = 0
    per_student_count: dict[str, int] = {}
    for a in deadline_raw:
        n = per_student_count.get(a["student"], 0)
        if n < 3:
            kept.append(a)
            per_student_count[a["student"]] = n + 1
        else:
            suppressed += 1
    alerts.extend(kept)

    # 2) 沉默学生
    last_seen: dict[str, datetime] = {}
    for m in messages:
        n = m["sender"]["nickname"]
        if n in subs["students"]:
            ts = parse_ts(m["timestamp"])
            if n not in last_seen or ts > last_seen[n]:
                last_seen[n] = ts
    for s in subs["students"]:
        last = last_seen.get(s)
        if last is None:
            hours = 10 ** 6
        else:
            hours = (as_of_dt - last).total_seconds() / 3600
        if hours >= silence_hours:
            alerts.append({"type": "silent", "student": s, "severity": "medium",
                           "hours_silent": round(hours, 1) if hours < 10 ** 5 else None,
                           "detail": "从未发言" if last is None else f"已 {hours:.0f} 小时未发言"})

    # 3) 挑战提交率过低
    n_students = len(subs["students"])
    for cid in subs["challenges"]:
        n = sum(1 for v in subs["matrix"].values() if cid in v)
        if n < n_students * 0.3:
            alerts.append({"type": "low_rate", "challenge": cid, "severity": "high",
                           "rate": round(n / n_students, 2), "submitted": n, "total": n_students,
                           "detail": f"{cid} 提交率 {n}/{n_students}，低于 30%，先检查任务描述是否清楚"})

    # 文案：按学生聚合，避免刷屏
    per_student: dict[str, dict] = {}
    for a in alerts:
        if a["type"] not in ("deadline", "incomplete"):
            continue
        d = per_student.setdefault(a["student"], {"missing": set(), "incomplete": set()})
        if a["type"] == "deadline":
            d["missing"].add(a["challenge"])
        else:
            d["incomplete"].add(a["challenge"])

    nudges = []
    for student, d in sorted(per_student.items()):
        parts = []
        if d["missing"]:
            parts.append(f"以下挑战还没收到你的提交：{', '.join(sorted(d['missing']))}")
        if d["incomplete"]:
            parts.append(f"{', '.join(sorted(d['incomplete']))} 的资料还缺件")
        text = f"{student} 同学，" + "；".join(parts) + "。发个最小可交版本也比我这边空着强。"
        nudges.append({"student": student, "text": text})

    return {"generated_at": now_iso(), "as_of": as_of, "lead_days": lead_days,
            "silence_hours": silence_hours,
            "counts": {t: sum(1 for a in alerts if a["type"] == t)
                       for t in ("deadline", "incomplete", "silent", "low_rate")},
            "suppressed_alerts": suppressed,
            "alerts": alerts,
            "nudges": nudges}


def render_markdown(res: dict) -> str:
    c = res["counts"]
    lines = ["# 预警清单（dry-run）", "",
             f"> 截至 {res['as_of']} ｜ 截止提醒阈值 {res['lead_days']} 天 ｜ 沉默阈值 {res['silence_hours']} 小时",
             "",
             f"- 临近截止未交：**{c['deadline']}** 条",
             f"- 已交但缺件：**{c['incomplete']}** 条",
             f"- 沉默学生：**{c['silent']}** 人",
             f"- 提交率过低挑战：**{c['low_rate']}** 个",
             f"- 已折叠的低优先级预警：{res.get('suppressed_alerts', 0)} 条（每人最多报 3 个最紧急挑战）",
             "", "## 私信文案（待人工确认后发送）", ""]
    if res["nudges"]:
        for n in res["nudges"]:
            lines.append(f"- **{n['student']}**：{n['text']}")
    else:
        lines.append("- 无。")
    lines += ["", "## 老师层面预警", ""]
    low = [a for a in res["alerts"] if a["type"] == "low_rate"]
    for a in low:
        lines.append(f"- {a['detail']}")
    if not low:
        lines.append("- 无。")
    lines += ["", "## 沉默学生", "",
              ", ".join(a["student"] for a in res["alerts"] if a["type"] == "silent") or "- 无"]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="预警与催办")
    ap.add_argument("--messages", default="out/linked.jsonl")
    ap.add_argument("--submissions", default="out/submissions.json")
    ap.add_argument("--out-dir", default="out/reports")
    ap.add_argument("--lead-days", type=int, default=3)
    ap.add_argument("--silence-hours", type=int, default=48)
    ap.add_argument("--send", action="store_true", help="显示真实发送方式（不代发）")
    args = ap.parse_args(argv)
    messages = read_jsonl(args.messages)
    subs = read_json(args.submissions)
    as_of = max(m["timestamp"] for m in messages)
    res = build_alerts(subs, messages, as_of, args.lead_days, args.silence_hours)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "nudges.json", res)
    (out / "nudges.md").write_text(render_markdown(res), encoding="utf-8")
    print(f"[nudger] 预警 {res['counts']} → {out/'nudges.md'}")
    if args.send:
        print("[nudger] 未发送。真实发送需人工执行：")
        print("          wechat-cli send --chat <群名> --text \"<上面的文案>\"")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
