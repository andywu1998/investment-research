#!/usr/bin/env python3
"""把美股 SEC EDGAR manifest.jsonl 汇总为 index.md、announcements.csv 和 summary.json。"""
from __future__ import annotations

import csv
import json
from collections import Counter, OrderedDict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "公告"
MANIFEST = DATA / "manifest.jsonl"
CSV = DATA / "announcements.csv"
INDEX = ROOT / "index.md"

THEMES: list[tuple[str, str, object]] = [
    ("业绩与定期报告 (10-K / 10-Q / 20-F)",
     "Annual and quarterly SEC filings: 10-K, 10-Q, 20-F and amendments",
     lambda c, t, title: c.startswith(("10-K", "10-Q", "20-F"))),
    ("高管与大股东权益变动 (Form 3 / 4 / 5 / 144 / 13D / 13G)",
     "Insider ownership, executive sales/RSU vesting (Form 3/4/5), Rule 144 proposed sales, Schedule 13D/13G",
     lambda c, t, title: c in ("3", "3/A", "4", "4/A", "5", "5/A", "144", "144/A") or "13D" in c or "13G" in c),
    ("重大事项与业绩快讯 (8-K / 6-K)",
     "Current reports: earnings releases, material agreements, M&A, leadership updates",
     lambda c, t, title: c.startswith(("8-K", "6-K"))),
    ("股东大会与治理 (DEF 14A)",
     "Definitive proxy statements, board elections, executive compensation",
     lambda c, t, title: "14A" in c),
    ("其他 SEC 申报文件",
     "Registration statements (F-1 / F-1MEF) and other SEC filings",
     lambda c, t, title: True),
]


def classify(row: dict) -> tuple[str, str]:
    cat = row["category"]
    tags = " ".join(row.get("tags") or [])
    title = row["title_en"] or row["title_zh"]
    for name, desc, fn in THEMES:
        if fn(cat, tags, title):
            return name, desc
    return THEMES[-1][0], THEMES[-1][1]


def link(path: str | None, label: str) -> str:
    return f"[{label}]({path})" if path else "—"


def main() -> int:
    rows = [json.loads(l) for l in MANIFEST.read_text(encoding="utf-8").splitlines() if l.strip()]
    for r in rows:
        r["theme"], r["theme_desc"] = classify(r)

    cols = ["id", "date", "time", "theme", "category", "tags", "title_zh", "title_hans",
            "title_en", "pages", "bytes", "pdf", "markdown", "url_zh", "url_en", "note"]
    with CSV.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            local = r.get("local") or {}
            md = r.get("markdown") or {}
            w.writerow({
                "id": r["id"], "date": r["date"], "time": r["time"],
                "theme": r["theme"], "category": r["category"],
                "tags": "|".join(r.get("tags") or []),
                "title_zh": r["title_zh"], "title_hans": r["title_zh"],
                "title_en": r["title_en"],
                "pages": md.get("pages") or local.get("pages") or "",
                "bytes": local.get("bytes") or "",
                "pdf": local.get("html") or local.get("pdf") or "",
                "markdown": md.get("path") or "",
                "url_zh": r["url_zh"], "url_en": r["url_en"],
                "note": local.get("note", ""),
            })

    groups: "OrderedDict[str, list[dict]]" = OrderedDict()
    for name, desc, _ in THEMES:
        groups[name] = []
    for r in rows:
        groups[r["theme"]].append(r)
    for g in groups.values():
        g.sort(key=lambda r: (r["date"], r["id"]), reverse=True)

    by_year = Counter(r["date"][:4] for r in rows)
    total_bytes = sum((r.get("local") or {}).get("bytes") or 0 for r in rows)
    total_pages = sum((r.get("markdown") or {}).get("pages") or 0 for r in rows)
    md_ok = sum(1 for r in rows if (r.get("markdown") or {}).get("path"))
    first, last = rows[0], rows[-1]

    company = json.loads((ROOT / "公司.json").read_text(encoding="utf-8"))
    full_code = f"{company['code']}.US"

    L: list[str] = []
    a = L.append
    a(f"# {company['name_hans']}（{full_code}）SEC 公告索引")
    a("")
    a("> 自动生成，请勿手改：`python3 scripts/build_index.py`。保留 SEC 英文原文，不做翻译。")
    a("")
    a(f"- 覆盖区间：**{first['date']} ~ {last['date']}**（共 **{len(rows)}** 条核心 SEC 申报记录）")
    a(f"- 原件 {len(rows)} 份（HTML/XML/TXT） / {total_bytes/1048576:.1f}MB；Markdown **{md_ok}** 篇 / {total_pages} 节")
    a(f"- 按年份：{'、'.join(f'{y} 年 {n} 条' for y, n in sorted(by_year.items()))}")
    a(f"- 数据源：美国 SEC EDGAR（CIK `{company.get('sec_cik', '')}`）· 详见 `docs/公告来源research.md`")
    a("")
    a("## 分类汇总")
    a("")
    a("| 主题 | 说明 | 条数 |")
    a("| --- | --- | --- |")
    for name, desc, _ in THEMES:
        a(f"| {name} | {desc} | {len(groups[name])} |")
    a("")
    a("## 按主题")
    a("")
    for name, desc, _ in THEMES:
        g = groups[name]
        if not g:
            continue
        a(f"### {name}")
        a("")
        a(f"_{desc}_（{len(g)} 条）")
        a("")
        a("| 日期 | Form | 标题（英文原文） | 节数 | 原文 | MD |")
        a("| --- | --- | --- | --- | --- | --- |")
        for r in g:
            local = r.get("local") or {}
            md = r.get("markdown") or {}
            ttl = (r["title_en"] or r["title_zh"]).replace("\n", " ").strip()
            pages = md.get("pages") or ""
            src = link("公告/" + local["html"], "SEC") if local.get("html") else \
                (f"[SEC]({r['url_en']})" if r["url_en"] else "—")
            a(f"| {r['date']} | `{r['category']}` | {ttl} | {pages} | "
              f"{src} | {link(md.get('path') and '公告/' + md['path'], 'md')} |")
        a("")
    INDEX.write_text("\n".join(L) + "\n", encoding="utf-8")

    summary = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "stock": {"code": full_code, "name": company["name_zh"],
                  "name_hans": company["name_hans"], "name_en": company["name_en"]},
        "records": len(rows),
        "date_range": [first["date"], last["date"]],
        "by_year": dict(sorted(by_year.items())),
        "by_theme": {k: len(v) for k, v in groups.items()},
        "by_category": dict(Counter(r["category"] for r in rows).most_common()),
        "bytes": total_bytes,
        "pages": total_pages,
        "markdown_converted": md_ok,
    }
    (DATA / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                       encoding="utf-8")
    print(f"index.md：{len(rows)} 条；CSV -> {CSV.relative_to(ROOT)}；summary -> {(DATA / 'summary.json').relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
