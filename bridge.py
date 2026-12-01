"""wechat-bridge skill 的可调用入口（Agent 以函数方式调用，不 shell out）。"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import wechat_bridge as wb  # noqa: E402
from common import teacher_ids  # noqa: E402


def export(group: str, days: int, output: str, source: str = "jsonl",
           input_path: str | None = None) -> dict:
    """返回 {count, types, first, last, output}"""
    from datetime import timedelta
    msgs_all = wb.build(wb.fetch(source, input_path, group, None, None),
                        group, teacher_ids())
    if days > 0 and msgs_all:
        base = wb.anchor_time(msgs_all, "latest")
        msgs = [m for m in msgs_all if wb.parse_ts(m["timestamp"]) >= base - timedelta(days=days)]
    else:
        msgs = msgs_all
    wb.write_jsonl(output, msgs)
    types: dict[str, int] = {}
    for m in msgs:
        types[m["type"]] = types.get(m["type"], 0) + 1
    return {"count": len(msgs), "types": types, "output": output,
            "first": msgs[0]["timestamp"] if msgs else None,
            "last": msgs[-1]["timestamp"] if msgs else None}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", required=True)
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--output", default="out/messages.jsonl")
    a = ap.parse_args()
    print(export(a.group, a.days, a.output))
