#!/usr/bin/env python3
"""把 manifest.jsonl 里每条 A 股公告的原始 PDF 下载到 公告/raw/。

落盘路径：raw/<年>/<MMDD>_<id>_<标题slug>.pdf
下载是幂等的：文件已存在且为有效 PDF 就跳过；--force 强制重下。
下载完成后把本地路径、字节数、sha256、页数回写到 manifest.jsonl。
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "公告"
RAW = DATA / "raw"
MANIFEST = DATA / "manifest.jsonl"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

BAD = re.compile(r'[\\/:*?"<>|\r\n\t]+')


def slug(text: str, limit: int = 40) -> str:
    t = BAD.sub("", text).replace(" ", "")
    t = re.sub(r"[\-–—]+", "-", t).strip("-. ")
    return (t[:limit] or "untitled").strip("-. ")


def fetch(url: str, timeout: int = 120, tries: int = 4) -> bytes:
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA,
                "Referer": "https://www.cninfo.com.cn/",
            })
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"{url}: {last}")


def page_count(pdf: Path) -> int | None:
    if not shutil.which("pdfinfo"):
        return None
    try:
        out = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, timeout=60).stdout
        m = re.search(r"^Pages:\s+(\d+)", out, re.M)
        return int(m.group(1)) if m else None
    except Exception:
        return None


def save(path: Path, blob: bytes) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_bytes(blob)
    tmp.replace(path)
    return hashlib.sha256(blob).hexdigest()


def download_one(row: dict, force: bool = False) -> dict:
    year = row["date"][:4]
    mmdd = row["date"][5:7] + row["date"][8:10]
    title = row["title_zh"] or row["title_en"]
    url = row.get("url_zh") or row.get("url_en") or ""
    if not url:
        return {"parts": [], "bytes": 0, "pages": None,
                "unavailable": True, "note": "巨潮未提供附件链接"}

    ext = (row.get("ext") or "pdf").lower()
    if ext != "pdf":
        return {"source_url": url, "parts": [], "bytes": 0, "pages": None,
                "unavailable": True, "note": f"非 PDF 附件（{ext}），请点原文查看"}

    stem = f"{mmdd}_{row['id']}_{slug(title)}"
    target = RAW / year / f"{stem}.pdf"
    if force or not target.exists() or target.stat().st_size == 0:
        blob = fetch(url)
        if not blob.startswith(b"%PDF"):
            return {"source_url": url, "parts": [], "bytes": len(blob), "pages": None,
                    "unavailable": True, "note": "远端返回非 PDF 内容"}
        sha = save(target, blob)
    else:
        blob = target.read_bytes()
        sha = hashlib.sha256(blob).hexdigest()

    return {
        "pdf": str(target.relative_to(DATA)),
        "bytes": len(blob),
        "sha256": sha,
        "pages": page_count(target),
        "parts": [],
        "source_url": url,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="已存在也重新下载")
    ap.add_argument("--only", help="只处理某个 id 或 id 前缀")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4,
                    help="并发下载数（默认 4）")
    args = ap.parse_args()

    rows = [json.loads(l) for l in MANIFEST.read_text(encoding="utf-8").splitlines() if l.strip()]
    todo = [r for r in rows if not args.only or r["id"].startswith(args.only)]
    if args.limit:
        todo = todo[: args.limit]
    print(f"待下载 {len(todo)} / {len(rows)} 条 -> {RAW}")

    total = 0

    def one(item):
        n, row = item
        try:
            return n, row, download_one(row, force=args.force), None
        except Exception as e:
            return n, row, None, e

    if args.workers > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
            futures = [ex.submit(one, item) for item in enumerate(todo, 1)]
            for fut in concurrent.futures.as_completed(futures):
                n, row, local, err = fut.result()
                if err:
                    print(f"[{n}/{len(todo)}] {row['id']} 失败：{err}", file=sys.stderr)
                    continue
                row["local"] = local
                total += local.get("bytes") or 0
                npages = local.get("pages")
                print(f"[{n}/{len(todo)}] {row['date']} {row['id']} "
                      f"{(local.get('bytes') or 0)/1024:7.0f}KB "
                      f"{('pages=' + str(npages)) if npages else ''} "
                      f"{row['title_zh'][:34]}", flush=True)
    else:
        for n, row in enumerate(todo, 1):
            n, row, local, err = one((n, row))
            if err:
                print(f"[{n}/{len(todo)}] {row['id']} 失败：{err}", file=sys.stderr)
                continue
            row["local"] = local
            total += local.get("bytes") or 0
            npages = local.get("pages")
            print(f"[{n}/{len(todo)}] {row['date']} {row['id']} "
                  f"{(local.get('bytes') or 0)/1024:7.0f}KB "
                  f"{('pages=' + str(npages)) if npages else ''} "
                  f"{row['title_zh'][:34]}")

    tmp = MANIFEST.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    tmp.replace(MANIFEST)
    print(f"\n完成：本次写入 {total/1048576:.1f} MB；manifest 已回写本地路径")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
