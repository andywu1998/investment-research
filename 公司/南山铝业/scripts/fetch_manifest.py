#!/usr/bin/env python3
"""从巨潮资讯网（CNINFO）枚举 A 股公司的全部官方披露记录。

支持上交所（SSE / 沪市主板与科创板）、深交所（SZSE / 深市主板与创业板）、北交所（BSE）。
产出 公告/manifest.jsonl：一条披露一行，与港股档案保持完全一致的字段契约。
只做枚举，不下载 PDF —— 下载在 download.py。

用法：
    python3 scripts/fetch_manifest.py                       # 默认从 2025-01-01 抓到今天
    python3 scripts/fetch_manifest.py --from 2025-01-01 --to 2026-12-11
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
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
CST = timezone(timedelta(hours=8))
CNINFO_BASE = "http://www.cninfo.com.cn"
STATIC_BASE = "https://static.cninfo.com.cn/"
HTML_TAG = re.compile(r"<[^>]+>")


def http_req(url: str, data: bytes | None = None, method: str | None = None,
             tries: int = 4, timeout: int = 45) -> bytes:
    last = None
    headers = {
        "User-Agent": UA,
        "Referer": CNINFO_BASE + "/",
    }
    if data is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded; charset=UTF-8"
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:
            last = e
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"请求失败 {url}: {last}")


def load_profile() -> dict:
    return json.loads(PROFILE.read_text(encoding="utf-8"))


def infer_column(code: str, exchange: str = "") -> str:
    ex = (exchange or "").upper()
    if ex in ("SSE", "SH"):
        return "sse"
    if ex in ("SZSE", "SZ"):
        return "szse"
    if ex in ("BSE", "BJ"):
        return "bj"
    if code.startswith(("6", "9")):
        return "sse"
    if code.startswith(("0", "3", "2")):
        return "szse"
    return "bj"


def resolve_org_id(code: str) -> str:
    """用巨潮 topSearch 接口反查公司内部 orgId。"""
    url = f"{CNINFO_BASE}/new/information/topSearch/query?keyWord={urllib.parse.quote(code)}&maxNum=10"
    raw = json.loads(http_req(url, method="POST").decode("utf-8", "replace"))
    for it in raw:
        if str(it.get("code", "")).strip() == code:
            return str(it["orgId"])
    if not raw:
        raise RuntimeError(f"巨潮资讯查不到股票代码 {code}")
    return str(raw[0]["orgId"])


def clean_title(s: str) -> str:
    s = HTML_TAG.sub("", s or "")
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def infer_category_tags(title: str, ann_type: str = "") -> tuple[str, list[str]]:
    """根据巨潮公告类型和标题提取结构化类别与子标签（与 A 股常见公告对齐）。"""
    tags: list[str] = []
    if ann_type:
        for t in re.split(r"[,，;/|]+", ann_type):
            t = t.strip()
            if t and t not in tags:
                tags.append(t)

    if any(k in title for k in ("年度报告", "半年度报告", "第一季度报告", "第三季度报告", "季度报告")):
        cat = "定期报告"
    elif any(k in title for k in ("业绩快报", "业绩预告", "业绩说明会")):
        cat = "业绩预告与快报"
    elif any(k in title for k in ("回购", "减持", "增持", "限售股", "可转债", "配股", "定增", "向特定对象发行", "发行股份", "募集资金", "权益分派", "分红")):
        cat = "股本与资本运作"
    elif any(k in title for k in ("股权激励", "限制性股票", "股票期权", "员工持股")):
        cat = "股权激励"
    elif any(k in title for k in ("股东大会", "股东会", "董事会", "监事会", "章程", "独立董事")):
        cat = "公司治理"
    elif any(k in title for k in ("关联交易", "担保", "对外投资", "收购", "并购")):
        cat = "重大交易与关联"
    elif any(k in title for k in ("核查意见", "法律意见书", "专项说明", "鉴证报告", "审计报告", "问询函", "监管")):
        cat = "中介意见与监管"
    else:
        cat = "临时公告"

    return cat, tags


def _search_window(code: str, org_id: str, column: str, from_date: str, to_date: str) -> list[dict]:
    """分页拉取巨潮 hisAnnouncement/query 单段窗口公告（防止单次 >3000 条截断）。"""
    se_date = f"{from_date}~{to_date}"
    page = 1
    page_size = 30
    all_rows: list[dict] = []
    seen: set[str] = set()

    while True:
        payload = urllib.parse.urlencode({
            "pageNum": page,
            "pageSize": page_size,
            "column": column,
            "tabName": "fulltext",
            "plate": "",
            "stock": f"{code},{org_id}",
            "searchkey": "",
            "secid": "",
            "category": "",
            "trade": "",
            "seDate": se_date,
            "sortName": "",
            "sortType": "",
            "isHLtitle": "false",
        }).encode("utf-8")
        res = json.loads(http_req(f"{CNINFO_BASE}/new/hisAnnouncement/query", data=payload).decode("utf-8", "replace"))
        anns = res.get("announcements") or []
        if not anns:
            break
        for a in anns:
            aid = str(a.get("announcementId") or "").strip()
            if not aid or aid in seen:
                continue
            seen.add(aid)
            all_rows.append(a)
        total = int(res.get("totalAnnouncement") or 0)
        has_more = bool(res.get("hasMore"))
        if not has_more or (total and len(all_rows) >= total) or len(anns) < page_size or page >= 100:
            break
        page += 1
        time.sleep(0.18)

    return all_rows


def search_all(code: str, org_id: str, column: str, from_date: str, to_date: str) -> list[dict]:
    """按年分段拉取并按 announcementId 去重；避免巨潮单窗口 3000 条上限。"""
    y0, y1 = int(from_date[:4]), int(to_date[:4])
    if y1 - y0 <= 1:
        return _search_window(code, org_id, column, from_date, to_date)
    all_rows: list[dict] = []
    seen: set[str] = set()
    for y in range(y0, y1 + 1):
        wf = from_date if y == y0 else f"{y}-01-01"
        wt = to_date if y == y1 else f"{y}-12-31"
        chunk = _search_window(code, org_id, column, wf, wt)
        if len(chunk) >= 2950:
            for q0, q1 in [("01-01", "03-31"), ("04-01", "06-30"), ("07-01", "09-30"), ("10-01", "12-31")]:
                qf = max(wf, f"{y}-{q0}")
                qt = min(wt, f"{y}-{q1}")
                if qf <= qt:
                    for a in _search_window(code, org_id, column, qf, qt):
                        aid = str(a.get("announcementId") or "").strip()
                        if aid and aid not in seen:
                            seen.add(aid)
                            all_rows.append(a)
        else:
            for a in chunk:
                aid = str(a.get("announcementId") or "").strip()
                if aid and aid not in seen:
                    seen.add(aid)
                    all_rows.append(a)
        time.sleep(0.12)
    return all_rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="date_from", default="2025-01-01",
                    help="起始日期（含），默认 2025-01-01")
    ap.add_argument("--to", dest="date_to", default=date.today().isoformat())
    ap.add_argument("--code", help="股票代码，默认读 公司.json")
    args = ap.parse_args()

    profile = load_profile()
    code = str(args.code or profile["code"]).strip()
    column = profile.get("cninfo_column") or infer_column(code, profile.get("exchange", ""))
    org_id = str(profile.get("cninfo_org_id") or resolve_org_id(code))
    print(f"orgId={org_id}  代码={code}  column={column}  区间={args.date_from}..{args.date_to}")

    anns = search_all(code, org_id, column, args.date_from, args.date_to)
    print(f"巨潮返回 {len(anns)} 条公告")

    # 合并旧 manifest 里已经存在的 local / markdown 字段，避免增量刷新丢状态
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
    for a in anns:
        aid = str(a["announcementId"])
        ts_ms = a.get("announcementTime")
        if ts_ms:
            dt = datetime.fromtimestamp(int(ts_ms) / 1000.0, tz=CST)
        else:
            dt = datetime.now(CST)
        title = clean_title(a.get("announcementTitle") or "")
        adj_url = (a.get("adjunctUrl") or "").lstrip("/")
        ext = (a.get("adjunctType") or os.path.splitext(adj_url)[1].lstrip(".") or "pdf").lower()
        size_kb = a.get("adjunctSize")
        size_label = f"{size_kb}KB" if size_kb else ""
        cat, tags = infer_category_tags(title, a.get("announcementTypeName") or "")

        row = {
            "id": aid,
            "datetime": dt.isoformat(),
            "date": dt.strftime("%Y-%m-%d"),
            "time": dt.strftime("%H:%M"),
            "category": cat,
            "tags": tags,
            "title_zh": title,
            "title_en": "",
            "ext": ext,
            "size_label": size_label,
            "url_zh": STATIC_BASE + adj_url if adj_url else "",
            "url_en": "",
        }
        old = prev_by_id.get(aid)
        if old:
            if "local" in old:
                row["local"] = old["local"]
            if "markdown" in old:
                row["markdown"] = old["markdown"]
        out.append(row)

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
    if out:
        print(f"时间跨度：{out[0]['date']} .. {out[-1]['date']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
