#!/usr/bin/env python3
"""美股行情与估值：现价（美元）、总市值（亿美元）、总股本、PS(TTM)。

口径与 `财务口径.json` 保持一致：
    PS(TTM) = 总市值(亿美元) ÷ TTM营业收入(亿美元)

行情源：东方财富 push2（NASDAQ=105 / NYSE=106 / AMEX=107）。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPANY = json.loads((ROOT / "公司.json").read_text(encoding="utf-8"))
FIN = json.loads((ROOT / "财务口径.json").read_text(encoding="utf-8"))
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"


def http(url: str, timeout: int = 15, tries: int = 3) -> bytes:
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:
            last = e
            time.sleep(1.0 * (i + 1))
    raise RuntimeError(f"GET {url}: {last}")


def eastmoney_us(code: str, exchange: str = "NASDAQ") -> dict:
    ex = (exchange or "NASDAQ").upper()
    candidates = [
        {"NASDAQ": "105", "NYSE": "106", "AMEX": "107"}.get(ex, "105"),
        "105", "106", "107",
    ]
    seen = set()
    for mkt in candidates:
        if mkt in seen:
            continue
        seen.add(mkt)
        url = (f"https://push2.eastmoney.com/api/qt/stock/get?secid={mkt}.{code}"
               "&fields=f43,f57,f58,f60,f84,f116,f170")
        d = json.loads(http(url)).get("data")
        if d and d.get("f43") and d.get("f116"):
            return {
                "price": d["f43"] / 1000.0,
                "prev_close": d["f60"] / 1000.0,
                "pct_chg": d["f170"] / 100.0,
                "mcap_usd": float(d["f116"]),
                "shares": float(d["f84"]) if d.get("f84") else None,
                "name": d["f58"],
                "source": f"eastmoney:push2({mkt}.{code})",
            }
    raise RuntimeError(f"东财无美股数据：{code}")


def ttm_revenue() -> dict:
    t = FIN["ttm"]
    rev = FIN["revenue"]
    if t.get("components"):
        vals = {name: rev[name] for name in t["components"]}
        return {"value_usd_yi": round(sum(vals.values()), 4), "components": vals,
                "formula": t.get("formula", " + ".join(t["components"]))}
    fy_key = t.get("fy")
    cur_key = t.get("current")
    prior_key = t.get("prior")
    if not fy_key or fy_key not in rev:
        return {"value_usd_yi": 0.0, "formula": "待填写 财务口径.json"}
    if not cur_key or not prior_key:
        return {"value_usd_yi": rev[fy_key], "fy": fy_key, "formula": f"最新年报 {fy_key}"}
    return {
        "value_usd_yi": round(rev[fy_key] - rev[prior_key] + rev[cur_key], 4),
        "fy": fy_key, "current": cur_key, "prior": prior_key,
        "formula": t.get("formula", f"{fy_key} - {prior_key} + {cur_key}"),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="美股行情与 PS(TTM)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()

    code = COMPANY["code"]
    exchange = COMPANY.get("exchange", "NASDAQ")
    ttm = ttm_revenue()
    out: dict = {"code": f"{code}.US", "name": COMPANY["name_hans"], "ttm": ttm}

    if not args.offline:
        em = eastmoney_us(code, exchange)
        out["quote"] = em
        out["as_of"] = time.strftime("%Y-%m-%d %H:%M")
        mcap_yi = em["mcap_usd"] / 1e8
        out["mcap_usd_yi"] = round(mcap_yi, 2)
        out["mcap_usd_b"] = round(em["mcap_usd"] / 1e9, 2)
        out["shares"] = em.get("shares") or round(em["mcap_usd"] / em["price"], 0)
        out["ps_ttm"] = round(mcap_yi / ttm["value_usd_yi"], 2) if ttm["value_usd_yi"] else None

    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    if args.offline:
        print(f"{out['name']}（{out['code']}）TTM 营收 = {ttm['value_usd_yi']:.2f} 亿美元（{ttm.get('formula', '')}）")
        return 0

    em = out["quote"]
    ps_str = f"{out['ps_ttm']:.2f}x" if out["ps_ttm"] is not None else "N/A"
    print(f"{out['name']}（{out['code']}）现价 ${em['price']:.2f}（{em['pct_chg']:+.2f}%）"
          f" · 总市值 ${out['mcap_usd_b']:.1f}B（{out['mcap_usd_yi']:.1f} 亿美元）"
          f" · PS(TTM) = {ps_str}")
    print(f"  口径：TTM 营收 {ttm['value_usd_yi']:.2f} 亿美元（{ttm.get('formula', '')}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
