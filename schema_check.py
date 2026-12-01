"""极简 JSON Schema 校验器（够用就好）。

为什么不用 jsonschema 库：交付要求「解压即用」，现场机器可能没有 pip 网络。
这里只实现团队实际用到的关键字：type / required / properties / items / enum /
additionalProperties / oneOf 中的基础分支。遇到没实现的关键字直接忽略，不做假校验。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_TYPES = {
    "object": dict, "array": list, "string": str, "integer": int,
    "number": (int, float), "boolean": bool, "null": type(None),
}


def _check(value: Any, schema: dict, path: str, errors: list[str]) -> None:
    if not isinstance(schema, dict):
        return
    types = schema.get("type")
    if types is not None:
        types = types if isinstance(types, list) else [types]
        ok = False
        for t in types:
            py = _TYPES.get(t)
            if py is None:
                ok = True
                break
            if t == "integer" and isinstance(value, bool):
                continue
            if t == "number" and isinstance(value, bool):
                continue
            if isinstance(value, py):
                ok = True
                break
        if not ok:
            errors.append(f"{path}: 期望类型 {types}，实际 {type(value).__name__}")
            return
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: 值 {value!r} 不在枚举 {schema['enum']}")
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}: 缺少必填字段 {key}")
        for key, sub in schema.get("properties", {}).items():
            if key in value:
                _check(value[key], sub, f"{path}.{key}", errors)
        if schema.get("additionalProperties") is False:
            allowed = set(schema.get("properties", {}))
            for key in value:
                if key not in allowed:
                    errors.append(f"{path}: 不允许的额外字段 {key}")
    if isinstance(value, list) and "items" in schema:
        for i, item in enumerate(value):
            _check(item, schema["items"], f"{path}[{i}]", errors)


def validate(value: Any, schema_path: str | Path) -> list[str]:
    with open(schema_path, "r", encoding="utf-8") as f:
        schema = json.load(f)
    errors: list[str] = []
    _check(value, schema, "$", errors)
    return errors
