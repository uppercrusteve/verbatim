"""从 markdown 里抽出「引用 → 出处」对。

约定很简单，写在正文里：

    - 上游做法是每轮重注入计划（「每轮重注入」plan.md#/3/line）

引号用「」或 <<>>，紧跟一个圆括号，括号里是 `文件#指针`。
没写指针就按整份文件比。这样人读着还是正常句子，机器也拿得到可核的两端。
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

HEADING = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
# 「引用」紧跟（允许少量空白与标点）括号里的出处
CITATION = re.compile(
    r"(?:[（(]\s*)?"
    r"(?:「(?P<q1>[^「」\n]{1,400})」|<<(?P<q2>[^<>\n]{1,400})>>)"
    r"\s*(?P<target>[^\s()（）]+?)\s*[)）]"
)


@dataclass(frozen=True)
class Citation:
    block: str
    line_no: int
    quote: str
    target: str
    raw: str


@dataclass
class Block:
    title: str
    line_no: int
    text: str
    citations: list[Citation]
    level: int = 2

    @property
    def skipped(self) -> bool:
        return "verbatim:skip" in self.title or "verbatim:skip" in self.text


def normalize(s: str) -> str:
    """比对人眼看到的东西：全角半角归一、空白折叠。"""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", s)).strip()


def split_target(target: str) -> tuple[str, str]:
    """`f.json#/a/b` → (`f.json`, `/a/b`)；无 `#` 视为整份文件。"""
    if "#" in target:
        path, pointer = target.rsplit("#", 1)
        return path, pointer
    return target, ""


def blocks(markdown: str) -> list[Block]:
    out: list[Block] = []
    cur: Block | None = None
    buf: list[str] = []
    start_line = 0

    def flush() -> None:
        if cur is not None:
            cur.text = "\n".join(buf).strip()
            out.append(cur)

    for i, line in enumerate(markdown.splitlines(), 1):
        m = HEADING.match(line)
        if m:
            flush()
            cur = Block(
                title=m.group(2),
                line_no=i,
                text="",
                citations=[],
                level=len(m.group(1)),
            )
            buf = []
            start_line = i
            continue
        if cur is None:  # 首个标题之前的内容算前言块
            cur = Block(title="(前言)", line_no=1, text="", citations=[], level=1)
            buf = []
            start_line = 1
        buf.append(line)
        for c in CITATION.finditer(line):
            cur.citations.append(
                Citation(
                    block=cur.title,
                    line_no=i,
                    quote=(c.group("q1") or c.group("q2") or ""),
                    target=c.group("target"),
                    raw=c.group(0),
                )
            )
    flush()
    return [b for b in out if b.title or b.text]


def segment(quote: str) -> list[str]:
    """省略号把引用切成若干段，每段都得原样出现，且顺序不能反。"""
    parts = [p.strip() for p in re.split(r"…|\.\.\.", quote)]
    return [p for p in parts if p]
