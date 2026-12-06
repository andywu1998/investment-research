---
doc_id: doc_inv_9be3ee19e9ff
title: 地平线芯片价格与收入推算 · 公开来源归档
summary: 地平线机器人芯片价格、海外机构预测与收入推算的一手/二手公开来源归档（原料存 _raw/）。
wiki:
  sync: true
  order: 0
---

# 地平线芯片价格与收入推算 · 公开来源归档

- 用途：`notes/documents/地平线机器人（09660.HK）芯片价格、海外机构预测与收入推算.md` 的一手/二手来源
- 归档时间：2026-10-03 CST
- 采集方式：`cd monocloud-cli && ./mcli exec -- curl ...`（本机对 google / *.vercel.app 直连被污染）；36kr、今日头条正文为 JS 渲染，经 `https://r.jina.ai/<url>` 取正文（文件名标 `jina`）
- 汇率：1 USD = 6.7144 CNY（open.er-api.com，2026-10-03）
- 关联精读材料：[行业参考_中国车厂自研芯片必修课还是选修课.md](./行业参考_中国车厂自研芯片必修课还是选修课.md)
- 下表所列原始网页/文本归档均位于本目录 `_raw/` 子目录下（完整清单与 SHA-256 见 `_raw/manifest.json`）
- 未改写原文；未取证项如实标注，不填充估算

## 一、海外机构（Counterpoint / Gasgoo，位于 `_raw/`）

| 文件 | 报告 | 发布日 | 关键数值 |
| --- | --- | --- | --- |
| `counterpoint/cp-adas-94-2035.txt` | Global Autonomous Vehicle Forecast, Q2 2025 | 2025-10-01 | 全球 ADAS+AD 渗透率 65%（2025）→94%（2035）；L3+ 24%；中国 L2+ >95% |
| `counterpoint/cp-adassoc-2035.txt` | Global Autonomous Vehicle SoCs Forecast, H1 2025 | 2025-10-16 | Top5 SoC 69%→78%；全球 L2+ 8% CAGR→84%；地平线+华为 2035 占中国 >50% |
| `counterpoint/cp-adas-sensors-61b.txt` | Global Autonomous Vehicle Sensors Forecast, Q3 2025 | 2025-12-24 | 传感器市场 2035 年 610 亿美元 |
| `counterpoint/cp-l2plus-vs-l3.txt` | Why L2+ is Taking the Lead Over L3 | 2026-04-29（09-16 更新） | 66%（2025）→94%（2035）；L2/L2+ 占 2035 年近 65% |
| `counterpoint/cp-europe-adas-q1-2025.txt` | 欧洲 Q1 2025 | 2025-06-13 | 欧洲 ADAS 渗透率 67%（同比 +7%）；德国 L3 <0.5% |
| `counterpoint/cp-adas-china-l3.txt` | 中国 L3 预测 | 2024-04-25 | 中国 L3 保有量 2026 年超 100 万辆；2028 年出货占比 10% |
| `counterpoint/cp-cockpit-adas-cost_zh.txt` | 座舱/ADAS 降本（中文） | 2026 | 中国乘用车销量同比 −2%（乘联会）；行业利润率 5% |
| `counterpoint/cp-autochina2026.txt` / `cp-bev-2035.txt` / `cp-nvidia-l4.txt` | 旁证（Auto China 2026 / BEV / NVIDIA L4） | — | 叙事背景，未用于具体数字 |
| `gasgoo/gasgoo-20260728-l2-70.5.txt` | Gasgoo 转引工信部 WAIC 圆桌 | 2026-07-28 | 中国乘用车 L2 渗透率 70.5%、NOA 车型 34.2% |

## 二、芯片价格原文（位于 `_raw/`）

| 文件 | 覆盖 | 来源 URL | 关键原文 |
| --- | --- | --- | --- |
| `chip-prices/nvidia-orin-y-mydrivers.html` | 英伟达 Orin X / Orin Y | https://news.mydrivers.com/1/1028/1028765.htm | 「Orin X单颗售价接近500美元」「售价比Orin X降低了超过100美元」 |
| `chip-prices/nvidia-orin-pricing-tencent.html` | 英伟达 Orin | https://view.inews.qq.com/k/20241210A09D3B00 | 「定价在400至500美元之间（约合人民币2500-3000元）」 |
| `chip-prices/nvidia-thor-pricing-toutiao-jina.txt` | 英伟达 Thor | https://www.toutiao.com/article/7457909787184775721/ | 「业界普遍预期Thor芯片的起步价将达到500美元，而高端版估计达到800美元」 |
| `chip-prices/horizon-j6-pricing-ifeng.html` | 地平线 J2/J3、J6E/J6M、J6P | https://finance.ifeng.com/c/8iBvb6rcllp | 「J2/J3……平均售价仅为几十美元」「J6E……和J6M……均价约100美元」「J6P……单价达数百美元」 |
| `chip-prices/36kr-adas-chip-jina.txt` | 地平线 J2/J3、J6P；英伟达 Orin X/Y | https://36kr.com/p/3290917935330432 | 「地平线J2/J3价格为50美元/片，仅为Mobileye EyeQ4的一半」「Orin-X……单颗价格在400美元左右」 |
| `chip-prices/mobileye-asp-eefocus.html` | Mobileye 季度 ASP | https://www.eefocus.com/article/1805424.html | 「2024年一季度ASP最高，达61美元……2024年四季度ASP是50美元」 |

> 提醒：36kr `.html` 直连被风控，归档的是 r.jina.ai 正文；EEWORLD 原文 TLS 失败（EyeQ4 $50 一条仅见搜索摘要与转载，未归档原文）。

## 三、公司披露（SEC / 港交所 / 财报转述，位于 `_raw/`）

| 文件 | 来源 | 用途 |
| --- | --- | --- |
| `company-disclosure/mobileye-10k-fy2025-asp-excerpt.txt` | https://www.sec.gov/Archives/edgar/data/1910139/000110465926014300/mbly-20251227x10k.htm | FY2025 交付 35.7M 套、收入 $1,894M、ASP 同比 −6% → 混合 ASP $53.1/套 |
| `company-disclosure/mobileye-10q-q2fy2026-asp-excerpt.txt` | Mobileye 10-Q Q2 FY2026 | 1H FY2026 ASP 同比 −1%；Q2 −2%（更多 EyeQ 卖给中国 OEM） |
| `company-disclosure/horizon-2026h1-eastmoney-jina.txt` | http://finance.eastmoney.com/a/202609043865581380.html | 1H2026 总收入 20.55 亿、产品 9.26 亿、授权及服务 11.29 亿（占 55.0%）；全年指引 ≥50 亿 |
| `company-disclosure/horizon-2026h1-asp-excerpt.txt` | 同上（摘要） | 出货 221.8 万套 → 混合 ASP ¥417.5/套 |

**SEC 访问需声明式 UA**（浏览器 UA 会被 403）：`-A "horizon-research/1.0 (contact: admin@example.com)"`。

## 四、未取证 / 缺口

- 地平线 J2/J3/J5/J6B/J6E/J6M/J6P 官方分型号价；Mobileye EyeQ4/EyeQ5/EyeQ6 Lite/EyeQ6 High 官方分型号价；英伟达 Orin N 具体价、车规官方价；Canalys Leadership Matrix 正文份额数字（JS 渲染）；OICA 2025 年乘用车分型产量。
- `gg-ai.com`（高工智能汽车）已成停放域名；`36kr.com` 直连风控；`eeworld.com.cn` TLS 握手失败。

## 五、`_raw/` 文件哈希（SHA-256，前 16 位）

| 文件 | SHA-256 |
| --- | --- |
| `chip-prices/36kr-adas-chip-jina.txt` | f5b116efc04adcd2… |
| `chip-prices/horizon-j6-pricing-ifeng.html` | 4efa598bdd1a7cd5… |
| `chip-prices/mobileye-asp-eefocus.html` | e66fe0ca5f8b3bde… |
| `chip-prices/nvidia-orin-pricing-tencent.html` | 54ab3406fd007a78… |
| `chip-prices/nvidia-orin-y-mydrivers.html` | a7f88c00e02353e2… |
| `chip-prices/nvidia-thor-pricing-toutiao-jina.txt` | 31888c2f9e8e0058… |
| `company-disclosure/horizon-2026h1-asp-excerpt.txt` | 89a2d81c7dcd7d93… |
| `company-disclosure/horizon-2026h1-eastmoney-jina.txt` | 093b7d21ada35db8… |
| `company-disclosure/mobileye-10k-fy2025-asp-excerpt.txt` | dfd32259602168d0… |
| `company-disclosure/mobileye-10q-q2fy2026-asp-excerpt.txt` | 7152933b3af5f592… |
| `counterpoint/cp-adas-94-2035.txt` | a98d89c927d3ab05… |
| `counterpoint/cp-adas-china-l3.txt` | ef54c13b5c4a0224… |
| `counterpoint/cp-adas-sensors-61b.txt` | 0229fe46181c7dc5… |
| `counterpoint/cp-adassoc-2035.txt` | 9136d46f46b79d04… |
| `counterpoint/cp-autochina2026.txt` | 84a4fbb26f17fb33… |
| `counterpoint/cp-bev-2035.txt` | 11ca34f7f8dc8e7d… |
| `counterpoint/cp-cockpit-adas-cost_zh.txt` | 6e3da5118fcfc071… |
| `counterpoint/cp-europe-adas-q1-2025.txt` | bbacf3c8f1f254eb… |
| `counterpoint/cp-l2plus-vs-l3.txt` | 2ad7d48151b65e3e… |
| `counterpoint/cp-nvidia-l4.txt` | c8d01ead0e2c15e5… |
| `gasgoo/gasgoo-20260728-l2-70.5.txt` | 0f68c98bd9ee7356… |
