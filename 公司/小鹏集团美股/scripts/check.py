#!/usr/bin/env python3
"""美股 SEC EDGAR 自检：manifest、HTML 原件、Markdown 三边对账。"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "公告"
MANIFEST = DATA / "manifest.jsonl"
PAGE_MARK = re.compile(r"<!-- page: (\d+) -->")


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
            if args.verbose:
                print(f"  ~ {rid} 无 HTML 原件（{local.get('note')}）")
            continue

        rel_html = local.get("html")
        if not rel_html or not (DATA / rel_html).exists():
            errors.append(f"{rid} 缺 HTML 原件")
            continue
        if (DATA / rel_html).stat().st_size == 0:
            errors.append(f"{rid} HTML 原件 0 字节")

        mdp = DATA / md["path"] if md.get("path") else None
        if not mdp or not mdp.exists():
            errors.append(f"{rid} 缺 Markdown")
            continue
        text = mdp.read_text(encoding="utf-8", errors="replace")
        n_marks = len(PAGE_MARK.findall(text))
        if md.get("pages") and n_marks != md["pages"]:
            warns.append(f"{rid} 节标记 {n_marks} != pages {md['pages']}")
        body = PAGE_MARK.sub("", text)
        body = re.sub(r"^---.*?^---", "", body, flags=re.S | re.M)
        if len(body.strip()) < 100:
            warns.append(f"{rid} Markdown 正文偏短（{len(body.strip())} 字符）")

    print(f"记录 {len(rows)} 条；错误 {len(errors)}，警告 {len(warns)}")
    for e in errors:
        print("  ✗", e)
    for w in warns:
        print("  !", w)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
