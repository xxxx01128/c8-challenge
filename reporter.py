"""class-report skill 的可调用入口。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import reporter  # noqa: E402
import nudger  # noqa: E402
from common import read_json, read_jsonl  # noqa: E402


def weekly(submissions: str = "out/submissions.json", qa: str = "out/qa_pairs.json",
           messages: str = "out/linked.jsonl", days: int = 7) -> str:
    subs = read_json(submissions)
    qa_data = read_json(qa)
    msgs = read_jsonl(messages)
    as_of = max(m["timestamp"] for m in msgs)
    text, _snapshot = reporter.build_weekly(subs, qa_data, msgs, subs.get("group", ""), as_of, days)
    return text


def alerts(submissions: str = "out/submissions.json", messages: str = "out/linked.jsonl",
           lead_days: int = 3) -> dict:
    subs = read_json(submissions)
    msgs = read_jsonl(messages)
    as_of = max(m["timestamp"] for m in msgs)
    return nudger.build_alerts(subs, msgs, as_of, lead_days)


if __name__ == "__main__":
    print(weekly()[:200])
