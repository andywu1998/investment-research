#!/usr/bin/env python3
"""从港交所披露易（HKEXnews）枚举爱芯元智（00600.HK）的全部披露记录。

产出 公告/manifest.jsonl：一条披露一行，中文标题/分类 + 英文标题 + 两种语言的原始链接。
只做枚举，不下载 PDF —— 下载在 download.py。

用法：
    python3 scripts/fetch_manifest.py                 # 默认从 2025-01-01 抓到今天
    python3 scripts/fetch_manifest.py --from 2025-01-01 --to 2026-12-08
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]          # 投资/公司/<公司>
DATA = ROOT / "公告"
MANIFEST = DATA / "manifest.jsonl"

PROFILE = ROOT / "公司.json"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
HKT = timezone(timedelta(hours=8))
BASE = "https://www1.hkexnews.hk"


def http_get(url: str, tries: int = 4, timeout: int = 45) -> bytes:
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": BASE + "/"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:            # 网络抖动重试
            last = e
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"GET 失败 {url}: {last}")


def load_profile() -> dict:
    """公司身份的唯一出处：公司.json（代码、名称、披露易 stockId）。"""
    return json.loads(PROFILE.read_text(encoding="utf-8"))


def resolve_stock_id(code: str) -> int:
    """披露易内部 stockId 与股票代码不是一回事，用前缀检索接口换。"""
    url = f"{BASE}/search/prefix.do?callback=callback&lang=ZH&type=A&name={code}&market=SEHK"
    raw = http_get(url).decode("utf-8", "replace")
    payload = raw[raw.index("(") + 1: raw.rindex(")")]
    info = json.loads(payload)["stockInfo"]
    for it in info:
        if it["code"].lstrip("0") == code.lstrip("0"):
            return int(it["stockId"])
    if not info:
        raise RuntimeError(f"披露易查不到股票代码 {code}")
    return int(info[0]["stockId"])


def _search_window(stock_id: int, lang: str, from_date: str, to_date: str) -> list[dict]:
    q = urllib.parse.urlencode({
        "sortDir": "0", "sortByOptions": "DateTime", "category": "0", "market": "SEHK",
        "stockId": stock_id, "documentType": "-1",
        "fromDate": from_date.replace("-", ""), "toDate": to_date.replace("-", ""),
        "title": "", "searchType": "1",
        "t1code": "-2", "t2Gcode": "-2", "t2code": "-2",
        "rowRange": "1000", "lang": lang,
    })
    raw = json.loads(http_get(f"{BASE}/search/titleSearchServlet.do?{q}").decode("utf-8", "replace"))
    rows = json.loads(raw["result"]) if raw.get("result") else []
    if rows:
        total = int(rows[0]["TOTAL_COUNT"])
        if total != len(rows):
            print(f"  [warn] {from_date}..{to_date} TOTAL_COUNT={total} 但只返回 {len(rows)} 条", file=sys.stderr)
    return rows


def search(stock_id: int, lang: str, from_date: str, to_date: str) -> list[dict]:
    """按年分段查询并按 NEWS_ID 去重，避免单次 rowRange=1000 截断长历史公司。"""
    y0, y1 = int(from_date[:4]), int(to_date[:4])
    if y1 - y0 <= 1:
        return _search_window(stock_id, lang, from_date, to_date)
    all_rows: list[dict] = []
    seen: set[str] = set()
    for y in range(y0, y1 + 1):
        wf = from_date if y == y0 else f"{y}-01-01"
        wt = to_date if y == y1 else f"{y}-12-31"
        for r in _search_window(stock_id, lang, wf, wt):
            nid = str(r.get("NEWS_ID", ""))
            if nid and nid not in seen:
                seen.add(nid)
                all_rows.append(r)
        time.sleep(0.15)
    return all_rows


def parse_dt(s: str) -> str:
    """'05/11/2026 17:13' -> ISO8601(HKT)"""
    dt = datetime.strptime(s, "%d/%m/%Y %H:%M").replace(tzinfo=HKT)
    return dt.isoformat()


# 披露易中英文副标题分类的固定对应（用于把中文列表和英文列表按同一份文件配对）。
# 注意：同一份文件在中英文列表里的 NEWS_ID 相差 1，不能用 NEWS_ID 直接对齐。
CATEGORY_EN2ZH = {
    "Announcements and Notices": "公告及通告",
    "Monthly Returns": "月報表",
    "Next Day Disclosure Returns": "翌日披露報表",
    "Financial Statements/ESG Information": "財務報表/環境、社會及管治資料",
    "Circulars": "通函",
    "Listing Documents": "上市文件",
    "Constitutional Documents": "憲章文件",
    "Proxy Forms": "委任代表表格",
    "Documents on Display": "展示文件",
    "Application Proofs, OC Announcements and Post Hearing Information Packs or PHIPs":
        "申請版本、整體協調人公告及聆訊後資料集",
}


def split_category(long_text: str) -> tuple[str, list[str]]:
    """'公告及通告 - [中期業績]' -> ('公告及通告', ['中期業績'])"""
    import html
    t = html.unescape(long_text or "").strip()
    if " - [" in t:
        main, rest = t.split(" - [", 1)
        tags = [x.strip() for x in rest.rstrip("]").split("/") if x.strip()]
        return main.strip(), tags
    return t.strip(), []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="date_from", default="2025-01-01",
                    help="起始日期（含），默认上市前一个月")
    ap.add_argument("--to", dest="date_to", default=date.today().isoformat())
    ap.add_argument("--code", help="股票代码，默认读 公司.json")
    args = ap.parse_args()

    profile = load_profile()
    code = args.code or profile["code"]
    stock_id = profile.get("hkex_stock_id") or resolve_stock_id(code)
    print(f"stockId={stock_id}  代码={code}  区间={args.date_from}..{args.date_to}")

    zh = search(stock_id, "zh", args.date_from, args.date_to)
    time.sleep(1)
    en = search(stock_id, "en", args.date_from, args.date_to)
    print(f"中文 {len(zh)} 条 / 英文 {len(en)} 条")

    # 配对：同一时间点 + 同一分类为「一组」，组内按 NEWS_ID 升序一一对应。
    def group_key(row: dict, want_zh: bool) -> tuple:
        main_cat, _ = split_category(row.get("LONG_TEXT", ""))
        if not want_zh:
            main_cat = CATEGORY_EN2ZH.get(main_cat, main_cat)
        return (row["DATE_TIME"], main_cat)

    zh_groups: dict[tuple, list[dict]] = {}
    for r in zh:
        zh_groups.setdefault(group_key(r, True), []).append(r)
    en_groups: dict[tuple, list[dict]] = {}
    for r in en:
        en_groups.setdefault(group_key(r, False), []).append(r)

    pairs: list[tuple[dict, dict | None]] = []
    unmatched_en = 0
    for key, zrows in zh_groups.items():
        zrows.sort(key=lambda r: r["NEWS_ID"])
        erows = sorted(en_groups.get(key, []), key=lambda r: r["NEWS_ID"])
        if len(erows) != len(zrows):
            print(f"  [warn] {key[0]} {key[1]}：中 {len(zrows)} / 英 {len(erows)}，按顺序尽力配对",
                  file=sys.stderr)
        unmatched_en += max(0, len(erows) - len(zrows))
        for i, zr in enumerate(zrows):
            pairs.append((zr, erows[i] if i < len(erows) else None))

    # 英文列表里有、中文列表里没有的（极少），单独补进来
    for key, erows in en_groups.items():
        if key in zh_groups:
            continue
        for er in erows:
            pairs.append((None, er))

    out = []
    for zr, er in pairs:
        primary = zr or er
        main_cat, tags = split_category(primary.get("LONG_TEXT", ""))
        link_zh = (zr or {}).get("FILE_LINK", "")
        link_en = (er or {}).get("FILE_LINK", "")
        dt = datetime.strptime(primary["DATE_TIME"], "%d/%m/%Y %H:%M").replace(tzinfo=HKT)
        ext = os.path.splitext(link_zh or link_en)[1].lower().lstrip(".") or "pdf"
        title_zh = ((zr or {}).get("TITLE") or "").strip()
        if "英文版面" in title_zh:
            title_zh = ""   # 中文页只是“英文版已发布”的占位提示，不是标题
        out.append({
            "id": (zr or er)["NEWS_ID"],
            "datetime": dt.isoformat(),
            "date": dt.strftime("%Y-%m-%d"),
            "time": dt.strftime("%H:%M"),
            "category": main_cat,
            "tags": tags,
            "title_zh": title_zh,
            "title_en": ((er or {}).get("TITLE") or "").strip(),
            "ext": ext,
            "size_label": primary.get("FILE_INFO", ""),
            "url_zh": BASE + link_zh if link_zh else "",
            "url_en": BASE + link_en if link_en else "",
        })

    if unmatched_en:
        print(f"  [warn] 有 {unmatched_en} 条英文记录没配上中文记录", file=sys.stderr)

    out.sort(key=lambda x: (x["datetime"], x["id"]))

    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    tmp = MANIFEST.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for row in out:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    tmp.replace(MANIFEST)

    by_cat: dict[str, int] = {}
    for row in out:
        by_cat[row["category"]] = by_cat.get(row["category"], 0) + 1
    print(f"\n写入 {MANIFEST.relative_to(ROOT)}：{len(out)} 条")
    for k, v in sorted(by_cat.items(), key=lambda kv: -kv[1]):
        print(f"  {v:>3}  {k}")
    print(f"时间跨度：{out[0]['date']} .. {out[-1]['date']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
