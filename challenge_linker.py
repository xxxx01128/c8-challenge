"""challenge_linker.py —— 把消息挂到具体挑战上（C1…C8）。

匹配优先级：
  1. 文件名里的挑战 ID（最可靠，命名规范时直接命中）
  2. 正文里出现的挑战 ID（C4A / C8 这类，必须词边界匹配，防止 C1 命中 C10）
  3. 关键词（「公众号」「论文」这类主题词，可能一对多，给一个 score）
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import naming
from common import load_challenges, read_jsonl, write_jsonl

ID_RE = re.compile(r"\b(C\d{1,2}[A-Z]?)\b")


def build_matcher():
    cfg = load_challenges()["challenges"]
    ids = {c["id"] for c in cfg}
    kw = {c["id"]: c.get("keywords", []) for c in cfg}
    return ids, kw


def link(msg: dict, ids: set[str], kw: dict[str, list[str]]) -> dict:
    """返回 {challenge_ref, score, basis}"""
    cand = {}

    if msg["type"] == "file":
        parsed = naming.parse(msg["content"] or msg.get("media_ref") or "")
        if parsed["ok"]:
            return {"challenge_ref": parsed["challenge"], "score": 1.0, "basis": "filename"}

    text = msg["content"] or ""
    for m in ID_RE.findall(text):
        if m in ids:
            cand[m] = max(cand.get(m, 0), 0.9)
    for cid, words in kw.items():
        for w in words:
            if w and w.lower() in text.lower() and w != cid:
                cand[cid] = max(cand.get(cid, 0), 0.5)
    if not cand:
        return {"challenge_ref": None, "score": 0.0, "basis": "none"}
    best = max(cand.items(), key=lambda kv: kv[1])
    # 同分时按挑战出现顺序，避免随机
    return {"challenge_ref": best[0], "score": best[1],
            "basis": "explicit" if best[1] >= 0.9 else "keyword"}


def run(messages: list[dict]) -> list[dict]:
    ids, kw = build_matcher()
    out = []
    for m in messages:
        res = link(m, ids, kw)
        row = dict(m)
        row.update(res)
        out.append(row)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="消息 → 挑战关联")
    ap.add_argument("--input", default="out/classified.jsonl")
    ap.add_argument("--output", default="out/linked.jsonl")
    args = ap.parse_args(argv)
    rows = run(read_jsonl(args.input))
    write_jsonl(args.output, rows)
    hit = sum(1 for r in rows if r["challenge_ref"])
    print(f"[linker] {len(rows)} 条，命中挑战 {hit} 条（{hit / max(len(rows), 1):.0%}）→ {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
