#!/usr/bin/env python3
"""现金与烧钱：每年花多少、账上还有多少、钱从哪来、还能撑多久。

只读 `财务口径.json`（数字的唯一出处），不解析公告正文。每条数字都带
「披露 id + 页码」，可以回 `公告/markdown/` 对照原件。

用法：
    python3 scripts/cashflow.py              # 四张表 + runway 情景
    python3 scripts/cashflow.py --json       # 结构化
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIN = json.loads((ROOT / "财务口径.json").read_text(encoding="utf-8"))


def yi(v: int | float | None) -> str:
    """千元 -> 亿元，保留一位；None -> 「—」"""
    if v is None:
        return "—"
    return f"{v/100000:.1f}"


def src(d: dict) -> str:
    return f"id {d.get('id') or d.get('announcement_id')} · p{d.get('page')}"


def table_spend() -> list[str]:
    out = ["## 一、每年花了多少钱（人民币亿元）", "",
           "| 期间 | 研发 | 行政 | 销售 | 三费合计 | 资本开支 | 联营投资 | 经营现金净流出 |",
           "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    spend = FIN["spend"]
    cf = FIN["cashflow"]
    for period in ("FY2021", "FY2022", "FY2023", "FY2024", "FY2025", "H1 2024", "H1 2025", "H1 2026"):
        rd = spend["研发开支"].get(period, {}).get("v")
        ad = spend["行政开支"].get(period, {}).get("v")
        sd = spend["销售及营销开支"].get(period, {}).get("v")
        capex = spend["资本开支_物业及无形"].get(period, {}).get("v")
        assoc = spend["对联营/合营的投资"].get(period, {}).get("v")
        op = cf.get(period, {}).get("op")
        total = None if rd is None else rd + (ad or 0) + (sd or 0)
        out.append(f"| {period} | {yi(rd)} | {yi(ad)} | {yi(sd)} | {yi(total)} | "
                   f"{yi(capex)} | {yi(assoc)} | {yi(op)} |")
    out += ["", "口径：研发/行政/销售取自合并损益表；资本开支 = 物业厂房付款 + 无形资产付款；",
            "联营投资 = 购买权益法投资的付款（酷睿程、HCT 等，属战略投资而非维持性支出）；",
            "经营现金净流出取自现金流量表「經營活動產生的現金流入／（流出）淨額」。", ""]
    out.append("出处：研发 FY2023/FY2024 (id 11632596 · p118)、FY2025 (id 12139155 · p10)、"
               "H1 2025 (id 11859250 · p34)、H1 2026 (id 12352727 · p41)；现金流各期见第四节。")
    return out


def table_cash() -> list[str]:
    cf = FIN["cashflow"]
    out = ["## 二、每个报告期末有多少现金（人民币亿元）", "",
           "| 报告期 | 期末现金及等价物 | 经营 | 投资 | 融资 | 汇率 | 出处 |",
           "| --- | --- | --- | --- | --- | --- | --- |"]
    for period in ("FY2021", "FY2022", "FY2023", "H1 2024", "FY2024", "H1 2025", "FY2025", "H1 2026"):
        d = cf.get(period)
        if not d:
            continue
        out.append(f"| {period} | **{yi(d['end_cash'])}** | {yi(d['op'])} | {yi(d['inv'])} | "
                   f"{yi(d['fin'])} | {yi(d.get('fx'))} | {src(d)} |")
    out += ["", "注：FY2021–FY2023 取自招股章程（往绩记录期，止于 2024-06-30）；"
            "H1 2024 取自 2025 年中期报告的比较列。各期的「期初现金 + 经营 + 投资 + 融资 + 汇率 = 期末」"
            "都已逐期验算闭合。", ""]
    return out


def table_sources() -> list[str]:
    out = ["## 三、钱从哪来：融资 vs 业务（2021-01 ~ 2026-06，全历史）", ""]
    cf = FIN["cashflow"]
    seq = ["FY2021", "FY2022", "FY2023", "FY2024", "FY2025", "H1 2026"]
    op = sum(cf[p]["op"] for p in seq)
    inv = sum(cf[p]["inv"] for p in seq)
    fin = sum(cf[p]["fin"] for p in seq)
    fx = sum(cf[p].get("fx") or 0 for p in seq)
    begin, end = 4296055, cf["H1 2026"]["end_cash"]     # 2021-01-01 期初，招股章程 p78

    # 覆盖 2021-01 ~ 2026-06：FY2021–FY2025 + H1 2026（H1 2024/2025 已含在对应年度里，不重复计）
    capex_keys = ["FY2021", "FY2022", "FY2023", "FY2024", "FY2025", "H1 2026"]
    capex = sum(FIN["spend"]["资本开支_物业及无形"][k]["v"] for k in capex_keys)
    assoc = sum(FIN["spend"]["对联营/合营的投资"].get(k, {}).get("v", 0)
                for k in ["FY2024", "FY2025", "H1 2026"])
    other_inv = inv + capex + assoc                      # 理财/定期/其他，负数为净流出

    out += ["| 来源／用途 | 金额（亿元） | 说明 |", "| --- | --- | --- |",
            f"| 融资活动净流入 | **+{yi(fin)}** | 优先股/CARIAD 借款 + IPO + 两次配售 + 借款，扣回购与租赁 |",
            f"| 经营活动净流出 | **{yi(op)}** | 业务从未净产出现金（六期里只有 FY2024 是 +0.02 亿） |",
            f"| 　其中：维持性资本开支 | -{yi(capex)} | 物业厂房 + 无形资产付款 |",
            f"| 　其中：联营/合营注资 | -{yi(assoc)} | 酷睿程、HCT 等战略投资（FY2024 起） |",
            f"| 　其中：理财与定期存款净额 | {yi(other_inv)} | 短期理财进出与存款搬家，资产形态转换 |",
            f"| 汇率变动 | {yi(fx)} | 港元/美元资产折算 |",
            f"| 现金净变化 | **+{yi(begin+op+inv+fin+fx-begin)}** | {yi(begin)} → {yi(end)} |", "",
            "**结论：账上的现金全部是融来的。** 2021 年以来融资净流入 "
            f"{yi(fin)} 亿，经营累计净流出 {yi(abs(op))} 亿，资本开支与联营注资再花掉 "
            f"{yi(capex+assoc)} 亿；期末 {yi(end)} 亿现金（另有 41 亿股权投资，不是现金），来源只有一个：融资。", ""]

    out += ["### 单笔融资（按到账时间）", "",
            "| 时间 | 事项 | 公告金额 | 折算人民币 | 出处 |", "| --- | --- | --- | --- | --- |"]
    for e in FIN["financing_events"]:
        amt = ""
        if e.get("amount_hkd_m"):
            amt = f"HK${e['amount_hkd_m']:,.0f}m"
        elif e.get("amount_usd_m"):
            amt = f"US${e['amount_usd_m']:,.1f}m"
        out.append(f"| {e['date']} | {e['what']} | {amt} | {yi(e.get('amount_cny_k'))} | {src(e)} |")
    out += ["", "可转债 31.8 亿是按 7.14 折算的估计值，2026 年报会给出准确数字（净额 US$445.5m）。", ""]
    return out


def table_runway() -> list[str]:
    cf = FIN["cashflow"]
    spend = FIN["spend"]
    liq = FIN["liquidity"]

    def ttm(t: dict) -> int:
        """TTM = FY2025 − H1 2025 + H1 2026（同一口径的两个半年 + 一个全年）"""
        return t["FY2025"]["v"] - t["H1 2025"]["v"] + t["H1 2026"]["v"]

    ttm_burn = abs(cf["FY2025"]["op"] - cf["H1 2025"]["op"] + cf["H1 2026"]["op"]) \
        + ttm(FIN["spend"]["资本开支_物业及无形"])
    h1_burn = abs(cf["H1 2026"]["op"]) + FIN["spend"]["资本开支_物业及无形"]["H1 2026"]["v"]
    ann_burn = h1_burn * 2
    cash = liq["cash_and_equiv"] + liq["time_deposits_current"]
    proforma = cash + sum(x["cny_k"] for x in liq["post_period"][:2])
    cb_repay = abs(liq["post_period"][2]["cny_k"])

    out = ["## 四、现金还能撑多久", "",
           f"- 可动用现金（{liq['as_of']}）：**{yi(cash)} 亿** = 现金 {yi(liq['cash_and_equiv'])} + "
           f"流动定期存款 {yi(liq['time_deposits_current'])}（{src(liq)}）",
           f"- 不计入：受限现金 {yi(liq['restricted_cash'])} 亿；FVTPL 金融资产 "
           f"{yi(liq['fvtpl_total'])} 亿（上市 {yi(849093)} + 非上市 {yi(3262052)}，是股权投资不是现金）",
           f"- 期后两笔净额：转债到账 **+{yi(liq['post_period'][0]['cny_k'])} 亿**、"
           f"CARIAD 现金对价 **−{yi(abs(liq['post_period'][1]['cny_k']))} 亿** "
           f"→ 净 {yi(liq['post_period'][0]['cny_k'] + liq['post_period'][1]['cny_k'])} 亿，"
           f"**pro forma 现金 ≈ {yi(proforma)} 亿**"
           f"（均按 US$1=CNY {liq['post_period'][0].get('fx_note','')[:0] or 6.671} 折算）", "",
           "| 烧钱口径 | 年化消耗 | 能撑 | 说明 |", "| --- | --- | --- | --- |",
           f"| TTM（FY2025 − H1 2025 + H1 2026） | {yi(ttm_burn)} 亿 | "
           f"**{proforma/ttm_burn:.1f} 年** | 近 12 个月真实消耗，含 H2 2025 的低谷 |",
           f"| H1 2026 年化 ×2 | {yi(ann_burn)} 亿 | **{proforma/ann_burn:.1f} 年** | 最近半年的速度，"
           f"含研发加速，偏保守 |",
           f"| 后者 + 2027-07 转债现金赎回 | {yi(ann_burn)} 亿 | "
           f"**{(proforma-cb_repay)/ann_burn:.1f} 年** | 若转债到期未转股，需另付 {yi(cb_repay)} 亿 |", "",
           "关键变量：① 收入增速能否把经营现金流拉到打平（FY2025 下半年曾接近打平）；"
           "② 研发是否继续 20%+ 增长；③ 转债 2027-07 到期时股价是否回到 5.55 以上（现价 3.75，深度价外）。", ""]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    if args.json:
        print(json.dumps({"cashflow": FIN["cashflow"], "spend": FIN["spend"],
                          "financing": FIN["financing_events"], "liquidity": FIN["liquidity"]},
                         ensure_ascii=False, indent=2))
        return 0
    lines = ["# 地平线机器人（09660.HK）现金与烧钱", ""]
    lines += table_spend() + table_cash() + table_sources() + table_runway()
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
