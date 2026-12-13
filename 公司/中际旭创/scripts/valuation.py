#!/usr/bin/env python3
"""A 股行情与估值：现价、总市值、总股本、PS(TTM)。

口径与 `财务口径.json` 保持一致：

    PS(TTM) = 总市值(人民币亿元) ÷ TTM营业收入(人民币亿元)

TTM 营收按「最新年报 − 上年同期累计 + 本期累计」滚动（支持 Q1 / H1 / Q3 任意季报口径），
构成项和出处写在 `财务口径.json`，这里只读不猜。

两个行情源交叉校验（偏差 >2% 会告警）：
- 东方财富 push2：现价、涨跌幅、总市值、总股本（主源）
- 腾讯 qt.gtimg.cn：总市值、总股本（交叉校验）

用法：
    python3 scripts/valuation.py            # 一行结论 + 口径
    python3 scripts/valuation.py --json     # 结构化（给 brief/快照用）
    python3 scripts/valuation.py --offline  # 不联网，只算本地已知的 TTM 部分
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPANY = json.loads((ROOT / "公司.json").read_text(encoding="utf-8"))
FIN = json.loads((ROOT / "财务口径.json").read_text(encoding="utf-8"))
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"


def http(url: str, referer: str = "", timeout: int = 15, tries: int = 3) -> bytes:
    last = None
    for i in range(tries):
        try:
            headers = {"User-Agent": UA}
            if referer:
                headers["Referer"] = referer
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers),
                                        timeout=timeout) as r:
                return r.read()
        except Exception as e:
            last = e
            time.sleep(1.0 * (i + 1))
    raise RuntimeError(f"GET {url}: {last}")


def market_prefix(code: str, exchange: str = "") -> tuple[str, str, str]:
    """返回 (eastmoney_market, tencent_prefix, suffix)。"""
    ex = (exchange or "").upper()
    if ex in ("SSE", "SH") or (not ex and code.startswith(("6", "9"))):
        return "1", "sh", "SH"
    if ex in ("SZSE", "SZ") or (not ex and code.startswith(("0", "2", "3"))):
        return "0", "sz", "SZ"
    return "0", "bj", "BJ"


def eastmoney(code: str, exchange: str = "") -> dict:
    """主源：现价、涨跌幅、总市值（人民币元）、总股本。A 股 price 为 ×100 的整数。"""
    mkt, _, _ = market_prefix(code, exchange)
    secid = f"{mkt}.{code}"
    url = ("https://push2.eastmoney.com/api/qt/stock/get?secid=" + secid +
           "&fields=f43,f57,f58,f60,f84,f116,f117,f169,f170")
    d = json.loads(http(url))["data"]
    if not d:
        raise RuntimeError(f"东财无数据：{secid}")
    return {
        "price": d["f43"] / 100.0,
        "prev_close": d["f60"] / 100.0,
        "pct_chg": d["f170"] / 100.0,
        "mcap_cny": float(d["f116"]),
        "shares": float(d["f84"]) if d.get("f84") else None,
        "name": d["f58"],
        "source": "eastmoney:push2",
    }


def tencent(code: str, exchange: str = "") -> dict | None:
    """交叉校验：总市值（亿元人民币）、总股本。"""
    _, pfx, _ = market_prefix(code, exchange)
    raw = http(f"https://qt.gtimg.cn/q={pfx}{code}").decode("gbk", "replace")
    m = re.search(r'"([^"]+)"', raw)
    if not m:
        return None
    f = m.group(1).split("~")
    if len(f) < 46:
        return None

    def num(i):
        try:
            return float(f[i])
        except (ValueError, IndexError):
            return None

    out = {
        "price": num(3),
        "prev_close": num(4),
        "pct_chg": num(32),
        "mcap_cny": (num(45) or 0) * 1e8,
        "shares": num(73) or num(72),
        "as_of": f[30].strip() if len(f) > 30 else "",
        "source": "tencent:qt",
    }
    if not out["mcap_cny"] or not out["price"]:
        return None
    return out


def ttm_revenue() -> dict:
    t = FIN["ttm"]
    rev = FIN["revenue"]
    if t.get("components"):
        vals = {name: rev[name] for name in t["components"]}
        return {"value_cny": round(sum(vals.values()), 4), "components": vals,
                "formula": t.get("formula", " + ".join(t["components"]))}
    fy_key = t["fy"]
    cur_key = t.get("current") or t.get("h1_current")
    prior_key = t.get("prior") or t.get("h1_prior")
    if not cur_key or not prior_key:
        return {"value_cny": rev[fy_key], "fy": fy_key, "fy_v": rev[fy_key],
                "formula": f"仅用最新年报 {fy_key}"}
    fy, cur, prior = rev[fy_key], rev[cur_key], rev[prior_key]
    return {
        "value_cny": round(fy - prior + cur, 4),
        "fy": fy_key, "fy_v": fy,
        "current": cur_key, "current_v": cur,
        "prior": prior_key, "prior_v": prior,
        "formula": t.get("formula", f"{fy_key} - {prior_key} + {cur_key}"),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="A 股行情与 PS(TTM)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--offline", action="store_true", help="不联网")
    args = ap.parse_args()

    code = COMPANY["code"]
    exchange = COMPANY.get("exchange", "SSE")
    _, _, suffix = market_prefix(code, exchange)
    ttm = ttm_revenue()
    out: dict = {"code": f"{code}.{suffix}", "name": COMPANY["name_hans"], "ttm": ttm}

    if not args.offline:
        em = eastmoney(code, exchange)
        tc = tencent(code, exchange)
        out["quote"] = em
        out["as_of"] = (tc or {}).get("as_of") or time.strftime("%Y-%m-%d %H:%M")
        out["shares"] = em.get("shares") or (tc or {}).get("shares") or round(em["mcap_cny"] / em["price"], 0)
        if tc:
            out["quote_check"] = tc
            diff = abs(tc["mcap_cny"] - em["mcap_cny"]) / em["mcap_cny"]
            out["mcap_diff"] = round(diff, 4)
            if diff > 0.02:
                print(f"[warn] 两个源的总市值差 {diff:.1%}（东财 {em['mcap_cny']/1e8:.1f} 亿 / "
                      f"腾讯 {tc['mcap_cny']/1e8:.1f} 亿）", file=sys.stderr)
        mcap_yi = em["mcap_cny"] / 1e8
        out["mcap_cny_yi"] = round(mcap_yi, 2)
        out["ps_ttm"] = round(mcap_yi / ttm["value_cny"], 2) if ttm["value_cny"] else None

    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    if args.offline:
        print(f"{out['name']}（{out['code']}）TTM 营业收入 = {ttm['value_cny']:.2f} 亿元人民币（{ttm.get('formula', '')}）")
        return 0

    em = out["quote"]
    print(f"{out['name']}（{out['code']}）现价 {em['price']:.2f} 元（{em['pct_chg']:+.2f}%）"
          f" · 总市值 {out['mcap_cny_yi']:.2f} 亿元"
          f" · 总股本 {out['shares']/1e8:.2f} 亿股"
          f" · PS(TTM) = {out['ps_ttm']:.2f}x")
    print(f"  口径：TTM 营收 {ttm['value_cny']:.2f} 亿元（{ttm.get('formula', '')}）；行情时间 {out['as_of']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
