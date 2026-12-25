---
doc_id: doc_inv_xpev_agents
title: 小鹏集团美股公告库 · agent 入口
summary: 美股小鹏集团（XPEV.US）SEC EDGAR 披露档案的 Agent 检索命令、高管增减持追踪与刷新流程。
wiki:
  sync: true
  order: 10
---

# 小鹏集团美股公告库 · agent 入口

美股 **XPEV.US（XPENG INC.，NYSE，CIK `0001810997`）** 在 SEC EDGAR 披露的核心文件与权益变动申报表，**与港股 `公司/小鹏集团/`（09868.HK）完全独立建档**。

## 三条不变式

1. **事实源是美国 SEC EDGAR。** `公告/manifest.jsonl` 是唯一账本；`index.md`、`公告/announcements.csv`、`公告/summary.json` 都是派生视图。
2. **权益变动必收。** 本目录脚本除 `20-F/6-K/F-1` 外，默认抓取 `Form 3/4/5`、`Form 144` 及 `SC 13D/13G`（原始 XML 下载并转为结构化英文 Markdown）。
3. **引用必须可回查。** 形如：`XPEV.US · 2026-12-23 Form 4 · id 0001193125-26-507827`。

## 做分析

```bash
python3 scripts/brief.py --company XPEV --days 365
python3 scripts/valuation.py
```

## 找一条公告

```bash
python3 scripts/query.py --stats
python3 scripts/query.py --category 4
python3 scripts/query.py --category 144
python3 scripts/query.py --grep "Quack Holding" --context 2
python3 scripts/query.py --id 0001193125-26-507827 --show
```

## 刷新流程

> 若容器默认代理对 `data.sec.gov` 存在偶发超时/断连，可加 `env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY` 直连执行。

```bash
python3 scripts/fetch_manifest.py --from 2020-08-01
python3 scripts/download.py
python3 scripts/convert.py
python3 scripts/check.py
python3 scripts/build_index.py
```
