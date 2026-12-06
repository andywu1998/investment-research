---
doc_id: doc_inv_ec29ebad6ac4
title: 小鹏集团公告库 · agent 入口
summary: 港股小鹏集团（09868.HK）港交所披露档案的 Agent 检索命令、字段契约与繁简/多语回退规则。
wiki:
  sync: true
  order: 10
---

# 小鹏集团公告库 · agent 入口

港股 **09868.HK（小鵬集團－Ｗ，原小鵬汽車－Ｗ）** 在港交所披露的全部文件：原件 PDF、
Markdown 转换稿、机器索引。这个目录的用途是「查证 + 可引用」，不是「通读一遍」。

## 三条不变式

1. **事实源是港交所披露易。** `公告/manifest.jsonl` 是唯一账本；`index.md`、
   `公告/announcements.csv`、`公告/summary.json` 都是它的派生视图。改数据 = 重跑脚本让四者一起重生，
   派生文件里没有手工编辑的余地。
2. **数字只活在一处。** 条数、页数、体量看 `公告/summary.json` 或 `index.md` 顶部；文档里不再抄第二份。
3. **引用必须可回查。** 形如：`09868.HK · 2026-11-16 第三季度業績公告 · 第 5 页 · id 12414225`。
   给了页码和 id，任何人（包括下一个 agent）都能在 `公告/markdown/` 里精确定位。

## 做分析（不是查公告）

要的是「这家公司现在什么情况、变了什么」而不是单条原文时，走 `company-brief` skill：

```bash
python3 scripts/brief.py --days 365    # 身份 / 披露面 / 本地材料分桶 / 上次结论
python3 scripts/valuation.py           # 现价、总市值、总股本、PS(TTM)（带汇率与行情时间）
```

`brief.py` 这一步是「先看手里有什么」：它把 `notes/` 里提到这家公司的文件分成
结论／数据／原料三桶，并指出上次结论是哪一篇。**先读结论桶，再补增量，最后才下判断**——
顺序反了就会每次从零开始，还容易和自己的历史判断打架。

分析结果落 `笔记/YYYY-MM-DD-快照.md`（模板在 skill 的 `references/snapshot-template.md`），
下次 `brief.py` 会把它认成「上次结论」，差异自动成为输入。

## 找一条公告（代价从低到高）

```bash
python3 scripts/query.py --stats                # 先看有什么：主题 / 年份 / 港交所标签分布
python3 scripts/query.py --theme 业绩与财报      # 结构化收窄：--theme --tag --category --since --until
python3 scripts/query.py --grep 交付             # 全文检索，简体自动扩展到繁体；--context 2 带上下文
python3 scripts/query.py --id 12414225 --show   # 读全文；--path 只给路径，喂给 read
```

**完成判据**：拿到 Markdown 路径 + 页码（可以写进笔记），或者确认「库里没有这条」。

`--grep` 的输出已经是 `路径 + 第 N 页 + 上下文`，直接抄进笔记即可，不用再打开 PDF。

## 字段契约（`公告/manifest.jsonl`，一行一条披露）

| 字段 | 含义 |
| --- | --- |
| `id` | 披露易 `NEWS_ID`，稳定主键，官网镜像的文件名也是它 |
| `datetime` / `date` / `time` | 披露时间（港时 UTC+8） |
| `category` | 港交所文件大类，原样：`公告及通告`、`月報表`、`翌日披露報表`… |
| `tags` | 港交所子标签，原样：`配售`、`股份計劃`、`中期業績`… |
| `title_zh` / `title_en` / `title_hans` | 中文标题、英文标题、简体标题（本地映射生成） |
| `theme` | **派生字段**：读的时候由 `scripts/build_index.py:THEMES` 现算，不落在 manifest 里 |
| `local.pdf` / `local.parts` | 单文件原件路径 / 多檔案公告的章节清单 |
| `local.unavailable` | `true` 表示披露易上已删除，只有占位页 |
| `markdown.path` / `pages` / `chars` | 转换稿路径与规模；`pages` 决定页码引用 |
| `url_zh` / `url_en` | 港交所原文链接（英文版只留链接，未下载） |

财务数字（营收口径、TTM 构成、汇率容差）不在这里，唯一出处是 `财务口径.json`。

`THEMES` 的顺序即优先级；要加主题或改归属，只改 `THEMES`——`query.py`（现算）和
`index.md`/CSV（重跑 `build_index.py`）都跟着变，没有第二处定义。

## 刷新流程

```bash
python3 scripts/fetch_manifest.py --from 2021-06-01   # 枚举披露 → 重写 manifest.jsonl
python3 scripts/download.py --workers 6               # 下载原件（幂等；--force 重下）
python3 scripts/convert.py                            # 转 Markdown（叙述类 pymupdf4llm，表单类 poppler）
python3 scripts/check.py                              # 原件/清单/Markdown 三边对账，非 0 退出即有硬伤
python3 scripts/build_index.py                        # 重生 index.md + announcements.csv + summary.json
```

转换依赖 `pymupdf4llm`，装在目录内的 `.venv`（本目录目前软链到地平线目录的 `.venv`）：

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

直接用系统 `python3` 跑 `convert.py` 也没问题：它会自动切到 `.venv`；`.venv` 不存在就退回
`pdftotext -layout`，质量下降但流程不断。

## 真踩过的坑

- **中英列表的 `NEWS_ID` 差 1**。按 id 配对会把 422 条变 844 条；`fetch_manifest.py`
  按 (披露时间, 中英分类对应) 配对。小鹏的招股阶段有英文版独有记录，manifest 会比中文列表多 2 条。
- **多檔案记录给的是目录页**，真文档在页内几十个章节。`download.py` 已展开成
  `NN_章节名.pdf`，章节名来自目录页锚文本。
- **2021 年的 PHIP 有 606 页、32 个章节**，单独一份就能顶几百 MB 带宽；下载时用 `--workers` 并发，
  已存在文件会跳过。
- **公司改名**：2021–2025 年公告标题多为「小鵬汽車」，2026 年起改为「小鵬集團」。`--grep 小鹏汽车`
  与 `--grep 小鹏集团` 都要试，或直接用主题/日期过滤。
- **只有英文版的公告**：中文版面是「英文版已发布」占位提示时，`download.py` 自动回退到
  `url_en` 的 PDF，并在 `local.lang=en` 标记；Markdown 标题用英文标题，引用时不要写中文标题。
- **A/B 类股与 ADR 并存**：月报表里的股本要分清 A 类、B 类、库存股；港股 09868 与美股 XPEV
  是同一家公司，不要把两个市场的市值直接相加。
- **`**加粗**` 插在词中间**（pymupdf4llm 对中文粗体的处理）。`--grep` 已做「去掉标记再匹配一次」；
  手写 `rg` 时要记得这一点，否则「第三季度」这种词会漏。
- **超宽表格可能错列**（年报的合并资产负债表最明显）。引用数字前对照 `公告/raw/...pdf`。

## 写结论的地方

- 一手事实、原文 → `公告/`
- 判断、时间线、估值观点 → `笔记/`（与原始披露分开，便于以后推翻自己的结论而不动档案）
- 抓取方式与接口规格 → `docs/公告来源research.md`
