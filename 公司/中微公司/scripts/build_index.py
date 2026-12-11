#!/usr/bin/env python3
"""把 manifest.jsonl 汇总成给人看的 index.md 和给机器用的 announcements.csv / summary.json。

适用于 A 股（巨潮资讯网 CNINFO）披露档案。

用法：
    python3 scripts/build_index.py
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter, OrderedDict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from zhconv import t2s  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "公告"
MANIFEST = DATA / "manifest.jsonl"
CSV = DATA / "announcements.csv"
INDEX = ROOT / "index.md"

EXCHANGE_SUFFIX = {
    "SSE": "SH", "SH": "SH",
    "SZSE": "SZ", "SZ": "SZ",
    "BSE": "BJ", "BJ": "BJ",
    "HKEX": "HK", "HK": "HK",
}

# (主题, 一句话说明, 判定函数)  —— 顺序即优先级
THEMES: list[tuple[str, str, object]] = [
    ("业绩与财报",
     "经营成绩：年报、半年报、一季报/三季报、业绩快报/预告及业绩说明会",
     lambda c, t, title: c in ("定期报告", "业绩预告与快报")
     or any(k in title for k in ("年度报告", "半年度报告", "季度报告", "业绩快报", "业绩预告", "业绩说明会", "财务报告", "审计报告"))),
    ("融资与股本运作",
     "回购、增减持、限售股解禁、定增/发行股份、可转债、募集资金、权益分派",
     lambda c, t, title: c == "股本与资本运作"
     or any(k in title for k in ("回购", "减持", "增持", "限售股", "可转债", "配股", "向特定对象发行", "发行股份", "募集资金", "权益分派", "分红", "资本公积"))),
    ("股权激励",
     "限制性股票、股票期权激励计划的授予、归属、作废与员工持股计划",
     lambda c, t, title: c == "股权激励"
     or any(k in title for k in ("股权激励", "限制性股票", "股票期权", "员工持股"))),
    ("重大交易与关联",
     "并购重组、对外投资、关联交易、担保与重大合同",
     lambda c, t, title: c == "重大交易与关联"
     or any(k in title for k in ("关联交易", "担保", "对外投资", "收购", "购买资产", "重大合同"))),
    ("股东会与治理",
     "股东大会/股东会、董事会/监事会决议、公司章程、董监高变动与治理制度",
     lambda c, t, title: c == "公司治理"
     or any(k in title for k in ("股东大会", "股东会", "董事会", "监事会", "章程", "独立董事", "高级管理人员", "董事", "提质增效"))),
    ("中介意见与监管",
     "保荐机构核查意见、律师法律意见书、交易所问询函及专项鉴证说明",
     lambda c, t, title: c == "中介意见与监管"
     or any(k in title for k in ("核查意见", "法律意见书", "专项说明", "鉴证报告", "问询函", "监管"))),
    ("其他公告",
     "上述之外的日常经营、荣誉资质、诉讼仲裁与杂项披露",
     lambda c, t, title: True),
]


def format_code(profile: dict) -> str:
    ex = str(profile.get("exchange", "SSE")).upper()
    suffix = EXCHANGE_SUFFIX.get(ex, "SH")
    return f"{profile['code']}.{suffix}"


def classify(row: dict) -> tuple[str, str]:
    cat = row["category"]
    tags = " ".join(row.get("tags") or [])
    title = row["title_zh"] or row["title_en"]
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
                "title_zh": r["title_zh"], "title_hans": t2s(r["title_zh"]),
                "title_en": r["title_en"],
                "pages": local.get("pages") or md.get("pages") or "",
                "bytes": local.get("bytes") or "",
                "pdf": local.get("pdf") or "",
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
        g.sort(key=lambda r: r["datetime"], reverse=True)

    by_year = Counter(r["date"][:4] for r in rows)
    total_bytes = sum((r.get("local") or {}).get("bytes") or 0 for r in rows)
    total_pages = sum((r.get("markdown") or {}).get("pages") or 0 for r in rows)
    md_ok = sum(1 for r in rows if (r.get("markdown") or {}).get("path"))
    first, last = rows[0], rows[-1]

    company = json.loads((ROOT / "公司.json").read_text(encoding="utf-8"))
    full_code = format_code(company)

    L: list[str] = []
    a = L.append
    a(f"# {company['name_hans']}（{full_code}）公告索引")
    a("")
    a("> 自动生成，请勿手改：`python3 scripts/build_index.py`。"
      "人工结论请写在本目录的 `README.md` / `AGENTS.md` / 笔记里，不要改这里。")
    a("")
    a(f"- 覆盖区间：**{first['date']} ~ {last['date']}**（共 **{len(rows)}** 条披露记录）")
    n_unavail = sum(1 for r in rows if (r.get("local") or {}).get("unavailable"))
    unavail_note = f"（另有 {n_unavail} 条非 PDF 或无附件）" if n_unavail else ""
    a(f"- 原件 {len(rows) - n_unavail} 条 / {total_bytes/1048576:.0f}MB{unavail_note}；Markdown **{md_ok}** 篇 / {total_pages} 页")
    a(f"- 按年份：{'、'.join(f'{y} 年 {n} 条' for y, n in sorted(by_year.items()))}")
    a("- 数据源：巨潮资讯网（CNINFO）· 抓取规格与已知限制见 `docs/公告来源research.md`")
    a("")
    a("## 目录怎么用")
    a("")
    a("| 你是 | 从哪进 |")
    a("| --- | --- |")
    a("| 人，想横扫一遍 | 本文件的「按主题」表格，点 `MD` 看转换稿、点 `pdf` 看巨潮官方 PDF |")
    a("| Agent，要精确找 | 先读 `AGENTS.md`；用 `scripts/query.py` 定位；结构化字段在 `公告/manifest.jsonl` 与 `公告/announcements.csv` |")
    a("| 要读全文 | `公告/markdown/<年>/<MMDD>_<id>_<标题>.md`，正文按页带 `<!-- page: N -->` 标记 |")
    a("")
    a("## 分类口径")
    a("")
    a("| 主题 | 说明 | 条数 |")
    a("| --- | --- | --- |")
    for name, desc, _ in THEMES:
        a(f"| [{name}](#{name}) | {desc} | {len(groups[name])} |")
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
        a("| 日期 | 标题 | 类别 | 页 | 原文 | MD |")
        a("| --- | --- | --- | --- | --- | --- |")
        for r in g:
            local = r.get("local") or {}
            ttl = (r["title_zh"] or r["title_en"]).replace("\n", " ").strip()
            md = r.get("markdown") or {}
            tags = "；".join(r.get("tags") or []) or r["category"]
            pages = (r.get("markdown") or {}).get("pages") or local.get("pages") or ""
            note = "（" + local["note"] + "）" if local.get("unavailable") else ""
            src = link("公告/" + local["pdf"], "pdf") if local.get("pdf") else \
                (f"[巨潮]({r['url_zh']})" if r["url_zh"] else "—")
            a(f"| {r['date']} | {ttl}{note} | {tags} | {pages} | "
              f"{src} | {link(md.get('path') and '公告/' + md['path'], 'md')} |")
        a("")
    a("## 全部条目（按时间倒序，纯清单）")
    a("")
    a("| 日期 | 时间 | 标题 | 类别 | 主题 | id |")
    a("| --- | --- | --- | --- | --- | --- |")
    for r in sorted(rows, key=lambda r: r["datetime"], reverse=True):
        ttl = (r["title_zh"] or r["title_en"]).replace("\n", " ").strip()
        a(f"| {r['date']} | {r['time']} | {ttl} | "
          f"{r['category']} | {r['theme']} | `{r['id']}` |")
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
    print(f"index.md：{len(rows)} 条 / {sum(len(v) for v in groups.values())} 行")
    for k, v in groups.items():
        print(f"  {len(v):>3}  {k}")
    print(f"CSV -> {CSV.relative_to(ROOT)}；summary -> {(DATA / 'summary.json').relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
