#!/usr/bin/env python3
"""自检：manifest、原件、Markdown 三边对不对得上。

检查项：
1. 每条记录都有原件（或明确标记 unavailable），字节数与 manifest 一致；
2. 原件的页数 = manifest 里的 pages；
3. 每条记录都有 Markdown（unavailable 的除外），页标记数量 = pages，内容非空；
4. 没有 0 字节文件、没有 HTML 报错页混进 PDF。

用法：
    python3 scripts/check.py            # 全量
    python3 scripts/check.py -v         # 顺便列出每条的状态
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "公告"
MANIFEST = DATA / "manifest.jsonl"
PAGE_MARK = re.compile(r"<!-- page: (\d+) -->")


def pdf_pages(p: Path) -> int | None:
    try:
        out = subprocess.run(["pdfinfo", str(p)], capture_output=True, text=True, timeout=120).stdout
        m = re.search(r"^Pages:\s+(\d+)", out, re.M)
        return int(m.group(1)) if m else None
    except Exception:
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    rows = [json.loads(l) for l in MANIFEST.read_text(encoding="utf-8").splitlines() if l.strip()]
    errors: list[str] = []
    warns: list[str] = []

    for r in rows:
        local, md = r.get("local") or {}, r.get("markdown") or {}
        rid = r["id"]
        if local.get("unavailable"):
            if not md.get("skipped"):
                warns.append(f"{rid} 标记为无附件，但 Markdown 状态不是 skipped")
            if args.verbose:
                print(f"  ~ {rid} 无附件（{local.get('note')}）")
            continue

        pdfs = [DATA / p["pdf"] for p in local.get("parts") or []] if local.get("parts") \
            else ([DATA / local["pdf"]] if local.get("pdf") else [])
        if not pdfs:
            errors.append(f"{rid} manifest 里没有本地原件路径")
            continue
        total_pages = 0
        for p in pdfs:
            if not p.exists():
                errors.append(f"{rid} 缺原件 {p}")
                continue
            if p.stat().st_size == 0:
                errors.append(f"{rid} 原件 0 字节 {p}")
            if p.read_bytes()[:4] != b"%PDF":
                errors.append(f"{rid} 不是 PDF（可能是 HTML 报错页）{p}")
            total_pages += pdf_pages(p) or 0
        if local.get("pages") and total_pages and local["pages"] != total_pages:
            warns.append(f"{rid} 页数不一致：manifest {local['pages']} vs pdfinfo {total_pages}")

        mdp = DATA / md["path"] if md.get("path") else None
        if not mdp or not mdp.exists():
            errors.append(f"{rid} 缺 Markdown")
            continue
        text = mdp.read_text(encoding="utf-8", errors="replace")
        n_marks = len(PAGE_MARK.findall(text))
        if md.get("pages") and n_marks != md["pages"]:
            warns.append(f"{rid} 页标记 {n_marks} != pages {md['pages']}")
        body = PAGE_MARK.sub("", text)
        body = re.sub(r"^---.*?^---", "", body, flags=re.S | re.M)
        if len(body.strip()) < 200:
            errors.append(f"{rid} Markdown 正文过短（{len(body.strip())} 字符），疑似扫描件/空白")
        if args.verbose:
            print(f"  ok {rid} {len(pdfs)}件 {total_pages}p -> {n_marks} marks {len(text)}c")

    print(f"记录 {len(rows)} 条；错误 {len(errors)}，警告 {len(warns)}")
    for e in errors:
        print("  ✗", e)
    for w in warns:
        print("  !", w)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
