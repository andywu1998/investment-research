---
doc_id: doc_inv_d5289c9415bb
title: Momenta 公告库 · agent 入口
summary: 港股 Momenta（06880.HK）港交所披露档案的 Agent 检索命令、字段契约与刷新流程。
wiki:
  sync: true
  order: 10
---

# Momenta 公告库 · agent 入口

港股 **06880.HK（MOMENTA－W，Momenta Global Limited）** 在港交所披露的全部文件：原件 PDF、
Markdown 转换稿、机器索引。这个目录用于「查证 + 可引用」，不是通读材料。

## 三条不变式

1. **事实源是港交所披露易。** `公告/manifest.jsonl` 是唯一账本；`index.md`、
   `公告/announcements.csv`、`公告/summary.json` 都是它的派生视图，只能重跑脚本重生。
2. **数字只活在一处。** 条数、页数、体量看 `公告/summary.json` 或 `index.md` 顶部；
   财务口径看 `财务口径.json`。文档里不抄第二份。
3. **引用必须可回查。** 形如：`06880.HK · 2026-08-31 中期業績公告 · 第 9 页 · id 12308102`。

## 做分析（不是查公告）

要回答「Momenta 现在什么情况、变了什么」时，走 `company-brief` skill：

```bash
python3 scripts/brief.py --company 06880 --days 365
python3 scripts/valuation.py
```

`brief.py` 先把 `notes/` 里提到 Momenta 的文件分成结论／数据／原料三桶，并指出上次结论；
先读结论，再补增量披露。分析结果落 `笔记/YYYY-MM-DD-快照.md`。

## 找一条公告

```bash
python3 scripts/query.py --stats
python3 scripts/query.py --theme 业绩与财报
python3 scripts/query.py --theme 上市与招股文件
python3 scripts/query.py --grep 城市NOA --context 2
python3 scripts/query.py --id 12308102 --show
```

**完成判据**：拿到 Markdown 路径 + 页码，或确认库里没有这条。

## 字段契约（`公告/manifest.jsonl`）

| 字段 | 含义 |
| --- | --- |
| `id` | 披露易 `NEWS_ID`，稳定主键 |
| `datetime` / `date` / `time` | 披露时间（港时 UTC+8） |
| `category` / `tags` | 港交所文件大类与子标签，原样保留 |
| `title_zh` / `title_en` | 中文标题、英文标题 |
| `theme` | 派生字段：读时由 `scripts/build_index.py:THEMES` 现算，不落 manifest |
| `local.pdf` / `local.parts` | 单文件原件 / 多檔案公告章节 |
| `local.unavailable` | `true` 表示披露易已删除，仅有占位页 |
| `markdown.path` / `pages` / `chars` | 转换稿路径、页数与规模 |
| `url_zh` / `url_en` | 港交所原文链接 |

财务数字不写入 manifest。营收、TTM 构成和出处唯一放在 `财务口径.json`。

## 刷新流程

```bash
python3 scripts/fetch_manifest.py --from 2026-05-01
python3 scripts/download.py --workers 4
python3 scripts/convert.py
python3 scripts/check.py
python3 scripts/build_index.py
```

`.venv` 目前软链到 `../地平线机器人/.venv`；转换依赖 `pymupdf4llm`，表单类公告用
`pdftotext -layout`。系统 Python 跑 `convert.py` 会自动切到该环境。

## 真踩过的坑

- **PHIP 有两份官方记录。** `12237289` 是 31 个章节的「多檔案」目录版，`12237290` 是同一份
  430 页 PHIP 的单 PDF 版。两者内容相同，引用优先用单 PDF 版 `12237290` 的页码，避免搜到重复结果。
  `summary.json` 的页数会把这两份都算进去，不能当作唯一内容的页数。
- **2026-06-29「展示文件」已被发行人删除。** 披露易只剩占位页，`local.unavailable=true`，
  不是漏抓。
- **全球發售文件 450 页。** `12219483` 是上市文件，和 `12219453` 的 11 页正式通告不是同一份。
- **公司 2026-07-08 才上市。** 归档从 2026-05-01 起覆盖 PHIP 与上市阶段；2026 年没有年报，
  首份全年业绩尚未发布。
- **`-W` 是同股不同权标识。** 引用公司名时写 `MOMENTA－W`，品牌名写 Momenta；两者不是两家公司。
- **繁体原文。** `query.py --grep` 已做简体到繁体的单字扩展，词序差异仍需主题/标签过滤补足。

## 写结论的地方

- 一手事实、原文 → `公告/`
- 判断、时间线、估值观点 → `笔记/`
- 抓取接口、口径、建库差异 → `docs/`
