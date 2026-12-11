#!/usr/bin/env python3
"""一键初始化新的美股跟踪公司目录（SEC EDGAR，保留英文原文），并可选执行全量建库流水线。

用法：
    python3 scripts/add_us_company.py --code NVDA --name 英伟达 --from 2025-01-01 --run
    python3 scripts/add_us_company.py --code GOOGL --name 谷歌 --from 2025-01-01 --run
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

INVEST_ROOT = Path(__file__).resolve().parents[1]
COMPANIES_DIR = INVEST_ROOT / "公司"
TEMPLATES_DIR = INVEST_ROOT / "scripts" / "us_templates"
SEC_UA = "AndyWuResearch andywu1998@gmail.com"


def sec_get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": SEC_UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def resolve_sec_meta(code: str) -> tuple[str, dict]:
    tickers = sec_get_json("https://www.sec.gov/files/company_tickers.json")
    sym = code.upper().strip()
    hit = next((v for v in tickers.values() if str(v.get("ticker", "")).upper() == sym), None)
    if not hit:
        raise SystemExit(f"SEC EDGAR 查不到美股代码：{code}")
    cik = str(hit["cik_str"]).zfill(10)
    sub = sec_get_json(f"https://data.sec.gov/submissions/CIK{cik}.json")
    return cik, sub


def update_root_readme() -> None:
    readme = INVEST_ROOT / "README.md"
    if not readme.exists():
        return
    text = readme.read_text(encoding="utf-8")
    start_tag = "<!-- AUTO-INDEX:START -->"
    end_tag = "<!-- AUTO-INDEX:END -->"
    if start_tag not in text or end_tag not in text:
        return

    suffix_map = {
        "SSE": "SH", "SH": "SH", "SZSE": "SZ", "SZ": "SZ", "BSE": "BJ", "BJ": "BJ",
        "NASDAQ": "US", "NYSE": "US", "AMEX": "US", "US": "US",
        "HKEX": "HK", "HK": "HK",
    }
    rows = []
    for d in sorted(COMPANIES_DIR.iterdir(), key=lambda p: p.name):
        if not d.is_dir() or d.name.startswith("."):
            continue
        prof_path = d / "公司.json"
        if not prof_path.exists():
            continue
        prof = json.loads(prof_path.read_text(encoding="utf-8"))
        ex = str(prof.get("exchange", "HKEX")).upper()
        sfx = suffix_map.get(ex, "HK")
        full_code = f"{prof['code']}.{sfx}"
        rows.append(
            f"| [{d.name}](./公司/{d.name}/README.md) | `{full_code}` | "
            f"[自研笔记](./公司/{d.name}/笔记/README.md) · "
            f"[研报与专题](./公司/{d.name}/研报与专题/README.md) · "
            f"[公告索引](./公司/{d.name}/index.md) |"
        )

    table = "\n".join([
        start_tag,
        "| 公司 | 股票代码 | 核心入口 |",
        "| --- | --- | --- |",
        *rows,
        end_tag,
    ])
    new_text = re.sub(rf"{re.escape(start_tag)}.*?{re.escape(end_tag)}", table, text, flags=re.S)
    readme.write_text(new_text, encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description="初始化美股跟踪公司（SEC EDGAR）")
    ap.add_argument("--code", required=True, help="美股 Ticker，如 NVDA、GOOGL")
    ap.add_argument("--name", required=True, help="目录名 / 中文简称，如 英伟达、谷歌")
    ap.add_argument("--industry", default="", help="所属行业（可选）")
    ap.add_argument("--website", default="", help="公司官网（可选）")
    ap.add_argument("--from", dest="date_from", default="2025-01-01", help="首次抓取起始日期")
    ap.add_argument("--run", action="store_true", help="初始化后立即执行抓取/下载/转换/自检/建索引")
    args = ap.parse_args()

    code = args.code.upper().strip()
    name = args.name.strip()
    cik, sub = resolve_sec_meta(code)
    name_en = (sub.get("name") or code).strip()
    exchanges = sub.get("exchanges") or []
    ex_raw = str(exchanges[0] if exchanges else "NASDAQ").upper()
    exchange = "NYSE" if "NYSE" in ex_raw else ("AMEX" if "AMEX" in ex_raw else "NASDAQ")
    full_code = f"{code}.US"

    comp_dir = COMPANIES_DIR / name
    scripts_dir = comp_dir / "scripts"
    docs_dir = comp_dir / "docs"
    notes_dir = comp_dir / "笔记"
    research_dir = comp_dir / "研报与专题"
    ann_dir = comp_dir / "公告"

    for d in (scripts_dir, docs_dir, notes_dir, research_dir, ann_dir):
        d.mkdir(parents=True, exist_ok=True)

    for src in TEMPLATES_DIR.iterdir():
        if src.is_file():
            shutil.copy2(src, scripts_dir / src.name)

    profile_path = comp_dir / "公司.json"
    if not profile_path.exists():
        profile = {
            "name_zh": name,
            "name_hans": name,
            "name_en": name_en,
            "code": code,
            "exchange": exchange,
            "sec_cik": cik,
            "industry": args.industry or (sub.get("sicDescription") or ""),
            "website": args.website or (sub.get("website") or ""),
            "ir_page": args.website or (sub.get("investorWebsite") or ""),
            "notes": f"美股（{full_code} / {exchange}）。SEC EDGAR CIK={cik}。默认收录 {args.date_from} 至今的核心 SEC 申报文件（10-K/10-Q/8-K/DEF 14A），保留英文原文。",
            "aliases": [x for x in [name, code, full_code, name_en] if x],
        }
        profile_path.write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    fin_path = comp_dir / "财务口径.json"
    if not fin_path.exists():
        fin = {
            "_note": "财务口径的唯一出处：scripts/valuation.py 只读这里。数字全部取自 SEC 官方 10-K / 10-Q，单位亿美元（USD 100M）。",
            "currency": "USD",
            "unit": "亿美元",
            "revenue": {},
            "ttm": {
                "formula": "最新年报(10-K) − 上年同期累计(10-Q) + 本期累计(10-Q)",
                "fy": "",
                "current": "",
                "prior": "",
            },
            "sources": {},
            "comparability": "",
        }
        fin_path.write_text(json.dumps(fin, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    slug_id = re.sub(r"[^a-z0-9]+", "_", code.lower())
    readme_path = comp_dir / "README.md"
    if not readme_path.exists():
        readme_path.write_text(f"""---
doc_id: doc_inv_{slug_id}_portal_readme
title: {name}（{full_code}）研究与披露档案
summary: {name}（{name_en}）自研笔记、研报与专题及美国 SEC EDGAR 官方公告英文原文索引总览。
wiki:
  sync: true
  order: 0
---

# {name}（{full_code}）

美股「{name} / {name_en}」研究与披露双环档案：精读环（`笔记/`、`研报与专题/`、`index.md`）同步至公开研究站；底稿环（`公告/` SEC EDGAR 官方英文原件与 Markdown 转换稿，不做翻译）留本地检索与站内直读。

<!-- AUTO-INDEX:START -->
| 入口 | 内容说明 |
| --- | --- |
| [`笔记/README.md`](./笔记/README.md) | 自研快照、业务拆解与估值跟踪 |
| [`研报与专题/README.md`](./研报与专题/README.md) | 外部研报与行业专题标准落点 |
| [`index.md`](./index.md) | 美国 SEC EDGAR 官方公告索引（{args.date_from[:4]} 至今，英文原文） |
| [`AGENTS.md`](./AGENTS.md) | Agent 检索命令、字段契约与刷新流程 |
| [`docs/公告来源research.md`](./docs/公告来源research.md) | SEC EDGAR 接口与原件说明 |
<!-- AUTO-INDEX:END -->

增量刷新 SEC 公告流程见 [`AGENTS.md`](./AGENTS.md)。
""", encoding="utf-8")

    agents_path = comp_dir / "AGENTS.md"
    if not agents_path.exists():
        agents_path.write_text(f"""---
doc_id: doc_inv_{slug_id}_agents
title: {name}公告库 · agent 入口
summary: 美股{name}（{full_code}）SEC EDGAR 披露档案的 Agent 检索命令、字段契约与刷新流程。
wiki:
  sync: true
  order: 10
---

# {name}公告库 · agent 入口

美股 **{full_code}（{name} / {name_en}，CIK `{cik}`）** 在 SEC EDGAR 披露的核心文件（10-K / 10-Q / 8-K / DEF 14A，保留英文原文）。

## 三条不变式

1. **事实源是美国 SEC EDGAR。** `公告/manifest.jsonl` 是唯一账本；`index.md`、`公告/announcements.csv`、`公告/summary.json` 都是派生视图。
2. **数字只活在一处。** 财务指标唯一出处是 `财务口径.json`（单位亿美元）。
3. **引用必须可回查。** 形如：`{full_code} · 2026-xx-xx 10-K · section N · id <accessionNumber>`。

## 做分析

```bash
python3 scripts/brief.py --company {code} --days 365
python3 scripts/valuation.py
```

## 找一条公告

```bash
python3 scripts/query.py --stats
python3 scripts/query.py --category 10-K
python3 scripts/query.py --grep "Data Center" --context 2
python3 scripts/query.py --id <accessionNumber> --show
```

## 刷新流程

```bash
python3 scripts/fetch_manifest.py --from {args.date_from}
python3 scripts/download.py
python3 scripts/convert.py
python3 scripts/check.py
python3 scripts/build_index.py
```
""", encoding="utf-8")

    (notes_dir / "README.md").write_text(f"# {name} · 自研笔记\n\n本目录存放{name}（{full_code}）的自研快照、业务拆解与估值跟踪。\n", encoding="utf-8")
    (research_dir / "README.md").write_text(f"# {name} · 研报与专题\n\n本目录存放{name}（{full_code}）的外部研报、电话会纪要与行业专题拆解。\n", encoding="utf-8")
    (docs_dir / "公告来源research.md").write_text(f"""# {name}（{full_code}）SEC EDGAR 公告来源说明

- **官方平台**：U.S. SEC EDGAR
- **股票代码 / CIK**：`{full_code}`（{exchange}），CIK `{cik}`
- **列表接口**：`https://data.sec.gov/submissions/CIK{cik}.json`
- **默认收录表单**：`10-K`、`10-Q`、`8-K`、`DEF 14A`、`20-F`、`6-K` 及修订稿（保留英文原文，不做翻译）
- **原件与转换**：HTML 原件仅留本机 `公告/raw/`，纯标准库转成的英文 Markdown 存入 `公告/markdown/` 并支持站内直读。
""", encoding="utf-8")

    update_root_readme()
    print(f"已初始化美股公司：{name}（{full_code}，CIK={cik}，{name_en}）-> {comp_dir}")

    if args.run:
        py = sys.executable
        for cmd in [
            [py, "scripts/fetch_manifest.py", "--from", args.date_from],
            [py, "scripts/download.py"],
            [py, "scripts/convert.py"],
            [py, "scripts/check.py"],
            [py, "scripts/build_index.py"],
        ]:
            print(f"\n>>> {' '.join(cmd)}", flush=True)
            subprocess.run(cmd, cwd=comp_dir, check=True)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
