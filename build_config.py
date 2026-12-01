"""把 config/*.json 渲染成人类可读的 YAML（只支持本项目用到的结构：dict/list/标量）。

运行时始终读 JSON（零依赖）；YAML 是给人看的视图。
`tools/build_config.py` 会校验两者挑战数量一致，防止改了 JSON 忘了 YAML。
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config"


def _dump(obj, indent: int = 0) -> list[str]:
    pad = "  " * indent
    lines: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, (dict, list)) and v:
                lines.append(f"{pad}{k}:")
                lines += _dump(v, indent + 1)
            else:
                lines.append(f"{pad}{k}: {_scalar(v)}")
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, dict):
                first = True
                for k, v in item.items():
                    lead = f"{pad}- " if first else f"{pad}  "
                    if isinstance(v, (dict, list)) and v:
                        lines.append(f"{lead}{k}:")
                        lines += _dump(v, indent + 2)
                    else:
                        lines.append(f"{lead}{k}: {_scalar(v)}")
                    first = False
            else:
                lines.append(f"{pad}- {_scalar(item)}")
    else:
        lines.append(f"{pad}{_scalar(obj)}")
    return lines


def _scalar(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    s = str(v)
    if any(ch in s for ch in ":#[]{}\"'") or s.strip() != s:
        return json.dumps(s, ensure_ascii=False)
    return s


def render(json_path: Path, yaml_path: Path, header: str) -> None:
    data = json.loads(json_path.read_text(encoding="utf-8"))
    body = "\n".join(_dump(data))
    yaml_path.write_text(f"# {header}\n# 本文件由 tools/build_config.py 从 {json_path.name} 生成，不要手改。\n{body}\n",
                         encoding="utf-8")


if __name__ == "__main__":
    render(CONFIG / "challenges.json", CONFIG / "challenges.yaml", "挑战定义（来自课程配置）")
    render(CONFIG / "group_config.json", CONFIG / "group_config.yaml", "群与成员映射")
    print("已生成 config/challenges.yaml 与 config/group_config.yaml")
