#!/usr/bin/env python3
"""行情与估值：现价、总市值、总股本、PS(TTM)。

口径与 `财务口径.json` 保持一致（自动适配 USD / CNY 报告货币）：

- 若报告货币为 USD：
    PS(TTM) = 总市值(港元) ÷ [ TTM营业收入(美元) × 美元兑港元(USD/HKD) ]
- 若报告货币为 CNY：
    PS(TTM) = 总市值(港元) ÷ [ TTM营业收入(人民币) ÷ 港币兑人民币(HKD/CNY) ]

TTM 营收按「最新年报 − 上年同期半年 + 本期半年」滚动，构成项和出处写在 `财务口径.json`，
这里只读不猜——不解析公告正文，避免口径随行文漂移。

三个数据源，各有明确用途（都不是爬财报，只拿行情/汇率）：
- 东方财富 push2：现价、涨跌幅、总市值（主源）
- 腾讯 qt.gtimg.cn：总市值、总股本（交叉校验，偏差 >2% 会告警）
- 新浪 hq.sinajs.cn：汇率直盘 + 交叉盘校验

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


# ---------------------------------------------------------------- 行情
def eastmoney(code: str) -> dict:
    """主源：现价、涨跌幅、总市值（港元）。price 为 ×1000 的整数。"""
    secid = f"116.{code}"
    url = ("https://push2.eastmoney.com/api/qt/stock/get?secid=" + secid +
           "&fields=f43,f57,f58,f60,f116,f117,f169,f170")
    d = json.loads(http(url))["data"]
    if not d:
        raise RuntimeError(f"东财无数据：{code}")
    return {
        "price": d["f43"] / 1000.0,
        "prev_close": d["f60"] / 1000.0,
        "pct_chg": d["f170"] / 100.0,
        "mcap_hkd": float(d["f116"]),
        "name": d["f58"],
        "source": "eastmoney:push2",
    }


def tencent(code: str) -> dict | None:
    """交叉校验：总市值（亿港元）、总股本。字段按 ~ 切分的固定位置取，取不到就返回 None。"""
    raw = http(f"https://qt.gtimg.cn/q=hk{code}").decode("gbk", "replace")
    m = re.search(r'"([^"]+)"', raw)
    if not m:
        return None
    f = m.group(1).split("~")
    if len(f) < 68:
        return None

    def num(i):
        try:
            return float(f[i])
        except (ValueError, IndexError):
            return None

    out = {"price": num(3), "prev_close": num(4), "pct_chg": num(32),
           "mcap_hkd": (num(45) or 0) * 1e8, "shares": num(69),
           "as_of": f[30].strip(), "source": "tencent:qt"}
    if not out["mcap_hkd"] or not out["price"]:
        return None
    return out


# ---------------------------------------------------------------- 汇率
def fetch_fx(currency: str) -> dict:
    """按报告货币取对应汇率：USD → USD/HKD，CNY → HKD/CNY（均带交叉盘校验）。"""
    raw = http("https://hq.sinajs.cn/list=fx_shkdcny,fx_susdcny,fx_susdhkd",
               referer="https://finance.sina.com.cn/").decode("gbk", "replace")
    vals = {}
    for name, body in re.findall(r'var hq_str_(\w+)="([^"]*)"', raw):
        parts = body.split(",")
        if len(parts) > 5:
            try:
                vals[name] = float(parts[1])
            except ValueError:
                pass

    if currency == "USD":
        direct = vals.get("fx_susdhkd")
        cross = None
        if vals.get("fx_susdcny") and vals.get("fx_shkdcny"):
            cross = vals["fx_susdcny"] / vals["fx_shkdcny"]
        pair = "USD→HKD"
        src = "sina:fx_susdhkd"
    else:
        direct = vals.get("fx_shkdcny")
        cross = None
        if vals.get("fx_susdcny") and vals.get("fx_susdhkd"):
            cross = vals["fx_susdcny"] / vals["fx_susdhkd"]
        pair = "HKD→CNY"
        src = "sina:fx_shkdcny"

    if FIN.get("fx", {}).get("override"):
        return {"pair": pair, "rate": float(FIN["fx"]["override"]), "direct": direct,
                "cross": cross, "source": "财务口径.json:override"}
    if not direct and not cross:
        raise RuntimeError(f"汇率取不到（{pair} 直盘与交叉盘均失败），可用 财务口径.json 的 fx.override 固定")
    rate = direct or cross
    return {"pair": pair, "rate": rate, "direct": direct, "cross": cross, "source": src}


# ---------------------------------------------------------------- 财务
def ttm_revenue() -> dict:
    t = FIN["ttm"]
    rev = FIN["revenue"]
    cur_code = FIN.get("currency", "CNY")
    unit = FIN.get("unit", "亿元")
    if t.get("components"):
        vals = {name: rev[name] for name in t["components"]}
        val = sum(vals.values())
        res = {"value": val, "currency": cur_code, "unit": unit, "components": vals,
               "formula": t.get("formula", " + ".join(t["components"]))}
    else:
        fy, cur, prior = rev[t["fy"]], rev[t["h1_current"]], rev[t["h1_prior"]]
        val = fy - prior + cur
        res = {"value": val, "currency": cur_code, "unit": unit, "fy": t["fy"], "fy_v": fy,
               "h1_current": t["h1_current"], "h1_current_v": cur,
               "h1_prior": t["h1_prior"], "h1_prior_v": prior}
    if cur_code == "USD":
        res["value_usd"] = val
    else:
        res["value_cny"] = val
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description="行情与 PS(TTM)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--offline", action="store_true", help="不联网")
    args = ap.parse_args()

    code = COMPANY["code"]
    currency = FIN.get("currency", "CNY")
    cur_label = "亿美元" if currency == "USD" else "亿人民币"
    ttm = ttm_revenue()
    out: dict = {"code": code, "name": COMPANY["name_hans"], "currency": currency, "ttm": ttm}

    if not args.offline:
        em = eastmoney(code)
        tc = tencent(code)
        fx = fetch_fx(currency)
        out["quote"] = em
        out["fx"] = fx
        out["as_of"] = (tc or {}).get("as_of") or time.strftime("%Y-%m-%d %H:%M")
        if tc:
            out["quote_check"] = tc
            out["shares"] = tc.get("shares") or round(em["mcap_hkd"] / em["price"], 0)
            diff = abs(tc["mcap_hkd"] - em["mcap_hkd"]) / em["mcap_hkd"]
            out["mcap_diff"] = round(diff, 4)
            if diff > 0.02:
                print(f"[warn] 两个源的总市值差 {diff:.1%}（东财 {em['mcap_hkd']/1e8:.1f} 亿 / "
                      f"腾讯 {tc['mcap_hkd']/1e8:.1f} 亿），结论里要说明", file=sys.stderr)
        else:
            out["shares"] = round(em["mcap_hkd"] / em["price"], 0)
        if fx.get("direct") and fx.get("cross"):
            gap = abs(fx["direct"] - fx["cross"]) / fx["cross"]
            if gap > 0.01:
                print(f"[warn] 汇率两路差 {gap:.2%}（直盘 {fx['direct']:.4f} / 交叉 {fx['cross']:.4f}）",
                      file=sys.stderr)
        if currency == "USD":
            ttm_hkd = ttm["value"] * fx["rate"]          # 亿元港元
            out["mcap_usd"] = em["mcap_hkd"] / fx["rate"]
        else:
            ttm_hkd = ttm["value"] / fx["rate"]          # 亿元港元
        ps = em["mcap_hkd"] / 1e8 / ttm_hkd              # 亿港元 ÷ 亿元港元
        out.update({"ttm_hkd": ttm_hkd, "ps_ttm": ps, "mcap_hkd": em["mcap_hkd"]})

    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    if args.offline:
        if "components" in ttm:
            terms = " + ".join(f"{k} {v:.2f}" for k, v in ttm["components"].items())
        else:
            terms = (f"{ttm['fy']} {ttm['fy_v']:.2f} − {ttm['h1_prior']} {ttm['h1_prior_v']:.2f} "
                     f"+ {ttm['h1_current']} {ttm['h1_current_v']:.2f}")
        print(f"{terms} = TTM {ttm['value']:.2f} {cur_label}")
        return 0

    q = out["quote"]
    print(f"{COMPANY['name_hans']} {code}.HK   {q['price']:.3f} HKD  "
          f"{q['pct_chg']:+.2f}%（昨收 {q['prev_close']:.3f}）  {out['as_of']}")
    mcap_extra = f"（约 {out['mcap_usd']/1e8:.2f} 亿美元）" if "mcap_usd" in out else ""
    print(f"总市值 {q['mcap_hkd']/1e8:.2f} 亿港元{mcap_extra} · 总股本 {out['shares']/1e8:.2f} 亿股")
    print(f"PS(TTM) = {q['mcap_hkd']/1e8:.2f} ÷ {out['ttm_hkd']:.2f} = {out['ps_ttm']:.2f}x")
    if "components" in ttm:
        terms = " + ".join(f"{k} {v:.2f}" for k, v in ttm["components"].items())
    else:
        terms = (f"{ttm['fy']} {ttm['fy_v']:.2f} − {ttm['h1_prior']} {ttm['h1_prior_v']:.2f} "
                 f"+ {ttm['h1_current']} {ttm['h1_current_v']:.2f}")
    print(f"          TTM 营收 = {terms} = {ttm['value']:.2f} {cur_label}")
    fx = out["fx"]
    extra = ""
    if fx.get("direct") and fx.get("cross"):
        extra = f"（直盘 {fx['direct']:.4f} / 交叉 {fx['cross']:.4f}）"
    print(f"          汇率 {fx['rate']:.4f} {fx['pair']}{extra} → 折算 {out['ttm_hkd']:.2f} 亿港元")
    print(f"源：{q['source']} 行情 · sina 汇率 · 财务口径.json 营收")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
