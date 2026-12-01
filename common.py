"""公共工具：路径、配置、JSON/JSONL 读写、文本归一化。

本模块只用 Python 标准库，目的是让整条流水线在任何一台装了 Python 3.9+ 的机器上
不需要 pip install 就能跑起来（现场答辩机器可能没有网络）。
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out"
SAMPLE = ROOT / "sample_data"
CONFIG = ROOT / "config"


def ensure_out() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    return OUT


def load_json(path: str | os.PathLike) -> Any:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


read_json = load_json


def write_json(path: str | os.PathLike, data: Any) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def read_jsonl(path: str | os.PathLike) -> list[dict]:
    rows: list[dict] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write_jsonl(path: str | os.PathLike, rows: Iterable[dict]) -> int:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            n += 1
    return n


def load_challenges() -> dict:
    return load_json(CONFIG / "challenges.json")


def load_group() -> dict:
    return load_json(CONFIG / "group_config.json")


def student_names() -> list[str]:
    return [s["name"] for s in load_group()["students"]]


def teacher_ids() -> set[str]:
    return {t["wechat_id"] for t in load_group()["teacher"]}


def challenge_ids() -> list[str]:
    return [c["id"] for c in load_challenges()["challenges"]]


def parse_ts(value: str) -> datetime:
    """解析 ISO8601 时间戳，兼容 Z 结尾与 +0800。"""
    value = value.replace("Z", "+00:00")
    m = re.match(r"^(.*?)([+-]\d{2})(\d{2})$", value)
    if m and ":" not in m.group(2) + m.group(3)[:1]:
        value = f"{m.group(1)}{m.group(2)}:{m.group(3)}"
    return datetime.fromisoformat(value)


def now_iso(dt: datetime | None = None) -> str:
    dt = dt or datetime.now().astimezone()
    return dt.replace(microsecond=0).isoformat()


def normalize(text: str) -> str:
    """归一化文本：全角转半角标点、去多余空白、小写化英文。"""
    if not text:
        return ""
    text = text.replace("\u3000", " ")
    table = str.maketrans({"，": ",", "。": ".", "：": ":", "；": ";", "！": "!", "？": "?"})
    text = text.translate(table)
    return re.sub(r"\s+", " ", text).strip().lower()


def window(days: int, end: datetime | None = None) -> tuple[datetime, datetime]:
    end = end or datetime.now().astimezone()
    return end - timedelta(days=days), end


def human_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f}{unit}"
        n = n / 1024  # type: ignore[assignment]
    return f"{n:.1f}TB"
