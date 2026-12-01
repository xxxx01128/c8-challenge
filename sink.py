"""qa-sink skill 的可调用入口。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import qa_extractor  # noqa: E402
from common import read_jsonl  # noqa: E402


def extract(input_path: str, window_minutes: int = 45) -> dict:
    return qa_extractor.run(read_jsonl(input_path), window_minutes)


def faq_by_tag(input_path: str, tag: str) -> list[dict]:
    res = extract(input_path)
    return [p for p in res["pairs"] if tag.lower() in " ".join(p["topic_tags"]).lower()]


if __name__ == "__main__":
    print(extract(sys.argv[1])["total"])
