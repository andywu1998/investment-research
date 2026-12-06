---
doc_id: doc_inv_4cd875335943
title: 小鹏集团公告来源与抓取规格
summary: "- 市场：SEHK"
wiki:
  sync: true
  order: 50
---

# 小鹏集团公告来源与抓取规格

> 2026-11-16。记录这份档案的**唯一来源**、接口规格、抓取结果和已知限制。
> 目录设计沿用 `地平线机器人/` 的建库方式，本文只写小鹏的不同之处。

## 1. 来源：港交所披露易（HKEXnews）

- 市场：SEHK
- 股票代码：`09868`
- 披露易内部 `stockId`：`1000101487`
- 中文名：小鵬集團－Ｗ（2021–2025 年公告多写作「小鵬汽車－Ｗ」）
- 上市日：2021-07-07
- 档案起点：2021-06-01（覆盖上市前 PHIP 與全球發售文件）

**不采公司官网。** 公司官网的「公告及通函」通常是披露易的镜像，且可能滞后；本目录只认披露易。

## 2. 接口

### 2.1 代码 → stockId

```text
GET https://www1.hkexnews.hk/search/prefix.do
    ?callback=callback&lang=ZH&type=A&name=09868&market=SEHK
```

返回：

```json
{"more":"1","stockInfo":[{"stockId":1000101487,"code":"09868","name":"小鵬集團－Ｗ"}]}
```

`stockId` 可能随公司行动变化；`fetch_manifest.py` 在 `公司.json` 里留空时会现查。

### 2.2 枚举披露

```text
GET https://www1.hkexnews.hk/search/titleSearchServlet.do
    ?sortDir=0&sortByOptions=DateTime&category=0&market=SEHK
    &stockId=1000101487&documentType=-1
    &fromDate=20210601&toDate=20261116
    &title=&searchType=1&t1code=-2&t2Gcode=-2&t2code=-2
    &rowRange=1000&lang=zh
```

- `rowRange=1000` 时不分页，`TOTAL_COUNT` 即总条数。
- `lang=zh` / `lang=en` 各取一次。
- 中英文列表**同一份文件的 `NEWS_ID` 相差 1**，不能按 id 配对；按
  `(DATE_TIME, 主分类)` 分组后组内按 id 升序一一对应。
- 招股阶段有英文版独有记录（中文列表 2 条 / 英文列表 0 条的「申請版本」组），
  因此 manifest 可能比中文列表多 2 条。

### 2.3 文件链接

接口返回的 `FILE_LINK` 是相对路径，前缀 `https://www1.hkexnews.hk` 即原文。
PDF 与「多檔案」目录页（`.htm`）都可能出现；目录页里再用 `<a href="*.pdf">` 展开章节。

## 3. 抓取结果（2026-11-16）

- 中文列表：422 条；英文列表：422 条
- 写入 `公告/manifest.jsonl`：424 条（含 2 条英文版独有）
- 下载到原件：423 条（其中 10 条为英文回退）；1 条被披露易删除
- 时间跨度：2021-06-23 .. 2026-11-16
- 分类分布：

| 条数 | 港交所分类 |
| ---: | --- |
| 225 | 公告及通告 |
| 65 | 月報表 |
| 51 | 翌日披露報表 |
| 47 | 通函 |
| 16 | 財務報表/環境、社會及管治資料 |
| 9 | 委任代表表格 |
| 4 | 憲章文件 |
| 2 | 申請版本及聆訊後資料集（英文版另有 2 条） |
| 2 | 上市文件 |
| 1 | 展示文件 |

## 4. 转换器分工

沿用在地平线目录做过的四样本基准，不在小鹏目录重复试验：

| 类型 | 引擎 | 原因 |
| --- | --- | --- |
| 叙述类（业绩、通函、年报） | `pymupdf4llm` | 保留标题、真 Markdown 表格、页码标记 |
| 表单类（月報表、翌日披露報表） | `pdftotext -layout` | 网格表一行一记录，poppler 更准 |

`convert.py` 按 `category` 自动选择；`.venv` 不存在时全部退回 poppler，流程不断。

## 5. 已知坑

1. **首个 PHIP 很大**：2021-06-23 的聆讯后资料集 606 页，英文版另有独立记录，下载耗时明显高于普通公告。
2. **多檔案目录页**：全球發售、招股章程等以目录页发放，真文件是几十个章节 PDF；
   `download.py` 会展开成 `NN_章节名.pdf`，页码引用需带章节名。
3. **展示文件可能被删除**：披露易上仍有页面但无 PDF 时，`local.unavailable=true`，不是漏抓。
4. **公司改名**：检索旧公告用「小鵬汽車」，新公告用「小鵬集團」；`query.py --grep` 对两个词分别跑。
5. **只有英文版的公告**：中文版面只返回「英文版已发布」占位页（9 条），另有 1 条英文 PHIP。
   `download.py` 检测到 `url_zh` 不是 PDF、`url_en` 是 PDF 时，直接下载英文版并标 `local.lang=en`；
   不要把这些记录误判成「披露易已删除」。真正被删除的只有 2025-05-12 的「2025年股份激勵計劃」1 条。
5. **繁体原文**：公告是繁体，`query.py --grep` 用单字表把简体查询扩展到繁体；词序差异仍需
   主题/标签过滤补足。
6. **原始资料只到披露易**：没有公司官网、SEC 文件、卖方研报。需要这些时另建来源，不要混进本账本。

## 6. 复核命令

```bash
python3 scripts/fetch_manifest.py --from 2021-06-01 --to 2026-11-16
python3 scripts/check.py
python3 scripts/query.py --stats
```
