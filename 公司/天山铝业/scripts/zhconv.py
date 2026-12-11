#!/usr/bin/env python3
"""简繁对照小工具：让「简体查询」能命中「繁体原文」。

港股公告是繁体，用户的提问通常是简体（「回购」「业绩」「可转债」）。这里只用
opencc 的单字表做两件事，不引入运行时依赖：

- ``s2t_regex(text)``：把简体查询转成正则，每个简体字展开成它的繁体变体字符类，
  于是「回购」-> ``回[購购]``，能同时命中「購回」和「回购」。
- ``t2s(text)``：繁体转简体，用于在索引里并列「简体标题」，方便扫读。

词表 ``t2s_map.json`` 由 opencc（Apache-2.0）的 STCharacters/TSCharacters 单字表
生成，已随脚本一起提交，离线可用；需要重新生成时运行 :func:`build_map`。
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

MAP_PATH = Path(__file__).with_name("t2s_map.json")


@lru_cache(maxsize=1)
def _maps() -> tuple[dict[str, str], dict[str, str]]:
    d = json.loads(MAP_PATH.read_text(encoding="utf-8"))
    return d["s2t"], d["t2s"]


def t2s(text: str) -> str:
    t2s_map = _maps()[1]
    return "".join(t2s_map.get(ch, ch) for ch in text)


def s2t_regex(text: str, flags: int = 0) -> re.Pattern:
    """简体（或混合）查询 -> 能匹配繁体原文的正则。"""
    s2t, _ = _maps()
    parts = []
    for ch in text:
        variants = s2t.get(ch)
        if variants and ch not in variants:
            chars = "".join(dict.fromkeys(ch + variants))
            parts.append("[" + re.escape(chars) + "]")
        else:
            parts.append(re.escape(ch))
    return re.compile("".join(parts), flags)


def build_map(dict_dir: str | Path, out: Path = MAP_PATH) -> None:
    """从 opencc 的 dictionary 目录重建 t2s_map.json（维护用）。"""
    d = Path(dict_dir)
    s2t, t2s = {}, {}
    for line in (d / "STCharacters.txt").read_text(encoding="utf-8").splitlines():
        if "\t" not in line:
            continue
        k, v = line.split("\t", 1)
        variants = v.split()
        if len(k) == 1 and variants and variants != [k]:
            s2t[k] = "".join(variants)
    for line in (d / "TSCharacters.txt").read_text(encoding="utf-8").splitlines():
        if "\t" not in line:
            continue
        k, v = line.split("\t", 1)
        if len(k) == 1:
            t2s[k] = v.split()[0]
    out.write_text(json.dumps({
        "_source": "opencc (Apache-2.0) STCharacters.txt / TSCharacters.txt，单字表",
        "_usage": "s2t: 简体字 -> 繁体变体；t2s: 繁体字 -> 简体",
        "s2t": s2t, "t2s": t2s,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    print(t2s("股份購回、中期業績、可轉換債券"))
    print(s2t_regex("回购").pattern, "->",
          bool(s2t_regex("回购").search("本公司於市場上購回股份")))
