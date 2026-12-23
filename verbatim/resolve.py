"""把出处解析成原文，并对引用做逐字比对。"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .parse import normalize, segment

MAX_BYTES = 4 * 1024 * 1024


class ResolveError(Exception):
    def __init__(self, kind: str, detail: str):
        super().__init__(detail)
        self.kind = kind  # missing | pointer | type
        self.detail = detail


def _load(path: Path) -> str:
    if not path.is_file():
        raise ResolveError("missing", f"出处文件不存在: {path.name}")
    raw = path.read_bytes()[:MAX_BYTES]
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ResolveError("type", f"{path.name} 不是 UTF-8: {exc}") from exc


def _walk_json(text: str, pointer: str, name: str) -> str:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ResolveError("type", f"{name} 不是合法 JSON: {exc}") from exc
    node = data
    for raw_tok in [t for t in pointer.split("/") if t != ""]:
        tok = raw_tok.replace("~1", "/").replace("~0", "~")
        try:
            if isinstance(node, list):
                node = node[int(tok)]
            elif isinstance(node, dict):
                node = node[tok]
            else:
                raise KeyError(tok)
        except (KeyError, IndexError, ValueError):
            raise ResolveError(
                "pointer", f"{name}#{pointer} 走不到（卡在 {tok!r}）"
            ) from None
    if not isinstance(node, str):
        raise ResolveError(
            "type", f"{name}#{pointer} 不是字符串，是 {type(node).__name__}"
        )
    return node


def resolve(base: Path, target: str) -> str:
    from .parse import split_target

    path_s, pointer = split_target(target)
    path = (base / path_s).resolve()
    if base.resolve() not in path.parents and path != base.resolve():
        raise ResolveError("missing", f"{path_s} 跑到出处目录外面了")
    text = _load(path)
    if pointer:
        return _walk_json(text, pointer, path.name)
    return text


@dataclass
class Match:
    ok: bool
    detail: str = ""
    spans: int = 0


def compare(quote: str, source: str) -> Match:
    """逐字比对。带省略号时按段查，且必须保持先后顺序。"""
    hay = normalize(source)
    segs = segment(quote)
    if not segs:
        return Match(False, "引用是空的")
    pos, spans = 0, 0
    for i, seg in enumerate(segs, 1):
        needle = normalize(seg)
        if not needle:
            continue
        at = hay.find(needle, pos)
        if at < 0:
            anywhere = hay.find(needle)
            if anywhere >= 0:
                return Match(
                    False, f"第 {i} 段顺序不对（原文在 {anywhere}，应在 {pos} 之后）"
                )
            return Match(False, f"第 {i} 段在原文里找不到: {needle[:40]!r}")
        pos = at + len(needle)
        spans += 1
    return Match(True, f"{spans} 段全部命中", spans)
