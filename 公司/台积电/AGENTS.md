---
doc_id: doc_inv_tsm_agents
title: 台积电公告库 · agent 入口
summary: 美股台积电（TSM.US）SEC EDGAR 披露档案的 Agent 检索命令、字段契约与刷新流程。
wiki:
  sync: true
  order: 10
---

# 台积电公告库 · agent 入口

美股 **TSM.US（台积电 / TAIWAN SEMICONDUCTOR MANUFACTURING CO LTD，CIK `0001046179`）** 在 SEC EDGAR 披露的核心文件（10-K / 10-Q / 8-K / DEF 14A，保留英文原文）。

## 三条不变式

1. **事实源是美国 SEC EDGAR。** `公告/manifest.jsonl` 是唯一账本；`index.md`、`公告/announcements.csv`、`公告/summary.json` 都是派生视图。
2. **数字只活在一处。** 财务指标唯一出处是 `财务口径.json`（单位亿美元）。
3. **引用必须可回查。** 形如：`TSM.US · 2026-xx-xx 10-K · section N · id <accessionNumber>`。

## 做分析

```bash
python3 scripts/brief.py --company TSM --days 365
python3 scripts/valuation.py
```

## 找一条公告

```bash
python3 scripts/query.py --stats
python3 scripts/query.py --category 10-K
python3 scripts/query.py --grep "Data Center" --context 2
python3 scripts/query.py --id <accessionNumber> --show
```

## 刷新流程

```bash
python3 scripts/fetch_manifest.py --from 1997-01-01
python3 scripts/download.py
python3 scripts/convert.py
python3 scripts/check.py
python3 scripts/build_index.py
```
