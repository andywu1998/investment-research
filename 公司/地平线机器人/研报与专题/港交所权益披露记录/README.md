---
doc_id: doc_inv_ce4f9899e7ce
title: 地平线机器人（09660.HK）港交所权益披露记录 · 来源归档
summary: 地平线机器人（09660.HK）港交所权益披露全量记录的抓取说明、复现脚本与归档索引。
wiki:
  sync: true
  order: 0
---

# 地平线机器人（09660.HK）港交所权益披露记录 · 来源归档

- 用途：`notes/documents/地平线机器人（09660.HK）港交所权益披露全量记录（2024-10—2026-08）.md` 的一手来源
- 抓取时间：2026-10-16 CST
- 抓取方式：本机 `python3` + `urllib`（自建 ASP.NET 会话与 `__VIEWSTATE` 回发），未经过任何第三方数据商
- 复现脚本：`_raw/fetch_di.py`

## 官方查询入口

| 环节 | URL |
| --- | --- |
| 披露权益说明页（现行入口） | `https://www2.hkexnews.hk/Shareholding-Disclosures/Disclosure-of-Interests?sc_lang=zh-HK` |
| 旧入口（302 到上面那个） | `https://di.hkex.com.hk/` |
| 按上市法团搜索页 | `https://di.hkex.com.hk/di/NSSrchCorp.aspx?src=MAIN&lang=ZH&g_lang=zh-HK` |
| 结果页「所有披露權益通知」 | `https://di.hkex.com.hk/di/NSAllFormList.aspx?sa2=an&sid=480567&corpn=Horizon+Robotics+-+W&sd=01%2f01%2f2003&ed=16%2f10%2f2026&cid=0&sa1=cl&scsd=01%2f01%2f2003&sced=16%2f10%2f2026&sc=9660&src=MAIN&lang=ZH&g_lang=zh-HK&pg=<N>` |
| 「作出披露的原因」代码释义 | `https://di.hkex.com.hk/di/NSStdCode.aspx?ft=CS&lang=ZH`（`ft` 取 `CS`/`IS`/`DA`） |

访问坑（复现时先看这里）：

- 必须先访问 `https://di.hkex.com.hk/di/NSSrchMethod.aspx?src=MAIN&lang=ZH&in=1&` 建立会话，再打开 `NSSrchCorp.aspx`；直接打 `di.hkex.com.hk/di/` 会 403。
- 搜索是 POST，除了 `txtStockCode`，还要原样回填页面里的 `__VIEWSTATE` / `__EVENTVALIDATION`，以及 6 个日期下拉框 `ddlStartDateDD/MM/YYYY`、`ddlEndDateDD/MM/YYYY`。不传日期会被默认成 1900-01-01 至 2003-01-01，结果是 0 条。
- 结果分页只认查询参数 `pg=<N>`，没有 `__doPostBack`；本次共 3 页、每页 50 条。
- 行级链接（`NSForm2.aspx?fn=<表格序号>`）才能看到补充资料格原文，本次未逐条打开。

复现验证：`python3 _raw/fetch_di.py --stock-code 9660 --end <DD/MM/YYYY> --out out.csv` 可跑出同样的 150 条。
注意搜索结果的链接文字是繁体，脚本用「包含『所有披露』」来定位，不要写死简体标签。

## 归档文件

| 文件 | 说明 | 字节数 | SHA-256 |
| --- | --- | --- | --- |
| `_raw/horizon_9660_DI_全量.csv` | 150 条记录结构化导出（UTF-8 BOM，含官方原因代码释义列） | 24,505 | `230ec497ce138fdf97c24697f608eebc9b592e20c3d306fff83bd4a4bb418dd3` |
| [`地平线_09660_港交所权益披露全量表.md`](./地平线_09660_港交所权益披露全量表.md) | 同一份数据的 Markdown 表格版（原名 `horizon_9660_DI_全量.md`） | 26,713 | `d18f3d7bb75a75a8ce8cd1daad7369f9b2bec3035c16ea8ebcd0f95e62ec0dd5` |

## 口径

- 该系统只收录 **2017-07-03 起**经线上权益披露系统（DION）提交的存档；更早的通知在另一套旧系统（页面提示覆盖 2003-04-01 至 2017-10-02）。地平线 2024-10-24 才上市，本次未再查旧系统。
- 「所有披露权益通知」把三类表格混在一张清单里：法团大股东 `CS`、个人大股东 `IS`、董事/最高行政人员 `DA`。
- 百分比列是港交所原始字段「佔已發行的有投票權股份百分比」，不同申报主体的分母口径并不一致（地平线是同股不同权公司）。
- 「有關事件的日期」用的是表内 `DD/MM/YYYY` 格式，与表格序号里的 `E` 后缀日期（存档日）不是同一天。
