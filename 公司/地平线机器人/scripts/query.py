#!/usr/bin/env python3
"""定位工具：不打开 107 个文件也能找到那条公告。

agent 的常规用法（都在 投资/公司/地平线机器人 下跑）：

    python3 scripts/query.py --stats                       # 先看有什么
    python3 scripts/query.py --theme 业绩与财报             # 按主题
    python3 scripts/query.py --tag 配售 --since 2025-09-01  # 按港交所标签 + 时间
    python3 scripts/query.py --grep 回购                    # 全文检索，简体也能命中繁体
    python3 scripts/query.py --grep 禁售期 --context 2      # 带上下文
    python3 scripts/query.py --id 12308381 --show           # 看某一条的 Markdown
    python3 scripts/query.py --id 12308381 --path           # 只要路径，喂给 read/rg

输出默认是表格；`--json` 给结构化结果。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_index import classify     # noqa: E402  （主题归并规则只有一份，在 build_index.THEMES）
from zhconv import s2t_regex, t2s    # noqa: E402

ROOT = HERE.parent
DATA = ROOT / "公告"
MD = DATA / "markdown"
MANIFEST = DATA / "manifest.jsonl"
PAGE_MARK = re.compile(r"<!-- page: (\d+) -->")


def load() -> list[dict]:
    rows = [json.loads(l) for l in MANIFEST.read_text(encoding="utf-8").splitlines() if l.strip()]
    for r in rows:                       # theme 是派生字段：跟 THEMES 规则走，不落进 manifest
        r["theme"], r["theme_desc"] = classify(r)
    return rows


def md_path(row: dict) -> Path | None:
    p = (row.get("markdown") or {}).get("path")
    return (DATA / p) if p else None


def brief(row: dict) -> str:
    title = (row["title_zh"] or row["title_en"]).replace("\n", " ")
    md = (row.get("markdown") or {}).get("path") or "—"
    return (f"{row['date']}  {row['id']:<9} {row['theme']:<9} "
            f"{(row.get('markdown') or {}).get('pages') or '—':>4}p  {title[:44]:<44} {md}")


def print_rows(rows: list[dict], json_out: bool) -> None:
    if json_out:
        print(json.dumps([{k: r.get(k) for k in
                           ("id", "date", "time", "theme", "category", "tags", "title_zh",
                            "title_en", "markdown", "url_zh")} for r in rows],
                         ensure_ascii=False, indent=2))
        return
    if not rows:
        print("（没有匹配的公告）")
        return
    print(f"{'日期':<10}  {'id':<9} {'主题':<9} {'页':>5}  {'标题':<44} Markdown")
    for r in rows:
        print(brief(r))
    print(f"\n共 {len(rows)} 条")


def grep(rows: list[dict], pattern: str, ctx: int, limit: int) -> None:
    rx = s2t_regex(pattern, re.IGNORECASE)
    hits = 0
    for row in rows:
        p = md_path(row)
        if not p or not p.exists():
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        pages = PAGE_MARK.split(text)          # ['前言', '1', '正文1', '2', ...]
        found = []
        for i in range(1, len(pages), 2):
            page_no, body = pages[i], pages[i + 1]
            lines = body.split("\n")
            for j, ln in enumerate(lines):
                # 原文里 `**加粗**` 会插在词语中间，匹配时把标记去掉再看一眼
                if rx.search(ln) or rx.search(ln.replace("**", "")):
                    lo, hi = max(0, j - ctx), min(len(lines), j + ctx + 1)
                    snippet = "\n".join("      " + x.strip() for x in lines[lo:hi] if x.strip())
                    found.append((int(page_no), snippet))
                    if len(found) >= limit:
                        break
            if len(found) >= limit:
                break
        if not found:
            continue
        hits += 1
        title = (row["title_zh"] or row["title_en"]).replace("\n", " ")
        print(f"\n## {row['date']} · {title}  [{row['id']}]")
        print(f"   {p.relative_to(ROOT)}")
        for page_no, snip in found:
            print(f"   --- 第 {page_no} 页 ---")
            print(snip)
    print(f"\n命中 {hits} 份公告（查询：{pattern} -> /{rx.pattern}/）")
    if not hits:
        print("提示：公告原文是繁体，本工具已自动做简繁扩展；换更短的关键词可能更有效，"
              "或先用 --theme / --tag 缩小范围。")


def main() -> int:
    ap = argparse.ArgumentParser(description="地平线公告定位工具")
    ap.add_argument("--stats", action="store_true", help="概览统计")
    ap.add_argument("--theme", help="按主题过滤（如 业绩与财报）")
    ap.add_argument("--category", help="按港交所类别过滤（如 月報表）")
    ap.add_argument("--tag", help="按港交所子标签过滤（如 配售）")
    ap.add_argument("--since", help="起始日期 YYYY-MM-DD")
    ap.add_argument("--until", help="结束日期 YYYY-MM-DD")
    ap.add_argument("--id", help="按披露易 NEWS_ID（可前缀）")
    ap.add_argument("--grep", help="在 Markdown 全文里检索（简繁自动扩展）")
    ap.add_argument("--context", type=int, default=1, help="grep 上下文行数，默认 1")
    ap.add_argument("--hits", type=int, default=3, help="每份文件最多报几处命中，默认 3")
    ap.add_argument("--show", action="store_true", help="配合 --id 打印 Markdown 全文")
    ap.add_argument("--path", action="store_true", help="只打印 Markdown 路径")
    ap.add_argument("--limit", type=int, default=0, help="限制条数")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    rows = load()
    rows.sort(key=lambda r: r["datetime"], reverse=True)

    if args.id:
        sel = [r for r in rows if r["id"].startswith(args.id)]
        if not sel:
            print(f"没有 id 以 {args.id} 开头的公告", file=sys.stderr)
            return 1
        row = sel[0]
        p = md_path(row)
        if args.path:
            print(p if p else "")
        elif args.show:
            print(f"# {row['title_zh'] or row['title_en']}")
            print(f"# {row['date']} {row['time']} · {row['category']} · {row['theme']}")
            print(f"# 原文 {row['url_zh'] or row['url_en']}\n")
            print(p.read_text(encoding="utf-8") if p and p.exists() else "（无 Markdown）")
        else:
            print(brief(row))
            print(f"  tags: {'; '.join(row['tags']) or '—'}")
            print(f"  Markdown: {p}")
            print(f"  原文: {row['url_zh'] or row['url_en']}")
        return 0

    if args.stats:
        by_theme: dict[str, int] = {}
        by_year: dict[str, int] = {}
        for r in rows:
            by_theme[r["theme"]] = by_theme.get(r["theme"], 0) + 1
            by_year[r["date"][:4]] = by_year.get(r["date"][:4], 0) + 1
        if args.json:
            print(json.dumps({"total": len(rows), "by_theme": by_theme, "by_year": by_year},
                             ensure_ascii=False, indent=2))
            return 0
        print(f"共 {len(rows)} 条公告（{rows[-1]['date']} ~ {rows[0]['date']}）")
        print("\n按主题：")
        for k, v in sorted(by_theme.items(), key=lambda kv: -kv[1]):
            print(f"  {v:>3}  {k}")
        print("\n按年份：")
        for k, v in sorted(by_year.items()):
            print(f"  {v:>3}  {k}")
        print("\n标签（港交所子标签）分布：")
        tags: dict[str, int] = {}
        for r in rows:
            for t in r["tags"]:
                tags[t] = tags.get(t, 0) + 1
        for k, v in sorted(tags.items(), key=lambda kv: -kv[1]):
            print(f"  {v:>3}  {k}")
        return 0

    sel = rows
    if args.theme:
        sel = [r for r in sel if args.theme in r["theme"]]
    if args.category:
        sel = [r for r in sel if args.category in r["category"]]
    if args.tag:
        sel = [r for r in sel if any(args.tag in t for t in r["tags"])]
    if args.since:
        sel = [r for r in sel if r["date"] >= args.since]
    if args.until:
        sel = [r for r in sel if r["date"] <= args.until]
    if args.limit:
        sel = sel[: args.limit]

    if args.grep:
        grep(sel, args.grep, args.context, args.hits)
    else:
        print_rows(sel, args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
