#!/usr/bin/env python3
"""从美国 SEC EDGAR 枚举美股公司的核心官方披露记录（保留英文原文，不做翻译）。

默认收录核心投研申报表：10-K、10-K/A、10-Q、10-Q/A、8-K、8-K/A、DEF 14A、20-F、20-F/A、6-K、S-1、F-1。
如需全量（含 Form 4/144/13G 等）可加 --all-forms。

用法：
    python3 scripts/fetch_manifest.py --from 2025-01-01
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "公告"
MANIFEST = DATA / "manifest.jsonl"
PROFILE = ROOT / "公司.json"

SEC_UA = "AndyWuResearch andywu1998@gmail.com"
CORE_FORMS = {
    "10-K", "10-K/A", "10-Q", "10-Q/A",
    "8-K", "8-K/A", "DEF 14A", "DEFA14A",
    "20-F", "20-F/A", "6-K", "6-K/A",
    "S-1", "S-1/A", "F-1", "F-1/A",
}


def sec_get_json(url: str, tries: int = 4, timeout: int = 30) -> dict:
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": SEC_UA,
                "Accept": "application/json",
            })
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception as e:
            last = e
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"SEC GET 失败 {url}: {last}")


def resolve_cik(ticker: str) -> str:
    data = sec_get_json("https://www.sec.gov/files/company_tickers.json")
    sym = ticker.upper().strip()
    for v in data.values():
        if str(v.get("ticker", "")).upper() == sym:
            return str(v["cik_str"]).zfill(10)
    raise RuntimeError(f"SEC EDGAR 查不到美股代码：{ticker}")


def iter_filings(sub: dict, date_from: str, date_to: str, all_forms: bool, cik_int: str) -> list[dict]:
    """合并 filings.recent 与必要的 historical files（若起始日期更早）。"""
    blocks = [sub.get("filings", {}).get("recent") or {}]
    for fmeta in sub.get("filings", {}).get("files") or []:
        f_to = fmeta.get("filingTo") or ""
        if f_to and f_to >= date_from:
            time.sleep(0.2)
            blocks.append(sec_get_json(f"https://data.sec.gov/submissions/{fmeta['name']}"))

    rows: list[dict] = []
    seen: set[str] = set()
    for blk in blocks:
        accs = blk.get("accessionNumber") or []
        forms = blk.get("form") or []
        fdates = blk.get("filingDate") or []
        rdates = blk.get("reportDate") or []
        pdocs = blk.get("primaryDocument") or []
        pdescs = blk.get("primaryDocDescription") or []
        sizes = blk.get("size") or []
        items_list = blk.get("items") or []

        for idx in range(len(accs)):
            acc = str(accs[idx]).strip()
            if not acc or acc in seen:
                continue
            fdate = str(fdates[idx]) if idx < len(fdates) else ""
            if not fdate or fdate < date_from or fdate > date_to:
                continue
            form = str(forms[idx]).strip() if idx < len(forms) else ""
            if not all_forms and form not in CORE_FORMS:
                continue
            seen.add(acc)
            rows.append({
                "acc": acc,
                "cik_int": cik_int,
                "form": form,
                "filingDate": fdate,
                "reportDate": str(rdates[idx]) if idx < len(rdates) else "",
                "primaryDocument": str(pdocs[idx]) if idx < len(pdocs) else "",
                "primaryDocDescription": str(pdescs[idx]) if idx < len(pdescs) else "",
                "size": sizes[idx] if idx < len(sizes) else 0,
                "items": items_list[idx] if idx < len(items_list) else [],
            })
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="date_from", default="2025-01-01",
                    help="起始日期（含），默认 2025-01-01")
    ap.add_argument("--to", dest="date_to", default=date.today().isoformat())
    ap.add_argument("--code", help="美股 Ticker，默认读 公司.json")
    ap.add_argument("--all-forms", action="store_true", help="包含 Form 4/144 等全部申报表")
    args = ap.parse_args()

    profile = json.loads(PROFILE.read_text(encoding="utf-8"))
    code = str(args.code or profile["code"]).upper().strip()
    primary_cik = str(profile.get("sec_cik") or resolve_cik(code)).zfill(10)
    ciks: list[str] = []
    for raw_cik in [primary_cik, *(profile.get("extra_sec_ciks") or [])]:
        c = str(raw_cik).strip().zfill(10)
        if c and c not in ciks:
            ciks.append(c)
    print(f"CIKs={','.join(ciks)}  Ticker={code}  区间={args.date_from}..{args.date_to}")

    filings: list[dict] = []
    seen_acc: set[str] = set()
    for cik in ciks:
        cik_int = str(int(cik))
        sub = sec_get_json(f"https://data.sec.gov/submissions/CIK{cik}.json")
        part = iter_filings(sub, args.date_from, args.date_to, args.all_forms, cik_int)
        added = 0
        for row in part:
            if row["acc"] not in seen_acc:
                seen_acc.add(row["acc"])
                filings.append(row)
                added += 1
        print(f"  CIK {cik}: 返回 {len(part)} 条，合并新增 {added} 条")
        time.sleep(0.2)
    print(f"SEC EDGAR 合并共 {len(filings)} 条核心申报记录")

    prev_by_id: dict[str, dict] = {}
    if MANIFEST.exists():
        for line in MANIFEST.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                old = json.loads(line)
                prev_by_id[str(old["id"])] = old
            except Exception:
                pass

    out = []
    for f in filings:
        acc = f["acc"]
        acc_nodash = acc.replace("-", "")
        pdoc = f["primaryDocument"]
        f_cik_int = f["cik_int"]
        url = f"https://www.sec.gov/Archives/edgar/data/{f_cik_int}/{acc_nodash}/{pdoc}" if pdoc else ""
        ext = os.path.splitext(pdoc)[1].lower().lstrip(".") or "htm"
        form = f["form"]
        desc = f["primaryDocDescription"].strip()
        rdate = f["reportDate"].strip()
        # Keep original English title verbatim (no translation)
        parts = [form]
        if desc and desc.upper() != form.upper():
            parts.append(desc)
        if rdate:
            parts.append(f"(Period {rdate})")
        title_en = " - ".join(parts[:2]) + (f" ({parts[2]})" if len(parts) > 2 else "")
        tags = [f"Item {x}" for x in (f.get("items") or []) if x] if isinstance(f.get("items"), list) else []
        size_b = f.get("size") or 0
        size_label = f"{size_b/1048576:.1f}MB" if size_b >= 1048576 else (f"{size_b/1024:.0f}KB" if size_b else "")

        row = {
            "id": acc,
            "datetime": f"{f['filingDate']}T00:00:00-05:00",
            "date": f["filingDate"],
            "time": "00:00",
            "category": form,
            "tags": tags,
            "title_zh": title_en,
            "title_en": title_en,
            "ext": ext,
            "size_label": size_label,
            "url_zh": "",
            "url_en": url,
        }
        old = prev_by_id.get(acc)
        if old:
            if "local" in old:
                row["local"] = old["local"]
            if "markdown" in old:
                row["markdown"] = old["markdown"]
        out.append(row)

    out.sort(key=lambda x: (x["date"], x["id"]))

    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    tmp = MANIFEST.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for row in out:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    tmp.replace(MANIFEST)

    by_form: dict[str, int] = {}
    for row in out:
        by_form[row["category"]] = by_form.get(row["category"], 0) + 1
    print(f"\n写入 {MANIFEST.relative_to(ROOT)}：{len(out)} 条")
    for k, v in sorted(by_form.items(), key=lambda kv: -kv[1]):
        print(f"  {v:>3}  {k}")
    if out:
        print(f"时间跨度：{out[0]['date']} .. {out[-1]['date']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
