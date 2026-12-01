"""student-profile skill 的可调用入口。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import graph_store  # noqa: E402


def profile(name: str, db: str = "out/class_graph.db") -> dict:
    g = graph_store.GraphStore(db)
    try:
        return graph_store.profile(g, name)
    finally:
        g.close()


if __name__ == "__main__":
    print(profile(sys.argv[1]))
