---
doc_id: doc_inv_952a2bf3a84f
title: Momenta 公告来源与抓取规格
summary: "- 市场：SEHK"
wiki:
  sync: true
  order: 50
---

# Momenta 公告来源与抓取规格

> 2026-11-17。记录这份档案的唯一来源、接口规格、抓取结果和已知限制。
> 目录设计与抓取脚本沿用 `../地平线机器人/`，本文只写 Momenta 的差异。

## 1. 来源：港交所披露易（HKEXnews）

- 市场：SEHK
- 股票代码：`06880`
- 披露易内部 `stockId`：`1000308818`
- 中文简称：MOMENTA－W
- 英文名：Momenta Global Limited
- 上市日：2026-07-08
- 档案起点：2026-05-01（覆盖 PHIP 与全球发售阶段）

不采公司官网。官网新闻与公告页可能是披露易的镜像或滞后版本；本目录只认披露易。

## 2. 接口

### 2.1 代码 → stockId

```text
GET https://www1.hkexnews.hk/search/prefix.do
    ?callback=callback&lang=ZH&type=A&name=06880&market=SEHK
```

返回：

```json
{"more":"1","stockInfo":[{"stockId":1000308818,"code":"06880","name":"MOMENTA-W"}]}
```

`stockId` 可能随公司行动变化；`公司.json` 留空时脚本会现查。

### 2.2 枚举披露

```text
GET https://www1.hkexnews.hk/search/titleSearchServlet.do
    ?sortDir=0&sortByOptions=DateTime&category=0&market=SEHK
    &stockId=1000308818&documentType=-1
    &fromDate=20260501&toDate=20261117
    &title=&searchType=1&t1code=-2&t2Gcode=-2&t2code=-2
    &rowRange=1000&lang=zh
```

- `rowRange=1000` 时不分页，`TOTAL_COUNT` 即总条数。
- 中英文列表各取一次；同一份文件的 `NEWS_ID` 通常相差 1，不能按 id 直接配对。
- 脚本按 `(披露时间, 主分类)` 分组，再按 id 升序配对。

### 2.3 文件链接

接口返回相对路径，前缀 `https://www1.hkexnews.hk`。PDF 与「多檔案」目录页都会出现；
目录页由 `download.py` 展开成 `NN_章节名.pdf`。

## 3. 抓取结果（2026-11-17）

- 中文列表：25 条；英文列表：25 条
- `manifest.jsonl`：25 条
- 时间跨度：2026-06-23 .. 2026-11-16
- 下载成功：24 条，约 66 MB；1 条被披露易删除
- Markdown：24 篇，1,613 个页标记
- `check.py`：0 错误、0 警告

分类分布：

| 条数 | 港交所分类 |
| ---: | --- |
| 12 | 公告及通告 |
| 4 | 月報表 |
| 3 | 申請版本、整體協調人公告及聆訊後資料集 |
| 2 | 通函 |
| 1 | 上市文件 |
| 1 | 展示文件 |
| 1 | 憲章文件 |
| 1 | 財務報表/環境、社會及管治資料 |

## 4. 转换器分工

沿用既有目录的规则：

| 类型 | 引擎 | 原因 |
| --- | --- | --- |
| 叙述类（业绩、通函、年报、招股书） | `pymupdf4llm` | 标题、Markdown 表格、页码标记 |
| 表单类（月報表、翌日披露報表） | `pdftotext -layout` | 宽表保留列对齐 |

`.venv` 不存在时全部退回 poppler，流程不断，但阅读体验下降。

## 5. 已知坑

1. **PHIP 双版本。** `12237289` 是 31 章节的目录版，`12237290` 是 430 页单 PDF 版。
   两者内容相同，但各自都是独立披露记录；全文检索会命中两次。引用优先用 `12237290`。
2. **页数汇总会重复计算。** `summary.json` 的 1,613 页包含两份 PHIP（430 + 430）。
   讨论「唯一内容页数」时要扣掉其中一份。
3. **展示文件已删除。** `12219570` 在披露易只剩占位页，`local.unavailable=true`。
4. **全球發售两份文件。** `12219453` 是 11 页正式通告，`12219483` 是 450 页上市文件。
5. **新上市公司没有年报。** 2026 年只有 PHIP、上市文件和首份中报；下一份关键披露是全年业绩。
6. **繁体原文。** `query.py --grep` 有单字简繁扩展，但不处理词序差异；先主题过滤再 grep。

## 6. 复核命令

```bash
python3 scripts/fetch_manifest.py --from 2026-05-01 --to 2026-11-17
python3 scripts/check.py
python3 scripts/query.py --stats
```
