"""测试用公共夹具：把仓库根目录放进 sys.path，并提供读取产物的小工具。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def read_json(path) -> dict:
    with open(ROOT / path, "r", encoding="utf-8") as f:
        return json.load(f)


def read_jsonl(path) -> list[dict]:
    rows = []
    with open(ROOT / path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows
