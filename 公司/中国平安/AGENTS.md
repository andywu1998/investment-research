---
doc_id: doc_inv_04e0a43e46c0
title: 中国平安公告库 · agent 入口
summary: 港股中国平安（02318.HK）港交所披露档案的 Agent 检索命令、字段契约与刷新流程。
wiki:
  sync: true
  order: 10
---

# 中国平安公告库 · agent 入口

港股 **02318.HK（中國平安）** 在港交所披露的文件：原件 PDF（仅留本机）、Markdown 转换稿、机器索引。这个目录的用途是「查证 + 可引用」，不是「通读一遍」。

## 三条不变式

1. **事实源是港交所披露易。** `公告/manifest.jsonl` 是唯一账本；`index.md`、`公告/announcements.csv`、`公告/summary.json` 都是它的派生视图。改数据 = 重跑脚本让四者一起重生，派生文件里没有手工编辑的余地。
2. **数字只活在一处。** 条数、页数、体量看 `公告/summary.json` 或 `index.md` 顶部；财务指标唯一出处是 `财务口径.json`。
3. **引用必须可回查。** 形如：`02318.HK · 2026-08-12 中期業績公告 · 第 3 页 · id <NEWS_ID>`。给了页码和 id，任何人都能在 `公告/markdown/` 里精确定位。

## 做分析（不是查公告）

```bash
python3 scripts/brief.py --days 365    # 身份 / 披露面 / 本地材料分桶 / 上次结论
python3 scripts/valuation.py           # 现价、总市值、总股本、PS(TTM)（带汇率与行情时间）
```

分析结果落 `笔记/YYYY-MM-DD-快照.md`，下次 `brief.py` 会把它认成「上次结论」。

## 找一条公告（代价从低到高）

```bash
python3 scripts/query.py --stats                # 先看有什么：主题 / 年份 / 港交所标签分布
python3 scripts/query.py --theme 业绩与财报      # 结构化收窄：--theme --tag --category --since --until
python3 scripts/query.py --grep 回購             # 全文检索，简体自动扩展到繁体；--context 2 带上下文
python3 scripts/query.py --id <NEWS_ID> --show  # 读全文；--path 只给路径，喂给 read
```

## 刷新流程

```bash
python3 scripts/fetch_manifest.py --from 2024-01-01   # 枚举披露 → 重写 manifest.jsonl（如需更早可改 --from）
python3 scripts/download.py --workers 8               # 下载原件（幂等；--force 重下）
python3 scripts/convert.py                            # 转 Markdown（叙述类 pymupdf4llm，表单类 poppler）
python3 scripts/check.py                              # 原件/清单/Markdown 三边对账，非 0 退出即有硬伤
python3 scripts/build_index.py                        # 重生 index.md + announcements.csv + summary.json
```

## 已知注意点

- **两地上市口径**：中国平安为 A+H 两地上市公司（港股 `02318.HK`、A 股 `601318.SH`，港股上市日 `2004-06-24`）；本库收录港交所披露易（`02318`）公告，内部 `stockId` 由 `scripts/fetch_manifest.py` 通过 `prefix.do` 自动解析。
- **数据体量较大**：历史公告跨度长（`summary.json` 记录 `2007-06-25 .. 2026-12-03`），检索财报或重大事项时建议加 `--theme 业绩与财报` 等参数收窄。
- **PDF 仅留本机**：公开仓库 `.gitignore` 排除了 `*.pdf`，但所有转换稿 `.md` 与 `manifest.jsonl` 均跟踪入库，站点会自动把 PDF 链接映射到港交所披露易官方原文。
