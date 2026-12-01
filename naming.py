"""文件名解析：从「姓名_C挑战_描述.ext」里拆出学生与挑战。

微信里提交的命名并不总是规范，所以这里只做保守解析：
  - 必须能匹配到群里某个同学的名字（防住 C8_参考资料.pdf 这类误判）
  - 必须能匹配到 config 里存在的挑战 ID（C1 / C2A / C5A …）
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from common import challenge_ids, load_group

CH_ID_RE = re.compile(r"^C\d{1,2}[A-Z]?$")


def student_names() -> list[str]:
    return [s["name"] for s in load_group()["students"]]


def id_set() -> set[str]:
    return set(challenge_ids())


def basename(fname: str) -> str:
    fname = (fname or "").strip()
    fname = re.sub(r"^\[文件\]\s*", "", fname)
    fname = fname.replace("\\", "/").split("/")[-1]
    return fname.strip()


def parse(fname: str) -> dict:
    """返回 {student, challenge, ok, reason}。"""
    base = basename(fname)
    if not base:
        return {"student": None, "challenge": None, "ok": False, "reason": "空文件名"}

    stem, _ext = os.path.splitext(base)
    if not _ext:
        return {"student": None, "challenge": None, "ok": False, "reason": "没有扩展名"}

    student = None
    for name in student_names():
        if stem.startswith(name):
            student = name
            break
    if not student:
        return {"student": None, "challenge": None, "ok": False, "reason": "文件名不以群成员姓名开头"}

    rest = stem[len(student):].lstrip("_- ")
    tokens = re.split(r"[_\- ]+", rest)
    challenge = None
    for tok in tokens:
        if CH_ID_RE.match(tok) and tok in id_set():
            challenge = tok
            break
    if not challenge:
        return {"student": student, "challenge": None, "ok": False, "reason": "文件名里没有合法挑战 ID"}

    return {"student": student, "challenge": challenge, "ok": True, "reason": "ok"}


def describe_invalid(fname: str) -> str:
    p = parse(fname)
    return "" if p["ok"] else f"{basename(fname)}：{p['reason']}"


if __name__ == "__main__":
    for f in ["刘衡慧_C8_proposal.md", "C8_参考资料.pdf", "张三_C5A_仓库理解.md", "作业.pdf"]:
        print(f, "→", parse(f))
