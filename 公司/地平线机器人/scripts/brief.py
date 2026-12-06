#!/usr/bin/env python3
"""材料定位器：给定一家公司，把「归档里的新事实」和「我们已有的结论」摆到一张纸上。

这不是检索工具，是分析的第一步：先看清手里有什么，再决定读哪几篇、分析什么。
输出四段（也是 skill `company-brief` 的第①步）：

1. **身份**——代码、上市日、架构、总股本级别（读 公司.json）
2. **披露面**——归档规模；时间窗内「会改变逻辑」的事件（业绩/盈警、融资、股本、治理），
   月报表和翌日披露只计数不占位
3. **本地材料**——`notes/` 里提到这家公司的文件，按「结论/数据/原料」分桶，带日期与标题
4. **上次结论**——`笔记/` 里的快照日期，没有就退回最新一篇分析型笔记

用法：
    python3 scripts/brief.py                  # 当前公司，默认看最近 365 天
    python3 scripts/brief.py --days 90        # 只看最近三个月
    python3 scripts/brief.py --company 09660  # 多公司时指定
    python3 scripts/brief.py --json           # 结构化，给 agent 或其他脚本
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]          # 投资/公司/<公司>
REPO = ROOT.parents[2]                              # 仓库根
DATA = ROOT / "公告"
MANIFEST = DATA / "manifest.jsonl"
NOTES_DIR = ROOT / "笔记"

# 这些披露不改变投资逻辑，只计数（不然一个月的回购会把时间线淹掉）
NOISE_CATEGORIES = {"月報表", "翌日披露報表", "委任代表表格"}
# 影响判断的主题优先级：越靠前越该先读
PRIORITY = ["业绩与财报", "融资与股本运作", "股权激励", "关联交易", "股东会与通函",
            "治理与合规", "上市与招股文件", "其他公告", "股本结构月报"]


def load_profile(company: str | None) -> tuple[Path, dict]:
    hits = []
    for p in (REPO / "投资" / "公司").glob("*/公司.json"):
        c = json.loads(p.read_text(encoding="utf-8"))
        if company and company not in (c.get("code"), c.get("name_zh"), c.get("name_hans")):
            continue
        hits.append((p.parent, c))
    if not hits:
        raise SystemExit(f"投资/公司/ 下没有匹配 {company or '(唯一)'} 的公司；先用 fetch_manifest.py 建库")
    if len(hits) > 1:
        names = "、".join(f"{c['name_hans']}({c['code']})" for _, c in hits)
        raise SystemExit(f"有多家公司匹配：{names}；用 --company 指定")
    return hits[0]


def archive_section(prof: dict, days: int) -> dict:
    rows = [json.loads(l) for l in MANIFEST.read_text(encoding="utf-8").splitlines() if l.strip()]
    sys.path.insert(0, str(ROOT / "scripts"))
    from build_index import classify           # 主题归并只有一份定义

    for r in rows:
        r["theme"] = classify(r)[0]
    since = (date.today() - timedelta(days=days)).isoformat()
    window = [r for r in rows if r["date"] >= since]
    events = [r for r in window if r["category"] not in NOISE_CATEGORIES]
    events.sort(key=lambda r: (PRIORITY.index(r["theme"]), r["date"]), reverse=False)
    events = sorted(events, key=lambda r: r["date"], reverse=True)
    return {
        "total": len(rows),
        "range": [rows[0]["date"], rows[-1]["date"]],
        "pages": sum((r.get("markdown") or {}).get("pages") or 0 for r in rows),
        "window_days": days,
        "window_count": len(window),
        "noise_count": len(window) - len(events),
        "events": [{"date": r["date"], "id": r["id"], "theme": r["theme"],
                    "category": r["category"], "tags": r["tags"],
                    "title": (r["title_zh"] or r["title_en"]).replace("\n", " "),
                    "md": (r.get("markdown") or {}).get("path")} for r in events],
    }


FRONT = re.compile(r"^---\n(.*?)\n---", re.S)


def read_meta(path: Path) -> dict:
    try:
        head = path.read_text(encoding="utf-8", errors="replace")[:2000]
    except Exception:
        return {}
    meta: dict[str, str] = {}
    m = FRONT.search(head)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
    title = ""
    for line in head.splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
            break
    meta["title"] = title or path.stem
    return meta


def materials_section(prof: dict, limit: int = 8) -> dict:
    aliases = prof.get("aliases") or [prof["name_zh"], prof["name_hans"], "地平线"]
    pattern = "|".join(re.escape(a) for a in dict.fromkeys(aliases) if a)
    search_dirs = []
    if (REPO / "notes").is_dir():
        search_dirs.extend(d for d in (REPO / "notes").iterdir() if d.is_dir())
    for extra in (ROOT / "研报与专题", REPO / "projects"):
        if extra.is_dir():
            search_dirs.append(extra)
    files: list[Path] = []
    if shutil.which("rg") and search_dirs:
        cmd = ["rg", "-l", "--no-messages", "-e", pattern,
               "--glob", "*.md", "--glob", "!**/_raw/**", *[str(d) for d in search_dirs]]
        res = subprocess.run(cmd, capture_output=True, text=True)
        files = [Path(x) for x in res.stdout.splitlines() if x.strip()]
    else:
        for d in search_dirs:
            for p in d.rglob("*.md"):
                try:
                    if re.search(pattern, p.read_text(encoding="utf-8", errors="replace")):
                        files.append(p)
                except Exception:
                    pass

    buckets: dict[str, list[dict]] = {"结论": [], "数据": [], "原料": []}
    for p in files:
        meta = read_meta(p)
        ct = meta.get("content_type", "")
        rel = str(p.relative_to(REPO))
        title = meta["title"]
        when = meta.get("created_at") or meta.get("calendar_at") or ""
        try:
            body = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            body = ""
        mentions = len(re.findall(pattern, body))
        title_hit = bool(re.search(pattern, title))
        item = {"path": rel, "title": title[:60], "when": when[:10], "content_type": ct,
                "title_hit": title_hit, "mentions": mentions}
        # 只有标题点名这家公司的，才算「关于这家公司的材料」；正文顺带提到的一律算原料，
        # 否则雪球侧写、别人持仓、日报会把结论桶淹掉
        if not title_hit:
            if mentions >= 3:
                buckets["原料"].append(item)
            continue
        if re.search(r"序列|全量|记录|统计|推算|盘点|口径", title):
            buckets["数据"].append(item)
        elif ct == "synthesis" or re.search(r"解读|复盘|判断|观点|思考|关键问题", title):
            buckets["结论"].append(item)
        elif ct == "source_extract":
            # 原文/逐字稿/研报这类是素材，不是数据序列
            buckets["原料"].append(item)
        else:
            buckets["原料"].append(item)
    for k in buckets:
        buckets[k].sort(key=lambda x: (x["when"], x["mentions"]), reverse=True)
    return {"scanned": len(files), "counts": {k: len(v) for k, v in buckets.items()},
            "top": {k: v[:limit] for k, v in buckets.items()}}


def last_conclusion(materials: dict) -> dict:
    snaps = sorted(NOTES_DIR.glob("*.md")) if NOTES_DIR.is_dir() else []
    snaps = [p for p in snaps if p.name != "README.md"]
    if snaps:
        latest = max(snaps, key=lambda p: p.stat().st_mtime)
        return {"kind": "snapshot", "path": str(latest.relative_to(ROOT)), "when": ""}
    cands = materials["top"].get("结论") or []
    if cands:
        return {"kind": "note", "path": cands[0]["path"], "when": cands[0]["when"]}
    return {"kind": "none", "path": "", "when": ""}


def main() -> int:
    ap = argparse.ArgumentParser(description="公司材料定位")
    ap.add_argument("--company")
    ap.add_argument("--days", type=int, default=365)
    ap.add_argument("--limit", type=int, default=8)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    dir_, prof = load_profile(args.company)
    arch = archive_section(prof, args.days)
    mats = materials_section(prof, args.limit)
    last = last_conclusion(mats)
    out = {"company": prof, "dir": str(dir_.relative_to(REPO)), "archive": arch,
           "materials": mats, "last_conclusion": last}

    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    suffix = {"HKEX": "HK", "SSE": "SH", "SZSE": "SZ"}.get(prof["exchange"], prof["exchange"])
    print(f"# {prof['name_hans']}（{prof['code']}.{suffix}）材料定位\n")
    print(f"上市 {prof.get('listing_date', '?')} · {prof.get('industry', '')}")
    print(f"目录 `{out['dir']}` · 网站 {prof.get('website', '')}\n")

    print(f"## 披露面：{arch['total']} 条（{arch['range'][0]} ~ {arch['range'][1]}，"
          f"共 {arch['pages']} 页 Markdown）")
    print(f"最近 {arch['window_days']} 天 {arch['window_count']} 条，"
          f"其中需阅读的 {len(arch['events'])} 条、可略过的 {arch['noise_count']} 条（月报/翌日披露）\n")
    for e in arch["events"]:
        tags = "、".join(e["tags"]) or e["category"]
        print(f"- {e['date']} [{tags}] {e['title'][:52]}  （id {e['id']}）")
    print()

    print(f"## 本地材料：{mats['scanned']} 个文件提到这家公司")
    for k in ("结论", "数据", "原料"):
        items = mats["top"][k]
        print(f"\n### {k}（共 {mats['counts'][k]}，列前 {len(items)}）")
        for it in items:
            print(f"- {it['when']} {it['title']}  `{it['path']}`")
    print()
    kind = {"snapshot": "上次快照", "note": "最近一篇分析", "none": "无"}[last["kind"]]
    print(f"## 上次结论：{kind}  {last['path'] or '（没有历史结论，这次是基线）'}")
    print("\n下一步：读上面「结论/数据」桶里与本次问题相关的 2–4 篇，再用 query.py 补增量。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
