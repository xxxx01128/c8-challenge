#!/usr/bin/env python3
"""wechat_bridge.py —— Layer 1：把微信群消息变成 Agent 可消费的 JSONL。

三个数据源：
  1. jsonl       —— 已经是本工具格式（演示 / 回放 / 单元测试用）
  2. wechat-cli  —— 调用 freestylefly/wechat-cli，从本地微信库导出（生产用）
  3. sqlcipher   —— 直接读 MSG0.db + contact.db（需要 pysqlcipher3，可选）

用法：
  python wechat_bridge.py --source jsonl --input sample_data/raw_messages.jsonl \
      --group "AI+X 实验班" --days 7 --output out/messages.jsonl

  python wechat_bridge.py --source wechat-cli --group "AI+X 实验班" --days 7 \
      --output out/messages.jsonl
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import load_group, load_json, normalize, parse_ts, read_jsonl, teacher_ids, write_jsonl

TYPES = {"text", "image", "file", "voice", "link", "system"}
MEDIA_TYPE_BY_EXT = {
    ".jpg": "image", ".jpeg": "image", ".png": "image", ".gif": "image",
    ".mp3": "voice", ".amr": "voice", ".silk": "voice", ".wav": "voice",
    ".pdf": "file", ".zip": "file", ".md": "file", ".docx": "file",
    ".xlsx": "file", ".tex": "file", ".csv": "file", ".py": "file",
}


class BridgeError(RuntimeError):
    pass


def guess_type(row: dict) -> str:
    t = (row.get("type") or "").lower().strip()
    if t in TYPES:
        return t
    media = (row.get("media_ref") or "")
    ext = os.path.splitext(media)[1].lower()
    if ext in MEDIA_TYPE_BY_EXT:
        return MEDIA_TYPE_BY_EXT[ext]
    content = row.get("content") or ""
    if re.search(r"https?://", content):
        return "link"
    if re.search(r"\[(文件|图片|语音)\]", content):
        return {"文件": "file", "图片": "image", "语音": "voice"}[re.search(r"\[(文件|图片|语音)\]", content).group(1)]
    return "text"


def clean_content(content: str, mtype: str) -> str:
    """去掉微信客户端注入的方括号前缀，但保留文件名/链接本体。"""
    content = (content or "").strip()
    if mtype == "file":
        content = re.sub(r"^\[文件\]\s*", "", content)
    if mtype == "image":
        content = re.sub(r"^\[图片\]\s*", "", content) or "[图片]"
    if mtype == "voice":
        content = re.sub(r"^\[语音\]\s*", "", content) or "[语音]"
    return content.replace("\r", "")


def normalize_row(row: dict, group_name: str, teachers: set[str]) -> dict | None:
    """把任意来源的一行原始数据转成标准 schema。返回 None 表示该行不可用。"""
    sender = row.get("sender") or {}
    nickname = sender.get("nickname") or row.get("nickname") or row.get("sender_name") or ""
    wid = sender.get("wechat_id") or row.get("sender_id") or row.get("wxid") or ""
    mtype = guess_type(row)
    if mtype == "system" and not nickname:
        nickname = "系统消息"
    if not nickname and not wid:
        return None  # 广告位/空行，没有发送者

    content = clean_content(row.get("content") or row.get("msg") or "", mtype)

    msg_id = str(row.get("msg_id") or row.get("local_id") or "")
    if not msg_id:
        return None

    ts_raw = row.get("timestamp") or row.get("create_time") or row.get("time")
    if isinstance(ts_raw, (int, float)):
        ts = datetime.fromtimestamp(ts_raw / 1000 if ts_raw > 1e11 else ts_raw).astimezone()
    elif isinstance(ts_raw, str) and ts_raw:
        try:
            ts = parse_ts(ts_raw)
        except ValueError:
            return None
    else:
        return None

    media_ref = row.get("media_ref")
    if not media_ref and mtype == "file":
        # 有些来源把文件名放在 content 里，没有路径
        media_ref = None

    return {
        "msg_id": msg_id,
        "timestamp": ts.replace(microsecond=0).isoformat(),
        "sender": {"wechat_id": wid, "nickname": nickname},
        "type": mtype,
        "content": content,
        "media_ref": media_ref,
        "reply_to": row.get("reply_to") or None,
        "group": group_name,
        "is_teacher": bool(wid in teachers or row.get("is_teacher")),
        "raw_type": row.get("type"),
    }


# ---------------- 数据源 ----------------

def load_from_jsonl(path: str) -> list[dict]:
    if not Path(path).exists():
        raise BridgeError(f"找不到输入文件：{path}")
    return read_jsonl(path)


def load_from_wechat_cli(group: str, since: str, until: str) -> list[dict]:
    exe = shutil.which("wechat-cli")
    if not exe:
        raise BridgeError(
            "未检测到 wechat-cli。安装方式（macOS）：\n"
            "  brew install freestylefly/tap/wechat-cli\n"
            "  wechat-cli init            # 首次需要微信处于登录状态\n"
            "安装后本命令会自动调用：wechat-cli export --chat <群名> --since <iso> --until <iso>"
        )
    cmd = [exe, "export", "--chat", group, "--since", since, "--until", until, "--format", "jsonl"]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=600)
    if proc.returncode != 0:
        raise BridgeError(f"wechat-cli 导出失败（exit={proc.returncode}）：{proc.stderr.strip()[:400]}")
    rows = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def load_from_sqlcipher(db_path: str, key: str, group: str, since: str, until: str) -> list[dict]:
    try:
        from pysqlcipher3 import dbapi2 as sqlcipher  # type: ignore
    except ImportError as exc:  # pragma: no cover - 取决于机器
        raise BridgeError(
            "sqlcipher 数据源需要 pysqlcipher3：pip install pysqlcipher3\n"
            "注意：直接读微信库有封号风险，生产环境建议用 wechat-cli。"
        ) from exc
    if not Path(db_path).exists():
        raise BridgeError(f"找不到数据库：{db_path}")
    conn = sqlcipher.connect(db_path)
    conn.execute(f"PRAGMA key = '{key}'")
    conn.execute("PRAGMA cipher_compatibility = 3")
    rows = []
    for (local_id, server_id, sort_seq, content, create_time, status, type_) in conn.execute(
        "SELECT localId, serverId, sortSeq, content, createTime, status, type FROM message ORDER BY createTime"
    ):
        if type_ != 1:  # 只取文本消息；文件/图片消息在媒体表里，见 docs/architecture.md
            continue
        rows.append({"msg_id": f"wx_{local_id}", "timestamp": create_time,
                     "sender": {"nickname": "", "wechat_id": ""}, "type": "text",
                     "content": content})
    conn.close()
    # 昵称映射需要 join contact.db，这里留 TODO 并在 SETUP 中说明限制
    return rows


# ---------------- 主流程 ----------------

def fetch(source: str, input_path: str | None, group: str, since: datetime | None, until: datetime | None,
          db_path: str | None = None, key: str | None = None) -> list[dict]:
    if source == "jsonl":
        rows = load_from_jsonl(input_path or "sample_data/raw_messages.jsonl")
    elif source == "wechat-cli":
        rows = load_from_wechat_cli(group, (since or datetime.min.astimezone()).isoformat(),
                                    (until or datetime.max.astimezone()).isoformat())
    elif source == "sqlcipher":
        if not db_path:
            raise BridgeError("--source sqlcipher 需要 --db 与 --key")
        rows = load_from_sqlcipher(db_path, key or "", group,
                                   (since or datetime.min.astimezone()).isoformat(),
                                   (until or datetime.max.astimezone()).isoformat())
    else:
        raise BridgeError(f"未知数据源：{source}")
    return rows


def build(rows: list[dict], group_name: str, teachers: set[str],
          since: datetime | None = None, until: datetime | None = None) -> list[dict]:
    out = []
    for row in rows:
        if row.get("group") and group_name and row["group"] != group_name:
            continue  # 回放数据时按群过滤；真实导出已按群过滤
        norm = normalize_row(row, group_name, teachers)
        if not norm:
            continue
        ts = parse_ts(norm["timestamp"])
        if since and ts < since:
            continue
        if until and ts > until:
            continue
        out.append(norm)
    out.sort(key=lambda m: m["timestamp"])
    return out


def anchor_time(rows: list[dict], anchor: str) -> datetime:
    if anchor == "now":
        return datetime.now().astimezone()
    if not rows:
        return datetime.now().astimezone()
    return max(parse_ts(r["timestamp"]) for r in rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="微信群消息 → 标准 JSONL")
    ap.add_argument("--source", default="jsonl", choices=["jsonl", "wechat-cli", "sqlcipher"])
    ap.add_argument("--input", default="sample_data/raw_messages.jsonl", help="jsonl 数据源的文件路径")
    ap.add_argument("--group", default=None, help="群名称；默认取 config/group_config.json")
    ap.add_argument("--days", type=int, default=7, help="最近 N 天；0 表示全部")
    ap.add_argument("--anchor", default="latest", choices=["latest", "now"],
                    help="days 的基准：latest=以数据最后一条为准（回放），now=以当前时间（生产）")
    ap.add_argument("--since", default=None, help="起始时间 ISO8601，优先于 --days")
    ap.add_argument("--until", default=None, help="结束时间 ISO8601")
    ap.add_argument("--output", default="out/messages.jsonl")
    ap.add_argument("--db", default=None)
    ap.add_argument("--key", default=None)
    args = ap.parse_args(argv)

    group_cfg = load_group()
    group_name = args.group or group_cfg["group"]["name"]
    teachers = teacher_ids()

    raw = fetch(args.source, args.input, group_name, None, None, args.db, args.key)
    since = parse_ts(args.since) if args.since else None
    until = parse_ts(args.until) if args.until else None
    if since is None and args.days > 0:
        from datetime import timedelta
        base = anchor_time(raw, args.anchor)
        since = base - timedelta(days=args.days)
        if args.anchor == "latest":
            until = until or base

    messages = build(raw, group_name, teachers, since, until)
    n = write_jsonl(args.output, messages)

    types = {}
    for m in messages:
        types[m["type"]] = types.get(m["type"], 0) + 1
    print(f"[bridge] 输入 {len(raw)} 条 → 输出 {n} 条 → {args.output}")
    print(f"[bridge] 消息类型分布：{types}")
    print(f"[bridge] 时间范围：{messages[0]['timestamp']} ~ {messages[-1]['timestamp']}" if messages else "[bridge] 无数据")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
