---
doc_id: doc_inv_688012_agents
title: 中微公司公告库 · agent 入口
summary: A 股中微公司（688012.SH）巨潮官方披露档案的 Agent 检索命令、字段契约与刷新流程。
wiki:
  sync: true
  order: 10
---

# 中微公司公告库 · agent 入口

A 股 **688012.SH（中微公司）** 在巨潮资讯网（CNINFO）披露的文件：原件 PDF（仅留本机）、Markdown 转换稿、机器索引。这个目录的用途是「查证 + 可引用」，不是「通读一遍」。

## 三条不变式

1. **事实源是巨潮资讯网（CNINFO）。** `公告/manifest.jsonl` 是唯一账本；`index.md`、`公告/announcements.csv`、`公告/summary.json` 都是它的派生视图。
2. **数字只活在一处。** 条数、页数、体量看 `公告/summary.json` 或 `index.md` 顶部；财务指标唯一出处是 `财务口径.json`。
3. **引用必须可回查。** 形如：`688012.SH · 2026-08-xx 2026年半年度报告 · 第 3 页 · id <announcementId>`。

## 做分析

```bash
python3 scripts/brief.py --days 365    # 身份 / 披露面 / 本地材料分桶 / 上次结论
python3 scripts/valuation.py           # 现价、总市值、总股本、PS(TTM)
```

## 找一条公告

```bash
python3 scripts/query.py --stats                # 先看有什么：主题 / 年份 / 类别分布
python3 scripts/query.py --theme 业绩与财报      # 结构化收窄
python3 scripts/query.py --grep 营业收入         # 全文检索
python3 scripts/query.py --id <ANN_ID> --show   # 读全文
```

## 刷新流程

```bash
python3 scripts/fetch_manifest.py --from 2025-01-01
python3 scripts/download.py --workers 8
python3 scripts/convert.py --workers 6
python3 scripts/check.py
python3 scripts/build_index.py
```
