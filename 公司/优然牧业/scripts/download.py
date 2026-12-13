#!/usr/bin/env python3
"""把 manifest.jsonl 里每条公告的原始文件下载到 公告/raw/。

- 普通公告：raw/<年>/<MMDD>_<id>_<标题slug>.pdf
- 「多檔案」公告（招股章程、申請版本等）：披露易给的是一个目录页，
  目录页里指向几十个章节 PDF，因此落到 raw/<年>/<MMDD>_<id>_<slug>/ 目录下，
  章节名取目录页锚文本（封面、風險因素、業務……），保留顺序编号。

下载是幂等的：文件已存在且大小一致就跳过；--force 强制重下。
下载完成后把本地路径、字节数、sha256、页数回写到 manifest.jsonl。
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urljoin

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
            req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                       "Referer": "https://www1.hkexnews.hk/"})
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


def parts_from_index(html: str, base_url: str) -> list[tuple[str, str]]:
    """从披露易「多檔案」目录页抽出 (锚文本, 绝对URL)，只保留 pdf。"""
    out, seen = [], set()
    for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', html, re.S | re.I):
        href, label = m.group(1), re.sub(r"<[^>]+>", "", m.group(2))
        label = re.sub(r"\s+", " ", label).strip()
        if ".pdf" not in href.lower():
            continue
        url = urljoin(base_url, href)
        if url in seen:
            continue
        seen.add(url)
        out.append((label or url.rsplit("/", 1)[-1], url))
    return out


def download_one(row: dict, force: bool = False) -> dict:
    year = row["date"][:4]
    mmdd = row["date"][5:7] + row["date"][8:10]
    title = row["title_zh"] or row["title_en"]
    local: dict = {}

    # 中文版面只有「英文版已发布」的占位页时，直接取英文版 PDF（小鹏有 9 条）
    zh_url = row.get("url_zh") or ""
    en_url = row.get("url_en") or ""
    english_only = (en_url.lower().endswith(".pdf")
                    and not zh_url.lower().endswith(".pdf")
                    and ("英文版面" in (row.get("title_zh") or "") or not (row.get("title_zh") or "").strip()))
    if english_only:
        title = row["title_en"] or row["title_zh"]
    stem = f"{mmdd}_{row['id']}_{slug(title)}"

    if english_only:
        target = RAW / year / f"{stem}.pdf"
        if force or not target.exists():
            blob = fetch(en_url)
            sha = save(target, blob)
        else:
            blob = target.read_bytes()
            sha = hashlib.sha256(blob).hexdigest()
        return {"pdf": str(target.relative_to(DATA)), "bytes": len(blob), "sha256": sha,
                "pages": page_count(target), "parts": [], "lang": "en",
                "source_url": en_url}

    if row["ext"] == "pdf":
        target = RAW / year / f"{stem}.pdf"
        if force or not target.exists():
            blob = fetch(row["url_zh"] or row["url_en"])
            sha = save(target, blob)
        else:
            blob = target.read_bytes()
            sha = hashlib.sha256(blob).hexdigest()
        local = {"pdf": str(target.relative_to(DATA)), "bytes": len(blob), "sha256": sha,
                 "pages": page_count(target), "parts": []}
        return local

    # 多檔案目录页：先存目录页本身，再把每个章节 PDF 落盘
    idx_url = row["url_zh"] or row["url_en"]
    d = RAW / year / stem
    idx_file = d / "index.html"
    if force or not idx_file.exists():
        html = fetch(idx_url).decode("utf-8", "replace")
        save(idx_file, html.encode("utf-8"))
    else:
        html = idx_file.read_text(encoding="utf-8", errors="replace")

    parts = parts_from_index(html, idx_url)
    if not parts:
        # 例：2024-10-16「展示文件」在披露易已是被发行人删除的占位页
        note = "文件已被上市發行人刪除，披露易不再展示" if "刪除" in html else "目錄頁無 PDF 連結"
        print(f"    [info] {row['id']} 无附件：{note}", file=sys.stderr)
        return {"index": str(idx_file.relative_to(DATA)), "source_url": idx_url,
                "parts": [], "bytes": idx_file.stat().st_size, "pages": None,
                "unavailable": True, "note": note}
    got = []
    for i, (label, url) in enumerate(parts, 1):
        fn = f"{i:02d}_{slug(label, 24)}.pdf"
        target = d / fn
        if force or not target.exists() or target.stat().st_size == 0:
            try:
                save(target, fetch(url))
            except Exception as e:
                print(f"    [warn] 章节失败 {label} {url}: {e}", file=sys.stderr)
                continue
        got.append({"label": label, "url": url, "pdf": str(target.relative_to(DATA)),
                    "bytes": target.stat().st_size})
    local = {"index": str(idx_file.relative_to(DATA)), "source_url": idx_url,
             "bytes": sum(p["bytes"] for p in got), "parts": got,
             "pages": sum(page_count(Path(DATA / p["pdf"])) or 0 for p in got) or None}
    return local


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="已存在也重新下载")
    ap.add_argument("--only", help="只处理某个 id 或 id 前缀")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=1,
                    help="并发下载数（默认 1；披露易较慢时可开 4–8）")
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
                      f"{len(local.get('parts') or [])}parts {row['title_zh'][:34]}", flush=True)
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
                  f"{len(local.get('parts') or [])}parts {row['title_zh'][:34]}")

    tmp = MANIFEST.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    tmp.replace(MANIFEST)
    print(f"\n完成：本次写入 {total/1048576:.1f} MB；manifest 已回写本地路径")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
