#!/usr/bin/env python3
"""抓取港交所「披露权益」(DI) 系统里某只股票的「所有披露权益通知」全量清单。

用法：
    python3 fetch_di.py --stock-code 9660 --start 01/01/2003 --end 16/10/2026 \
        --out horizon_9660_DI_全量.csv

只依赖标准库。抓不到时优先怀疑会话或日期下拉框：见同目录 README.md 的「访问坑」。
"""

from __future__ import annotations

import argparse
import csv
import gzip
import html
import http.cookiejar
import io
import re
import sys
import urllib.parse
import urllib.request

BASE = "https://di.hkex.com.hk/di/"
SEARCH_PAGE = BASE + "NSSrchCorp.aspx?src=MAIN&lang=ZH&g_lang=zh-HK"
SESSION_ENTRY = BASE + "NSSrchMethod.aspx?src=MAIN&lang=ZH&in=1&"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


def make_opener():
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    opener.addheaders = [
        ("User-Agent", UA),
        ("Accept", "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"),
        ("Accept-Language", "zh-HK,zh;q=0.9,en;q=0.8"),
        ("Referer", SESSION_ENTRY),
    ]
    return opener


def read(opener, request):
    with opener.open(request, timeout=60) as resp:
        data = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            data = gzip.decompress(data)
        return data.decode("utf-8", "replace")


def get(opener, url):
    return read(opener, urllib.request.Request(url))


def post(opener, url, fields):
    body = urllib.parse.urlencode(fields).encode()
    return read(opener, urllib.request.Request(url, data=body))


def hidden_fields(page: str) -> dict:
    out = {}
    for match in re.finditer(r'<input[^>]*type="hidden"[^>]*>', page):
        tag = match.group(0)
        name = re.search(r'name="([^"]*)"', tag)
        value = re.search(r'value="([^"]*)"', tag)
        if name:
            out[name.group(1)] = value.group(1) if value else ""
    return out


def anchor_urls(page: str) -> dict:
    """结果页上「大股东完整名单」等报表链接，按链接文字索引。"""
    urls = {}
    for match in re.finditer(r'<a[^>]*href="([^"]+)"[^>]*>([^<]*)</a>', page):
        label = html.unescape(match.group(2)).strip()
        url = html.unescape(match.group(1))
        if label:
            urls[label] = url if url.startswith("http") else BASE + url.lstrip("/")
    return urls


def search(opener, stock_code, start, end):
    get(opener, SESSION_ENTRY)
    page = get(opener, SEARCH_PAGE)
    fields = hidden_fields(page)
    fields.update(
        {
            "txtStockCode": stock_code,
            "txtCorpName": "",
            "ddlStartDateDD": start[0],
            "ddlStartDateMM": start[1],
            "ddlStartDateYYYY": start[2],
            "ddlEndDateDD": end[0],
            "ddlEndDateMM": end[1],
            "ddlEndDateYYYY": end[2],
            "cmdSearch": "搜尋",
        }
    )
    result = post(opener, SEARCH_PAGE + "&", fields)
    return result, anchor_urls(result)


def table_rows(page: str):
    """把 id="grdPaging" 那张结果表解析成二维文本。"""
    match = re.search(r'id="grdPaging".*?</table>', page, flags=re.S)
    if not match:
        return []
    rows = []
    for tr in re.findall(r"<tr[^>]*>.*?</tr>", match.group(0), flags=re.S | re.I):
        cells = []
        for td in re.finditer(r"<td[^>]*>(.*?)</td>", tr, flags=re.S | re.I):
            text = re.sub(r"<br\s*/?>", " ", td.group(1))
            text = re.sub(r"<[^>]+>", "", text)
            text = html.unescape(text).replace("\xa0", " ")
            cells.append(re.sub(r"\s+", " ", text).strip())
        if cells:
            rows.append(cells)
    return rows


FORM_ID = re.compile(r"^[A-Z]{2}\d{8}E\d{5}")


def parse_notices(rows):
    out = []
    for cells in rows:
        if len(cells) < 10 or not FORM_ID.match(cells[0]):
            continue
        out.append(
            {
                "序号": cells[0],
                "名称": cells[1],
                "原因": cells[2],
                "涉及股数": cells[3],
                "均價": cells[4],
                "持有": cells[5],
                "百分比": cells[6],
                "事件日期": cells[7],
                "相關法團": cells[8],
                "債權證": cells[9],
            }
        )
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="抓取港交所披露权益(DI)全量通知清单")
    ap.add_argument("--stock-code", required=True)
    ap.add_argument("--start", default="01/01/2003", help="DD/MM/YYYY")
    ap.add_argument("--end", default=None, help="DD/MM/YYYY，默认今天")
    ap.add_argument("--out", default="-", help="CSV 输出路径，- 表示 stdout")
    ap.add_argument("--max-pages", type=int, default=40)
    args = ap.parse_args(argv)

    import datetime as dt

    start = tuple(args.start.split("/"))
    if len(start) != 3:
        ap.error("--start 需要 DD/MM/YYYY")
    end_str = args.end or dt.date.today().strftime("%d/%m/%Y")
    end = tuple(end_str.split("/"))

    opener = make_opener()
    _result, links = search(opener, args.stock_code, start, end)
    label = next((k for k in links if "所有披露" in k), None)
    if label is None:
        sys.stderr.write("没找到「所有披露權益通知」链接，可能是会话失效或搜索无结果\n")
        return 1

    list_url = links[label]
    records, page_no = [], 1
    while page_no <= args.max_pages:
        page = get(opener, list_url + "&pg=%d" % page_no)
        page_rows = parse_notices(table_rows(page))
        if not page_rows:
            break
        records.extend(page_rows)
        total = re.search(
            r"共有\s*\|?\s*(\d+)\s*\|?\s*個紀錄", re.sub(r"<[^>]+>", "|", page)
        )
        if total and len(records) >= int(total.group(1)):
            break
        page_no += 1

    columns = ["事件日期", "序号", "名称", "原因", "涉及股数", "均價", "持有", "百分比"]
    records.sort(key=lambda r: tuple(reversed(r["事件日期"].split("/"))))
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(records)
    text = buf.getvalue()

    if args.out == "-":
        sys.stdout.write(text)
    else:
        with open(args.out, "w", newline="", encoding="utf-8-sig") as fh:
            fh.write(text)
        sys.stderr.write("共 %d 条 -> %s\n" % (len(records), args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
