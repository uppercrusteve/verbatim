"""规则与打分。

判据挂两样：引用能不能回到原文（硬），以及这段话有多少是靠形容词撑的（软）。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .parse import Block, normalize
from .resolve import ResolveError, compare, resolve

FILLER = (
    "显著",
    "大幅",
    "极大",
    "非常",
    "十分",
    "相当",
    "基本",
    "整体",
    "全面",
    "深入",
    "有效",
    "明显",
    "值得注意",
    "总的来说",
    "众所周知",
    "毋庸置疑",
    "高度",
    "强劲",
    "众多",
    "丰富",
    "完善",
    "赋能",
    "助力",
    "重磅",
    "颠覆",
)
FILLER_RX = re.compile("|".join(FILLER))

ERR_WEIGHT, WARN_WEIGHT = 10, 4
MIN_QUOTE = 8


@dataclass
class Finding:
    code: str
    level: str  # error | warn
    where: str
    message: str


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)
    checked_blocks: int = 0
    citations: int = 0

    @property
    def errors(self) -> int:
        return sum(1 for f in self.findings if f.level == "error")

    @property
    def warns(self) -> int:
        return sum(1 for f in self.findings if f.level == "warn")

    @property
    def score(self) -> int:
        return max(0, 100 - ERR_WEIGHT * self.errors - WARN_WEIGHT * self.warns)

    def add(self, code, level, where, message):
        self.findings.append(Finding(code, level, where, message))


def _filler_density(text: str) -> float:
    tight = re.sub(r"\s+", "", text)
    if len(tight) < 20:
        return 0.0
    return FILLER_RX.findall(tight).__len__() * 100.0 / len(tight)


def check_markdown(
    base: Path, markdown: str, *, min_quote: int = MIN_QUOTE, filler_max: float = 3.0
) -> Report:
    from .parse import blocks as parse_blocks

    rep = Report()
    seen: dict[str, str] = {}

    for b in parse_blocks(markdown):
        if b.level >= 2 and not b.skipped:
            rep.checked_blocks += 1
            where = f"{b.title}:{b.line_no}"
            if not b.citations:
                rep.add("V101", "error", where, "整块没有一条可回查的引用")

            for c in b.citations:
                rep.citations += 1
                cwhere = f"{b.title}:{c.line_no}"
                if len(normalize(c.quote)) < min_quote:
                    rep.add(
                        "V105",
                        "warn",
                        cwhere,
                        f"引用只有 {len(normalize(c.quote))} 字，撑不住论断",
                    )
                key = normalize(c.quote)
                if key in seen and seen[key] != b.title:
                    rep.add(
                        "V106", "warn", cwhere, f"这条引用在「{seen[key]}」已经用过"
                    )
                seen.setdefault(key, b.title)

                try:
                    source = resolve(base, c.target)
                except ResolveError as exc:
                    code = {"missing": "V102", "pointer": "V103", "type": "V104"}[
                        exc.kind
                    ]
                    rep.add(code, "error", cwhere, exc.detail)
                    continue

                m = compare(c.quote, source)
                if not m.ok:
                    rep.add("V104", "error", cwhere, f"{c.target} 处 {m.detail}")

            d = _filler_density(b.text)
            if d > filler_max:
                rep.add(
                    "V201",
                    "warn",
                    where,
                    f"空转词密度 {d:.1f}/百字（阈值 {filler_max}）",
                )

    if rep.citations == 0:
        rep.add("V202", "error", "(全文)", "整份文档没有任何引用")
    return rep
