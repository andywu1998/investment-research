---
doc_id: doc_inv_tencent_source_research
title: 腾讯控股（00700.HK）公告来源调研
summary: 港交所披露易（HKEXnews）抓取腾讯控股（00700.HK，stockId=7609）公告的接口参数与口径说明。
wiki:
  sync: true
  order: 40
---

# 腾讯控股（00700.HK）公告来源调研

- **唯一事实源**：香港交易所披露易（`https://www1.hkexnews.hk`）。
- **识别参数**：股票代码 `00700`，港交所披露易内部 `stockId=7609`（通过 `/search/prefix.do?lang=ZH&type=A&name=00700&market=SEHK` 解析）。
- **时间范围选择**：腾讯自 2004-06-16 上市以来跨度超过 22 年，且近年每日回购产生大量「翌日披露報表」。为兼顾检索效率与研究时效，本档案默认收录 **2024-01-01 至今** 的完整披露（覆盖 2023–2025 年报与 2024–2026 各期业绩公告）；如需更早历史，可通过 `python3 scripts/fetch_manifest.py --from 2021-01-01` 扩展。
- **双柜台说明**：人民币柜台 `80700.HK` 与港元柜台 `00700.HK` 共享同一发行人披露流，抓取 `00700` 即可覆盖全部官方公告。
