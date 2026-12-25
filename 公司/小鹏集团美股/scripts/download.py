#!/usr/bin/env python3
"""从 SEC EDGAR 下载美股官方申报原件（HTML/iXBRL）到 公告/raw/。

遵循 SEC EDGAR Fair Access 规范（合规 User-Agent + 限速 <= 5 req/s）。
下载是幂等的：文件已存在且非空则跳过；--force 强制重下。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "公告"
RAW = DATA / "raw"
MANIFEST = DATA / "manifest.jsonl"
COMPANY = json.loads((ROOT / "公司.json").read_text(encoding="utf-8"))
SEC_UA = "AndyWuResearch andywu1998@gmail.com"
BAD = re.compile(r'[\\/:*?"<>|\r\n\t]+')


def slug(text: str, limit: int = 44) -> str:
    t = BAD.sub("", text).replace(" ", "_")
    t = re.sub(r"[_\-–—]+", "_", t).strip("_. ")
    return (t[:limit] or "filing").strip("_. ")


def fetch(url: str, timeout: int = 90, tries: int = 4) -> bytes:
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": SEC_UA,
                "Accept-Encoding": "identity",
            })
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"{url}: {last}")


def save(path: Path, blob: bytes) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_bytes(blob)
    tmp.replace(path)
    return hashlib.sha256(blob).hexdigest()


def sgml_fallback_url(acc_id: str) -> str:
    cik = str(COMPANY.get("sec_cik") or COMPANY.get("cik") or "").lstrip("0")
    if not cik or not acc_id:
        return ""
    acc_nodash = acc_id.replace("-", "")
    return f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc_nodash}/{acc_id}.txt"


def download_one(row: dict, force: bool = False) -> dict:
    year = row["date"][:4]
    mmdd = row["date"][5:7] + row["date"][8:10]
    url = row.get("raw_url") or row.get("url_en") or row.get("url_zh") or ""
    source_url = row.get("url_en") or row.get("url_zh") or url
    ext = (row.get("ext") or "htm").lower()
    if not url:
        # 1994-2001 早期 SEC 申报常缺失 primaryDocument，回退拉取整包 SGML .txt
        url = sgml_fallback_url(row["id"])
        source_url = url
        ext = "txt"
        if not url:
            return {"parts": [], "bytes": 0, "pages": None,
                    "unavailable": True, "note": "SEC primaryDocument URL missing"}

    if ext not in ("htm", "html", "txt", "xml"):
        return {"source_url": source_url, "parts": [], "bytes": 0, "pages": None,
                "unavailable": True, "note": f"Non-HTML/XML filing ({ext})"}

    stem = f"{mmdd}_{row['id']}_{slug(row['category'] + '_' + row['title_en'])}"
    target = RAW / year / f"{stem}.{ext}"
    if force or not target.exists() or target.stat().st_size == 0:
        blob = fetch(url)
        sha = save(target, blob)
        time.sleep(0.18)  # SEC EDGAR polite rate limit
    else:
        blob = target.read_bytes()
        sha = hashlib.sha256(blob).hexdigest()

    return {
        "html": str(target.relative_to(DATA)),
        "bytes": len(blob),
        "sha256": sha,
        "pages": None,
        "parts": [],
        "source_url": source_url,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--only", help="只处理某个 accession id 前缀")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=1, help="兼容参数；SEC 限速默认串行礼貌抓取")
    args = ap.parse_args()

    rows = [json.loads(l) for l in MANIFEST.read_text(encoding="utf-8").splitlines() if l.strip()]
    todo = [r for r in rows if not args.only or r["id"].startswith(args.only)]
    if args.limit:
        todo = todo[: args.limit]
    print(f"待下载 {len(todo)} / {len(rows)} 条 -> {RAW}")

    total = 0
    for n, row in enumerate(todo, 1):
        try:
            local = download_one(row, force=args.force)
        except Exception as e:
            print(f"[{n}/{len(todo)}] {row['id']} 失败：{e}", file=sys.stderr)
            continue
        row["local"] = local
        total += local.get("bytes") or 0
        print(f"[{n}/{len(todo)}] {row['date']} {row['category']:<7} {row['id']} "
              f"{(local.get('bytes') or 0)/1024:7.0f}KB {row['title_en'][:45]}", flush=True)

    tmp = MANIFEST.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    tmp.replace(MANIFEST)
    print(f"\n完成：本次写入 {total/1048576:.1f} MB；manifest 已回写本地路径")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
