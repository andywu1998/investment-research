#!/usr/bin/env python3
"""从 SEC EDGAR 下载美股官方申报原件（HTML/iXBRL/SGML）到 公告/raw/。

升级：启用 gzip/deflate 压缩传输（HTML 体积缩小 ~20-35x）+ 礼貌并发下载（默认 4 线程，严格限速 <= 4 req/s）。
"""
from __future__ import annotations

import argparse
import concurrent.futures
import gzip
import hashlib
import json
import re
import sys
import threading
import time
import urllib.request
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "公告"
RAW = DATA / "raw"
MANIFEST = DATA / "manifest.jsonl"
COMPANY = json.loads((ROOT / "公司.json").read_text(encoding="utf-8"))
SEC_UA = "AndyWuResearch andywu1998@gmail.com"
BAD = re.compile(r'[\\/:*?"<>|\r\n\t]+')

_rate_lock = threading.Lock()
_last_req_ts = 0.0
MIN_INTERVAL = 0.25  # <= 4 req/s globally, well under SEC's 10 req/s Fair Access limit


def _throttle() -> None:
    global _last_req_ts
    with _rate_lock:
        now = time.monotonic()
        wait = MIN_INTERVAL - (now - _last_req_ts)
        if wait > 0:
            time.sleep(wait)
        _last_req_ts = time.monotonic()


def slug(text: str, limit: int = 44) -> str:
    t = BAD.sub("", text).replace(" ", "_")
    t = re.sub(r"[_\-–—]+", "_", t).strip("_. ")
    return (t[:limit] or "filing").strip("_. ")


def fetch(url: str, timeout: int = 90, tries: int = 4) -> bytes:
    last = None
    for i in range(tries):
        try:
            _throttle()
            req = urllib.request.Request(url, headers={
                "User-Agent": SEC_UA,
                "Accept-Encoding": "gzip, deflate",
            })
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                enc = (r.headers.get("Content-Encoding") or "").lower()
                if enc == "gzip" or raw[:2] == b"\x1f\x8b":
                    return gzip.decompress(raw)
                if enc == "deflate":
                    return zlib.decompress(raw)
                return raw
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
    url = row.get("url_en") or row.get("url_zh") or ""
    ext = (row.get("ext") or "htm").lower()
    if not url:
        url = sgml_fallback_url(row["id"])
        ext = "txt"
        if not url:
            return {"parts": [], "bytes": 0, "pages": None,
                    "unavailable": True, "note": "SEC primaryDocument URL missing"}

    if ext not in ("htm", "html", "txt"):
        return {"source_url": url, "parts": [], "bytes": 0, "pages": None,
                "unavailable": True, "note": f"Non-HTML filing ({ext})"}

    stem = f"{mmdd}_{row['id']}_{slug(row['category'] + '_' + row['title_en'])}"
    target = RAW / year / f"{stem}.{ext}"
    if force or not target.exists() or target.stat().st_size == 0:
        blob = fetch(url)
        sha = save(target, blob)
    else:
        blob = target.read_bytes()
        sha = hashlib.sha256(blob).hexdigest()

    return {
        "html": str(target.relative_to(DATA)),
        "bytes": len(blob),
        "sha256": sha,
        "pages": None,
        "parts": [],
        "source_url": url,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--only", help="只处理某个 accession id 前缀")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4, help="并发下载线程数（全局限速 <=4 req/s）")
    args = ap.parse_args()

    rows = [json.loads(l) for l in MANIFEST.read_text(encoding="utf-8").splitlines() if l.strip()]
    todo = [r for r in rows if not args.only or r["id"].startswith(args.only)]
    if args.limit:
        todo = todo[: args.limit]
    workers = max(1, min(args.workers, 6))
    print(f"待下载 {len(todo)} / {len(rows)} 条 (gzip, workers={workers}) -> {RAW}", flush=True)

    done = 0
    failed = 0
    total_bytes = 0
    lock = threading.Lock()

    def _work(row: dict) -> tuple[str, dict | None, str | None]:
        try:
            return row["id"], download_one(row, force=args.force), None
        except Exception as e:
            return row["id"], None, str(e)

    by_id = {r["id"]: r for r in rows}
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_work, r) for r in todo]
        for fut in concurrent.futures.as_completed(futs):
            rid, local, err = fut.result()
            with lock:
                done += 1
                if err is not None:
                    failed += 1
                    print(f"[{done}/{len(todo)}] FAIL {rid}: {err}", file=sys.stderr, flush=True)
                else:
                    by_id[rid]["local"] = local
                    total_bytes += local.get("bytes", 0)
                    kb = local.get("bytes", 0) // 1024
                    if done <= 5 or done % 25 == 0 or done == len(todo):
                        print(f"[{done}/{len(todo)}] OK {rid} {kb}KB (cum={total_bytes//(1024*1024)}MB)", flush=True)

    tmp = MANIFEST.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    tmp.replace(MANIFEST)
    print(f"完成：{done - failed}/{len(todo)} 成功，{failed} 失败，累计 {total_bytes / (1024*1024):.1f} MB", flush=True)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
