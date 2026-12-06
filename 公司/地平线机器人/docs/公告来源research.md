---
doc_id: doc_inv_ac4c6f0e20c6
title: 地平线机器人（09660.HK）公告：来源、下载方式、可定位性
summary: 1. 一手源是港交所披露易（HKEXnews），不是公司官网。它的「标题检索」接口可以一次枚举该公司
wiki:
  sync: true
  order: 50
---

# 地平线机器人（09660.HK）公告：来源、下载方式、可定位性

> 研究日期 2026-11-15。结论先行，证据在后。所有数字与 URL 都是当天实测。
> 这份文档回答三个问题：**从哪下**、**怎么下全**、**下完怎么定位**。

## 0. 结论

1. **一手源是港交所披露易（HKEXnews）**，不是公司官网。它的「标题检索」接口可以一次枚举该公司
   全部披露记录（当天实测 107 条，2024-10-01 ~ 2026-11-05），中文 PDF 与英文 PDF 成对，
   并自带港交所分类标签（`公告及通告 - [配售 / 根據一般性授權發行股份]` 这种）。
   服务器端渲染、无 token、无 cookie、可直接 `urllib` 抓。
2. **公司官网（horizon.auto）的「公告及通函」是同一批文件的镜像**，页面上没有数据：
   列表在 `horizon.vislan.com` 的 iframe 里，再由一个公开 relay 代理。实测 107 = 107、
   同一份文件两个域名的 **SHA-256 完全一致**，且没有 HKEX 之外的文档增量。
   所以官网只用于**对账**，不作为下载源。
3. **唯一「下不到」的**：2024-10-16「展示文件」——披露易上是被发行人删除的占位页
   （"您所搜尋的文件已被上市發行人刪除，並不再展示"），官网同一条指向的也是删除提示页。
   本目录把它记成一条记录并在索引里标注「文件已删除」，不假装有内容。
4. **转换器按文档类型分工**：叙述类（公告、业绩、年报、通函、招股章程）用 `pymupdf4llm`
   （能出真 Markdown 表格、标题层级、脚注）；表单类（月報表、翌日披露報表这种港交所网格表）
   用 `pdftotext -layout`（pymupdf4llm 会把这类宽表的单元格切碎，把「公司」拆成「公／司」）。
   实测对比见第 4 节。

## 1. 披露易怎么下（可复现的接口规格）

### 1.1 先把股票代码换成内部 stockId

披露易的搜索不接受「09660」，要它自己的 `stockId`：

```bash
curl -s 'https://www1.hkexnews.hk/search/prefix.do?callback=callback&lang=ZH&type=A&name=09660&market=SEHK'
# callback({"more":"1","stockInfo":[{"stockId":1000238030,"code":"09660","name":"地平線機器人－Ｗ"}]});
```

`stockId = 1000238030`。这一步写进了 `scripts/fetch_manifest.py:resolve_stock_id()`，
换公司也能用。

### 1.2 标题检索接口：一次拿全量

```
GET https://www1.hkexnews.hk/search/titleSearchServlet.do
  ?sortDir=0&sortByOptions=DateTime&category=0&market=SEHK
  &stockId=1000238030&documentType=-1
  &fromDate=20241001&toDate=20261115
  &title=&searchType=1&t1code=-2&t2Gcode=-2&t2code=-2
  &rowRange=200&lang=zh
```

要带 `User-Agent`（默认 UA 会 403）。响应是个 JSON，`result` 字段是**字符串化的数组**，
要二次 `json.loads`：

```python
raw = json.loads(resp)          # {"result": "[{...},{...}]"}
rows = json.loads(raw["result"])
```

单条记录的关键字段：

| 字段 | 例 | 用途 |
| --- | --- | --- |
| `NEWS_ID` | `12402097` | 稳定主键；官网镜像的文件名就是它 |
| `DATE_TIME` | `05/11/2026 17:13` | 港时（UTC+8），格式是「日/月/年 时:分」 |
| `TITLE` | `截至2026年10月31日止月份之股份發行人的證券變動月報表` | 中文标题 |
| `LONG_TEXT` | `月報表` / `公告及通告 - [配售 / 根據一般性授權發行股份]` | **港交所自己的分类** |
| `FILE_LINK` | `/listedco/listconews/sehk/2026/1105/2026110501247_c.pdf` | 相对路径，前面拼 `https://www1.hkexnews.hk` |
| `FILE_INFO` | `153KB` / `多檔案` | 大小；`多檔案` 表示给的是目录页不是单 PDF |
| `TOTAL_COUNT` | `107` | 命中总数 |

分页：`rowRange=1000` 时接口**不翻页**，一次返回全部；如果 `TOTAL_COUNT != len(rows)`
就是被截断了，脚本里会打印警告。

### 1.3 三个必须知道的坑

1. **中英文列表的 `NEWS_ID` 不是同一个号，差 1**（如中文 `11413060` ↔ 英文 `11413059`）。
   用 `NEWS_ID` 配对会把 107 条变成 214 条。正确做法是按
   `(DATE_TIME, 分类的中英对应)` 分组，组内按 `NEWS_ID` 升序一一对应。
   中英分类对应表见 `fetch_manifest.py:CATEGORY_EN2ZH`。
2. **`多檔案` 的 `FILE_LINK` 是 html 目录页**，真正的文档是页内几十个章节 PDF。
   招股章程、申請版本、聆訊後資料集都是这种形态（本目录 4 条）。目录页里
   `<a href="...pdf">锚文本</a>` 的锚文本就是章节名（封面／風險因素／業務／財務資料……），
   直接当文件名用，比 `part_01.pdf` 可读得多。
3. **有「已删除」占位页**：`FILE_LINK` 指到一个只有一句话的 `tc.html`。
   脚本要能识别（页内没有 PDF 链接 + 文案含「刪除」），并把它记成 `unavailable`，
   而不是当成下载失败一直重试。

## 2. 公司官网那条路（为什么不用它）

`https://www.horizon.cc` → 301 → `https://www.horizon.auto`。公告页
`/investor-relations/announcement` 的 HTML 里 **0 个 PDF 链接**，只有一个
`<iframe src="https://horizon.vislan.com/announcement/index.html?lang=zh-cn">`。
iframe 里是 Vue3 + axios 的 SPA，调 `client/announcement/list`，相对路径被前端改写成
`https://horizon.vislan.com/relay/index?path=<urlencoded>`（注释写「apiToken 由服务端注入」）。
该 relay 是公开的，`limit=1000` 可用，一次返回 `totalCount: 107` 与 206 个文件 URL，
文件实体在厂商 CDN `ir-upload.realxen.net` 上。

对账结果（2026-11-15）：

- 记录数 **107 = 107**，唯一标题 73 = 73；
- 同一条公告从两个源取回的 PDF **SHA-256 相同**
  （月報表 2026-11：`6655bafa…09fe12`，157,150 bytes）；
- 官网只多出 `/investor-relations/calendar` 里的 4 条业绩电话会入口（活动页，非文档）；
- 官网分 zh-cn / zh-hk / en 三套标题，**简体标题**可以当检索别名用（本目录用本地简繁映射，
  见第 3 节，不依赖官网）。

结论：官网 = 镜像 + 简体入口，不新增事实。抓 HKEXnews 就够了。

## 3. 下完之后怎么定位（目录契约）

**人**从 `../index.md` 进：按 10 个主题分组，每行有日期、标题、港交所标签、页数、
原文链接和 Markdown 链接。
**Agent** 从 `../AGENTS.md` 进：先 `--stats` 看分布，再按主题/标签/时间收窄，
需要原文细节就 `--grep`，需要引用就 `--id ... --show`（按页带 `<!-- page: N -->`）。

三个设计决定值得记下来：

- **文件名带 id 和日期**：`markdown/2026/0831_12308381_截至2026年6月30日止六個月中期業績公告.md`，
  排序即时间线，`id` 可回查披露易，中文标题让 `ls` 就能认。
- **Markdown 里保留页码标记**：`<!-- page: N -->`。没有它，「业绩公告第 5 页那个数」
  就只能靠翻 PDF；有了它，agent 的引用能精确到页。
- **简体查询要能命中繁体原文**：公告是繁体，用户提问是简体。`scripts/zhconv.py` 用
  opencc 的**单字表**（已随脚本提交，101KB，离线可用）把查询里的每个简体字展开成
  繁体变体字符类——`回购` → `回[购購]`——而不是做整句转换，避免了「回購／購回」这种
  词序差异和一词多繁的歧义。代价是词序差异仍需 `--tag` 这类结构化过滤来补。

## 4. 转换器选型（实测）

样本：中期业绩公告（表格密集）、2025 年报（12MB / 长文档）、配售公告（纯正文）、
月报表（港交所标准网格表）。四个候选：`pdftotext -layout`、`pymupdf4llm`、`markitdown`
（`docling` 没装，避免几 GB 的模型下载）。

| 维度 | pdftotext -layout | pymupdf4llm | markitdown |
| --- | --- | --- | --- |
| 中文保真 | 好 | 好（会在汉字间留空格，需后处理） | 好 |
| 表格 | 对齐文本，需包 ```text 才不塌 | **真 Markdown 表格**，业绩表可用 | 有表格但单元格易碎、行会掉到表外 |
| 标题/加粗/脚注 | 无 | **有**（`#`/`**`/`<sup>`） | 无 |
| 月報表这类网格表 | **最准**（一行一记录） | 单元格被切碎（「公\|司」） | 比 pymupdf 略好，仍碎 |
| 速度 | 快（10 页 <1s） | 慢（0.7~0.9s/页；12MB 年报 179s） | 中 |
| 依赖 | 系统 poppler | pip 包（走 `.venv`） | pip 包 |

所以本目录**按类别分工**（`scripts/convert.py:pick_engine`）：`月報表`、`翌日披露報表`
走 poppler，其余走 pymupdf4llm；没装 pymupdf4llm 时全部退回 poppler，pipeline 不会断。

后处理的两条规则（`convert.py:cleanup`）：表格单元格里的 `<br>` 换成空格；
非表格行里**两个汉字之间的空格删掉**（否则「對其準確性 或完整性」这种会在检索时漏）。

## 5. 原始证据

官网探测的过程证据（HKEXnews 107 条原始 JSON、官网 zh-cn 列表 107 条 JSON、relay 前端脚本片段、
逐条对账笔记）留在仓库 `.scratch/horizon-ir-site/`：

- `probe.md` —— 官网 iframe/relay 链路的完整探测记录（329 行）
- `hkexnews-107.json` / `list-zh-cn-107.json` —— 两个源的原始列表，可复算 107=107
- `ir-frontend.js` —— relay 改写相对路径那段前端代码

## 6. 已知限制

- pymupdf4llm 对超宽表（年报里的合并资产负债表）仍会有错列，**引用数字前建议对照 PDF 原件**。
- 多檔案公告是一份 Markdown 里拼接 34 个章节，`<!-- page: N -->` 的 N 是**章节内页码**，
  引用时要带章节名（`第 9 部分：風險因素` + 页号）。
- 英文版只在 manifest 里留了 `url_en`，没有下载（体积翻倍）。需要时
  `download.py --lang en` 这条路还没实现，得按 `url_en` 重抓。
- 公告没有做 OCR：这些 PDF 都有文字层，图片型扫描件（暂无）转出来会是空的，`check.py` 会报。
