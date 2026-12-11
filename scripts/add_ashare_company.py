#!/usr/bin/env python3
"""一键初始化新的 A 股跟踪公司目录，并可选执行全量公告抓取与建库流水线。

用法：
    python3 scripts/add_ashare_company.py --code 688012
    python3 scripts/add_ashare_company.py --code 688012 --name 中微公司 --from 2025-01-01 --run
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

INVEST_ROOT = Path(__file__).resolve().parents[1]
COMPANIES_DIR = INVEST_ROOT / "公司"
TEMPLATES_DIR = INVEST_ROOT / "scripts" / "ashare_templates"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"


def http_req(url: str, method: str = "GET", timeout: int = 20) -> bytes:
    req = urllib.request.Request(
        url, method=method,
        headers={"User-Agent": UA, "Referer": "http://www.cninfo.com.cn/"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def resolve_cninfo_meta(code: str) -> dict:
    url = f"http://www.cninfo.com.cn/new/information/topSearch/query?keyWord={urllib.parse.quote(code)}&maxNum=10"
    rows = json.loads(http_req(url, method="POST").decode("utf-8", "replace"))
    hit = next((r for r in rows if str(r.get("code", "")).strip() == code), rows[0] if rows else None)
    if not hit:
        raise SystemExit(f"巨潮资讯查不到股票代码：{code}")
    return hit


def infer_exchange(code: str) -> tuple[str, str, str]:
    """返回 (exchange, suffix, cninfo_column)。"""
    if code.startswith(("6", "9")):
        return "SSE", "SH", "sse"
    if code.startswith(("0", "2", "3")):
        return "SZSE", "SZ", "szse"
    return "BSE", "BJ", "bj"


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
        "SSE": "SH", "SH": "SH",
        "SZSE": "SZ", "SZ": "SZ",
        "BSE": "BJ", "BJ": "BJ",
        "HKEX": "HK", "HK": "HK",
        "NASDAQ": "US", "NYSE": "US", "AMEX": "US", "US": "US",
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
    ap = argparse.ArgumentParser(description="初始化 A 股跟踪公司")
    ap.add_argument("--code", required=True, help="6 位 A 股代码，如 688012")
    ap.add_argument("--name", help="目录名 / 中文简称（默认取巨潮简称）")
    ap.add_argument("--name-en", default="", help="英文全称（可选）")
    ap.add_argument("--listing-date", default="", help="上市日期 YYYY-MM-DD（可选）")
    ap.add_argument("--industry", default="", help="所属行业（可选）")
    ap.add_argument("--website", default="", help="公司官网（可选）")
    ap.add_argument("--from", dest="date_from", default="2025-01-01", help="首次抓取起始日期")
    ap.add_argument("--run", action="store_true", help="初始化后立即执行全量公告抓取/下载/转换/自检/建索引")
    ap.add_argument("--workers", type=int, default=6, help="并发下载/转换线程数")
    args = ap.parse_args()

    code = args.code.strip()
    meta = resolve_cninfo_meta(code)
    org_id = str(meta["orgId"])
    name = (args.name or meta.get("zwjc") or code).strip()
    exchange, suffix, column = infer_exchange(code)
    full_code = f"{code}.{suffix}"

    comp_dir = COMPANIES_DIR / name
    scripts_dir = comp_dir / "scripts"
    docs_dir = comp_dir / "docs"
    notes_dir = comp_dir / "笔记"
    research_dir = comp_dir / "研报与专题"
    ann_dir = comp_dir / "公告"

    for d in (scripts_dir, docs_dir, notes_dir, research_dir, ann_dir):
        d.mkdir(parents=True, exist_ok=True)

    # 1. 复制 A 股脚本模板
    for src in TEMPLATES_DIR.iterdir():
        if src.is_file():
            shutil.copy2(src, scripts_dir / src.name)

    # 2. 软链共享 .venv
    venv_link = comp_dir / ".venv"
    if not venv_link.exists() and not venv_link.is_symlink():
        if (COMPANIES_DIR / "地平线机器人" / ".venv").exists():
            os.symlink("../地平线机器人/.venv", venv_link)

    # 3. 公司.json
    profile_path = comp_dir / "公司.json"
    if not profile_path.exists():
        profile = {
            "name_zh": name,
            "name_hans": name,
            "name_en": args.name_en,
            "code": code,
            "exchange": exchange,
            "cninfo_org_id": org_id,
            "cninfo_column": column,
            "listing_date": args.listing_date,
            "industry": args.industry,
            "website": args.website,
            "ir_page": args.website,
            "notes": f"A 股（{full_code}）。巨潮资讯网内部 orgId={org_id}，column={column}；如 orgId 变更可用 topSearch 重新解析（见 scripts/fetch_manifest.py）。默认收录 {args.date_from} 至今的全部官方公告。",
            "aliases": [x for x in [name, code, full_code, args.name_en] if x],
        }
        profile_path.write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 4. 财务口径.json（占位模板，待按官方财报回填）
    fin_path = comp_dir / "财务口径.json"
    if not fin_path.exists():
        fin = {
            "_note": "财务口径的唯一出处：scripts/valuation.py 只读这里，不解析行文。数字全部取自巨潮官方财报，单位亿元人民币。新增报告期时只改这里。",
            "currency": "CNY",
            "unit": "亿元",
            "revenue": {},
            "ttm": {
                "formula": "最新年报 − 上年同期累计 + 本期累计",
                "fy": "",
                "current": "",
                "prior": "",
            },
            "sources": {},
            "comparability": "",
        }
        fin_path.write_text(json.dumps(fin, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 5. README.md / AGENTS.md / 笔记 & 研报槽位 / docs
    slug_id = re.sub(r"[^a-z0-9]+", "_", code.lower())
    readme_path = comp_dir / "README.md"
    if not readme_path.exists():
        readme_path.write_text(f"""---
doc_id: doc_inv_{slug_id}_portal_readme
title: {name}（{full_code}）研究与披露档案
summary: {name}自研笔记、研报与专题槽位及巨潮官方公告主题分类索引总览。
wiki:
  sync: true
  order: 0
---

# {name}（{full_code}）

A 股「{name}」研究与披露双环档案：精读环（`笔记/`、`研报与专题/`、`index.md`）同步至公开研究站；底稿环（`公告/` 巨潮资讯网官方 PDF 与转换稿）留本地检索。

<!-- AUTO-INDEX:START -->
| 入口 | 内容说明 |
| --- | --- |
| [`笔记/README.md`](./笔记/README.md) | 自研快照、业务拆解与估值跟踪 |
| [`研报与专题/README.md`](./研报与专题/README.md) | 外部券商研报与行业专题标准落点 |
| [`index.md`](./index.md) | 巨潮资讯网官方公告主题分类索引（{args.date_from[:4]} 至今） |
| [`AGENTS.md`](./AGENTS.md) | Agent 检索命令、字段契约与核数注意事项 |
| [`docs/公告来源research.md`](./docs/公告来源research.md) | 巨潮资讯网抓取接口与字段说明 |
<!-- AUTO-INDEX:END -->

增量刷新官方公告流程见 [`AGENTS.md`](./AGENTS.md)。
""", encoding="utf-8")

    agents_path = comp_dir / "AGENTS.md"
    if not agents_path.exists():
        agents_path.write_text(f"""---
doc_id: doc_inv_{slug_id}_agents
title: {name}公告库 · agent 入口
summary: A 股{name}（{full_code}）巨潮官方披露档案的 Agent 检索命令、字段契约与刷新流程。
wiki:
  sync: true
  order: 10
---

# {name}公告库 · agent 入口

A 股 **{full_code}（{name}）** 在巨潮资讯网（CNINFO）披露的文件：原件 PDF（仅留本机）、Markdown 转换稿、机器索引。这个目录的用途是「查证 + 可引用」，不是「通读一遍」。

## 三条不变式

1. **事实源是巨潮资讯网（CNINFO）。** `公告/manifest.jsonl` 是唯一账本；`index.md`、`公告/announcements.csv`、`公告/summary.json` 都是它的派生视图。
2. **数字只活在一处。** 条数、页数、体量看 `公告/summary.json` 或 `index.md` 顶部；财务指标唯一出处是 `财务口径.json`。
3. **引用必须可回查。** 形如：`{full_code} · 2026-08-xx 2026年半年度报告 · 第 3 页 · id <announcementId>`。

## 做分析

```bash
python3 scripts/brief.py --days 365    # 身份 / 披露面 / 本地材料分桶 / 上次结论
python3 scripts/valuation.py           # 现价、总市值、总股本、PS(TTM)
```

## 找一条公告

```bash
python3 scripts/query.py --stats                # 先看有什么：主题 / 年份 / 类别分布
python3 scripts/query.py --theme 业绩与财报      # 结构化收窄
python3 scripts/query.py --grep 营业收入         # 全文检索
python3 scripts/query.py --id <ANN_ID> --show   # 读全文
```

## 刷新流程

```bash
python3 scripts/fetch_manifest.py --from {args.date_from}
python3 scripts/download.py --workers 8
python3 scripts/convert.py --workers 6
python3 scripts/check.py
python3 scripts/build_index.py
```
""", encoding="utf-8")

    notes_readme = notes_dir / "README.md"
    if not notes_readme.exists():
        notes_readme.write_text(f"# {name} · 自研笔记\n\n本目录存放{name}（{full_code}）的自研快照、业务拆解与估值跟踪。\n", encoding="utf-8")

    research_readme = research_dir / "README.md"
    if not research_readme.exists():
        research_readme.write_text(f"# {name} · 研报与专题\n\n本目录存放{name}（{full_code}）的外部研报、纪要与行业专题拆解。\n", encoding="utf-8")

    src_doc = docs_dir / "公告来源research.md"
    if not src_doc.exists():
        src_doc.write_text(f"""# {name}（{full_code}）公告来源说明

- **官方平台**：巨潮资讯网（CNINFO，证监会指定信息披露网站）
- **股票代码**：`{full_code}`（`cninfo_org_id={org_id}`，`column={column}`）
- **列表接口**：`POST http://www.cninfo.com.cn/new/hisAnnouncement/query`（`pageSize=30` 分页全量拉取）
- **原件地址**：`https://static.cninfo.com.cn/<adjunctUrl>`
- **本地存储**：`公告/raw/` 仅留本机（`.gitignore` 排除 `*.pdf`），`公告/markdown/` 与 `manifest.jsonl` 入库，VitePress 站内自动映射原文 PDF 与 `viewer.html` 直读页。
""", encoding="utf-8")

    req_txt = comp_dir / "requirements.txt"
    if not req_txt.exists():
        req_txt.write_text("pymupdf4llm>=0.0.17\n", encoding="utf-8")

    update_root_readme()
    print(f"已初始化 A 股公司：{name}（{full_code}，orgId={org_id}）-> {comp_dir}")

    if args.run:
        py = sys.executable
        cmds = [
            [py, "scripts/fetch_manifest.py", "--from", args.date_from],
            [py, "scripts/download.py", "--workers", str(args.workers)],
            [py, "scripts/convert.py", "--workers", str(args.workers)],
            [py, "scripts/check.py"],
            [py, "scripts/build_index.py"],
        ]
        for cmd in cmds:
            print(f"\n>>> {' '.join(cmd)}", flush=True)
            subprocess.run(cmd, cwd=comp_dir, check=True)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
