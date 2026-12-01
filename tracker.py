"""submission-tracker skill 的可调用入口。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import submission_detector as sd  # noqa: E402
from common import read_jsonl  # noqa: E402


def detect_from_file(input_path: str, as_of: str | None = None) -> dict:
    msgs = read_jsonl(input_path)
    as_of = as_of or (max(m["timestamp"] for m in msgs) if msgs else None)
    return sd.detect(msgs, as_of)


def who_is_missing(cid: str, input_path: str = "out/submissions.json") -> list[str]:
    from common import read_json
    subs = read_json(input_path)
    return [s for s in subs["students"] if cid not in subs["matrix"].get(s, {})]


if __name__ == "__main__":
    print(detect_from_file(sys.argv[1]))
