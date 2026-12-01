"""msg-classifier skill 的可调用入口。

注意：本文件名和仓库根目录的 classifier.py 同名，所以这里用 spec_from_file_location
按路径显式加载核心模块，避免 `import classifier` 时把自己再 import 一遍。
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def _core():
    spec = importlib.util.spec_from_file_location("wcm_classifier_core", ROOT / "classifier.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def classify_file(input_path: str, output_path: str, use_llm: bool = False) -> dict:
    from common import read_jsonl, write_jsonl
    core = _core()
    out = core.run(read_jsonl(input_path), use_llm)
    write_jsonl(output_path, out)
    dist: dict[str, int] = {}
    for r in out:
        dist[r["intent"]] = dist.get(r["intent"], 0) + 1
    return {"count": len(out), "distribution": dist, "output": output_path}


def evaluate_file(input_path: str, testset: str) -> dict:
    from common import read_jsonl
    core = _core()
    out = core.run(read_jsonl(input_path))
    return core.evaluate(out, testset)


if __name__ == "__main__":
    print(classify_file(sys.argv[1], sys.argv[2]))
