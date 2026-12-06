#!/usr/bin/env python3
"""把 manifest.jsonl 汇总成给人看的 index.md 和给机器用的 announcements.csv。

分类口径（两级，都可回溯到港交所原文）：
- **类别**（category）：港交所自己的文件大类（公告及通告 / 月報表 / 翌日披露報表 / 財務報表…）
- **主题**（theme）：按投资研究的视角把上面的类别 + 港交所子标签归并成 10 组，
  规则见 ``THEMES``，每条都能从「标签」列反查，不做人工判断。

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

# (主题, 一句话说明, 判定函数)  —— 顺序即优先级
THEMES: list[tuple[str, str, object]] = [
    ("业绩与财报",
     "经营成绩：年报/中报、中期与末期业绩公告、盈利警告",
     lambda c, t, title: c == "財務報表/環境、社會及管治資料"
     or "業績" in t or "盈利警告" in t),
    ("融资与股本运作",
     "配售、可转债、转股、证券条款修改、股份回购",
     lambda c, t, title: c == "翌日披露報表"
     or any(k in t for k in ("配售", "發行可轉換證券", "轉換證券", "更改證券條款", "股份購回"))),
    ("股本结构月报",
     "每月证券变动月报表：法定/已发行股本、期权、可转债存量",
     lambda c, t, title: c == "月報表"),
    ("股权激励",
     "首次公开发售后的股份激励计划授出与归属",
     lambda c, t, title: "股份計劃" in t),
    ("股东会与通函",
     "股东周年大会通告与结果、通函、回购授权说明函件、代表委任表格",
     lambda c, t, title: c in ("通函", "委任代表表格")
     or any(k in t for k in ("股東周年大會", "股東特別大會", "暫停辦理過戶"))),
    ("治理与合规",
     "章程、董事名单与变更、董事会及委员会组成、注册地址、董事会会议日期",
     lambda c, t, title: c == "憲章文件"
     or any(k in t for k in ("董事名單", "委員會", "更換董事", "更改註冊地址", "董事會召開日期", "董事會會議"))),
    ("关联交易",
     "与控股股东/关联方的关连交易、持续关连交易",
     lambda c, t, title: "關連交易" in t),
    ("上市与招股文件",
     "招股章程、申请版本、聆讯后资料集、配发结果、章程类上市文件",
     lambda c, t, title: c in ("上市文件", "申請版本、整體協調人公告及聆訊後資料集",
                              "申請版本及聆訊後資料集",
                              "Application Proofs and Post Hearing Information Packs or PHIPs",
                              "展示文件")
     or "配發結果" in t),
    ("其他公告",
     "上述之外：致股东通讯安排、稳定价格结束、杂项披露",
     lambda c, t, title: True),
]


def classify(row: dict) -> tuple[str, str]:
    cat = row["category"]
    tags = " ".join(row.get("tags") or [])
    title = row["title_zh"] or row["title_en"]
    for name, desc, fn in THEMES:
        if fn(cat, tags, title):
            return name, desc
    return THEMES[-1][0], THEMES[-1][1]


def fmt_size(n: int | None) -> str:
    if not n:
        return "—"
    return f"{n/1048576:.1f}MB" if n >= 1048576 else f"{n/1024:.0f}KB"


def link(path: str | None, label: str) -> str:
    return f"[{label}]({path})" if path else "—"


def main() -> int:
    rows = [json.loads(l) for l in MANIFEST.read_text(encoding="utf-8").splitlines() if l.strip()]
    for r in rows:
        r["theme"], r["theme_desc"] = classify(r)

    # CSV：给脚本/表格软件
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
                "pdf": local.get("pdf") or (local.get("index") and str(Path(local["index"]).parent)) or "",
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

    L: list[str] = []
    a = L.append
    company = json.loads((ROOT / "公司.json").read_text(encoding="utf-8"))
    a(f"# {company['name_hans']}（{company['code']}.HK）公告索引")
    a("")
    a("> 自动生成，请勿手改：`python3 scripts/build_index.py`。"
      "人工结论请写在本目录的 `README.md` / `AGENTS.md` / 笔记里，不要改这里。")
    a("")
    a(f"- 覆盖区间：**{first['date']} ~ {last['date']}**（共 **{len(rows)}** 条披露记录）")
    n_unavail = sum(1 for r in rows if (r.get("local") or {}).get("unavailable"))
    a(f"- 原件 {len(rows) - n_unavail} 条 / {total_bytes/1048576:.0f}MB"
      f"（另有 {n_unavail} 条披露易已删除，只有占位页）；Markdown **{md_ok}** 篇 / {total_pages} 页")
    a(f"- 按年份：{'、'.join(f'{y} 年 {n} 条' for y, n in sorted(by_year.items()))}")
    a("- 数据源：香港交易所披露易（HKEXnews）· 抓取规格与已知限制见 `docs/公告来源research.md`")
    a("")
    a("## 目录怎么用")
    a("")
    a("| 你是 | 从哪进 |")
    a("| --- | --- |")
    a("| 人，想横扫一遍 | 本文件的「按主题」表格，点 `MD` 看转换稿、点 `原文` 看港交所 PDF |")
    a("| Agent，要精确找 | 先读 `AGENTS.md`；用 `scripts/query.py` 定位；结构化字段在 `公告/manifest.jsonl` 与 `公告/announcements.csv` |")
    a("| 要读全文 | `公告/markdown/<年>/<MMDD>_<id>_<标题>.md`，正文按页带 `<-- page: N -->` 标记 |")
    a("")
    a("## 分类口径")
    a("")
    a("两层分类，都能回到港交所原文，不做主观判断：")
    a("")
    a("- **类别**：港交所的文件大类（`公告及通告`、`月報表`、`翌日披露報表`、`財務報表/環境、社會及管治資料`、`通函`、`上市文件`…）")
    a(f"- **主题**：上面的大类 + 港交所子标签（如 `[配售]`、`[股份計劃]`）归并成的 {len(THEMES)} 组，"
      "规则写死在 `scripts/build_index.py` 的 `THEMES`（顺序即优先级）；`內幕消息` 是标签不是主题，"
      "带这个标签的公告按其实质内容归组")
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
        a("| 日期 | 标题 | 港交所标签 | 页 | 原文 | MD |")
        a("| --- | --- | --- | --- | --- | --- |")
        for r in g:
            local = r.get("local") or {}
            ttl = (r["title_zh"] or r["title_en"]).replace("\n", " ").strip()
            md = r.get("markdown") or {}
            tags = "；".join(r.get("tags") or []) or r["category"]
            pages = (r.get("markdown") or {}).get("pages") or local.get("pages") or ""
            note = "（" + local["note"] + "）" if local.get("unavailable") else ""
            src = link("公告/" + local["pdf"], "pdf") if local.get("pdf") else \
                (f"[披露易]({r['url_zh'] or r['url_en']})" if (r["url_zh"] or r["url_en"]) else "—")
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

    # 机器用的汇总
    profile = json.loads((ROOT / "公司.json").read_text(encoding="utf-8"))
    summary = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "stock": {"code": profile["code"] + ".HK", "name": profile["name_zh"],
                  "name_hans": profile["name_hans"], "name_en": profile["name_en"]},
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
