"""watcher.py —— 群监控代理：只处理 checkpoint 之后的新消息。

真实场景是每小时跑一次（cron / 计划任务），如果每次都全量重算，
20 人班没问题，但一个学期下来消息量会到几万条，全量重算会越来越慢。
所以这里维护 last_ts + 已处理 msg_id 集合，新消息才走分类；派生结果（提交矩阵、
问答、图）重新聚合——20 人规模下聚合是毫秒级，没必要做增量聚合的复杂度。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import classifier
import graph_store
import qa_extractor
import submission_detector
from common import load_group, now_iso, parse_ts, read_json, read_jsonl, teacher_ids, write_json, write_jsonl
from wechat_bridge import build, load_from_jsonl


STATE = Path("out/watcher_state.json")


def load_state() -> dict:
    if STATE.exists():
        return read_json(STATE)
    return {"last_ts": None, "runs": 0, "seen_ids": []}


def save_state(state: dict) -> None:
    write_json(STATE, state)


def process_once(raw_path: str = "sample_data/raw_messages.jsonl", rules_llm: bool = False) -> dict:
    state = load_state()
    group = load_group()
    rows = load_from_jsonl(raw_path)
    messages_all = build(rows, group["group"]["name"], teacher_ids())

    seen = set(state.get("seen_ids", []))
    new = [m for m in messages_all if m["msg_id"] not in seen] if seen else messages_all

    # 累积消息文件
    prev = read_jsonl("out/messages.jsonl") if Path("out/messages.jsonl").exists() else []
    prev_ids = {m["msg_id"] for m in prev}
    all_msgs = prev + [m for m in new if m["msg_id"] not in prev_ids]
    all_msgs.sort(key=lambda m: m["timestamp"])
    write_jsonl("out/messages.jsonl", all_msgs)

    # 分类：新消息用已有标签做上下文，旧的不重算
    prev_classified = read_jsonl("out/classified.jsonl") if Path("out/classified.jsonl").exists() else []
    labels = {m["msg_id"]: m["intent"] for m in prev_classified}
    by_id = {m["msg_id"]: m for m in all_msgs}
    fresh = [m for m in all_msgs if m["msg_id"] not in labels]
    new_classified = []
    for msg in fresh:
        res = classifier.classify_rules(msg, {"by_id": by_id, "labels": labels})
        labels[msg["msg_id"]] = res["label"]
        row = dict(msg)
        row.update({"intent": res["label"], "confidence": res["confidence"],
                    "signals": res["signals"], "engine": "rules"})
        new_classified.append(row)
    write_jsonl("out/classified.jsonl", prev_classified + new_classified)

    import challenge_linker
    linked = challenge_linker.run(read_jsonl("out/classified.jsonl"))
    write_jsonl("out/linked.jsonl", linked)

    subs = submission_detector.detect(linked, as_of=max(m["timestamp"] for m in linked))
    write_json("out/submissions.json", subs)
    qa = qa_extractor.run(linked)
    qa["generated_at"] = now_iso()
    write_json("out/qa_pairs.json", qa)
    g = graph_store.build(linked, subs, qa, "out/class_graph.db")
    gstats = g.stats()
    g.close()

    state = {
        "last_ts": all_msgs[-1]["timestamp"] if all_msgs else state.get("last_ts"),
        "runs": state.get("runs", 0) + 1,
        "seen_ids": [m["msg_id"] for m in all_msgs],
        "last_run_at": now_iso(),
    }
    save_state(state)

    delta = {
        "run_at": now_iso(),
        "new_messages": len(new),
        "total_messages": len(all_msgs),
        "new_submissions": sum(1 for m in new if labels.get(m["msg_id"]) == "submission"),
        "total_submission_pairs": subs["stats"]["pairs_submitted"],
        "qa_total": qa["total"],
        "graph_nodes": sum(gstats["nodes"].values()),
        "last_ts": state["last_ts"],
    }
    with open("out/watcher_log.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(delta, ensure_ascii=False) + "\n")
    return delta


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="群监控代理（增量）")
    ap.add_argument("--raw", default="sample_data/raw_messages.jsonl")
    ap.add_argument("--interval", type=int, default=0, help="循环间隔秒数；0 表示只跑一次")
    ap.add_argument("--iterations", type=int, default=1)
    args = ap.parse_args(argv)
    for i in range(args.iterations):
        delta = process_once(args.raw)
        print(f"[watcher] 第 {i+1} 次：新增 {delta['new_messages']} 条，累计 {delta['total_messages']} 条；"
              f"提交对 {delta['total_submission_pairs']}；问答 {delta['qa_total']}；图节点 {delta['graph_nodes']}")
        if args.interval and i + 1 < args.iterations:
            time.sleep(args.interval)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
