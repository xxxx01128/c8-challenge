#!/usr/bin/env python3
"""pipeline.py —— 一键跑完整条链路。

顺序：bridge → classify → link → detect → qa → graph → report → nudge
每一步的产物都落在 out/，可以单独重跑（每个模块都是独立 CLI），
这也是验收标准里「所有模块可独立运行，也可 pipeline 组合」的实现方式。
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEPS = [
    ("bridge", [sys.executable, "wechat_bridge.py", "--days", "0", "--output", "out/messages.jsonl"]),
    ("classify", [sys.executable, "classifier.py", "--input", "out/messages.jsonl",
                  "--output", "out/classified.jsonl"]),
    ("link", [sys.executable, "challenge_linker.py", "--input", "out/classified.jsonl",
              "--output", "out/linked.jsonl"]),
    ("detect", [sys.executable, "submission_detector.py", "--input", "out/linked.jsonl",
                "--output", "out/submissions.json"]),
    ("qa", [sys.executable, "qa_extractor.py", "--input", "out/linked.jsonl",
            "--output", "out/qa_pairs.json"]),
    ("graph", [sys.executable, "graph_store.py", "--messages", "out/linked.jsonl",
               "--submissions", "out/submissions.json", "--qa", "out/qa_pairs.json"]),
    ("report", [sys.executable, "reporter.py", "--messages", "out/linked.jsonl",
                "--submissions", "out/submissions.json", "--qa", "out/qa_pairs.json"]),
    ("nudge", [sys.executable, "nudger.py", "--messages", "out/linked.jsonl",
               "--submissions", "out/submissions.json"]),
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="一键流水线")
    ap.add_argument("--skip", default="", help="跳过某几步，逗号分隔，如 nudge,report")
    args = ap.parse_args(argv)
    skip = {s.strip() for s in args.skip.split(",") if s.strip()}
    for name, cmd in STEPS:
        if name in skip:
            print(f"   (skip) {name}")
            continue
        print(f"\n=== {name} ===")
        proc = subprocess.run(cmd, cwd=HERE, text=True, encoding="utf-8")
        if proc.returncode != 0:
            print(f"[pipeline] 步骤 {name} 失败，后续步骤不再执行", file=sys.stderr)
            return proc.returncode
    print("\n[pipeline] 全链路完成。产物在 out/，报告在 out/reports/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
