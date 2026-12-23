"""CLI。

0  过（或只有告警且未 --strict）
1  有错误，或 --strict 下有告警
2  用错/文件读不了
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .rules import check_markdown


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="verbatim", description="要求每段结论挂可回查的逐字引用"
    )
    ap.add_argument("markdown")
    ap.add_argument("--min-score", type=int, default=70)
    ap.add_argument("--min-quote", type=int, default=8)
    ap.add_argument("--filler-max", type=float, default=3.0)
    ap.add_argument("--strict", action="store_true", help="告警也算失败")
    ap.add_argument("--json", action="store_true", help="输出 JSON 报告")
    args = ap.parse_args(argv)

    path = Path(args.markdown)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"读不了 {args.markdown}: {exc}", file=sys.stderr)
        return 2

    rep = check_markdown(
        path.parent, text, min_quote=args.min_quote, filler_max=args.filler_max
    )
    failed = (
        bool(rep.errors) or (args.strict and rep.warns) or rep.score < args.min_score
    )

    if args.json:
        print(
            json.dumps(
                {
                    "score": rep.score,
                    "errors": rep.errors,
                    "warns": rep.warns,
                    "blocks": rep.checked_blocks,
                    "citations": rep.citations,
                    "failed": failed,
                    "findings": [f.__dict__ for f in rep.findings],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1 if failed else 0

    for f in rep.findings:
        print(
            f"{'ERR ' if f.level == 'error' else 'WARN'} {f.code} {f.where} {f.message}"
        )
    print(
        f"--- 块 {rep.checked_blocks} / 引用 {rep.citations} / "
        f"errcount {rep.errors} / warncount {rep.warns} / 分 {rep.score}"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
