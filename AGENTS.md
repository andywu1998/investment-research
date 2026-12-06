---
doc_id: doc_inv_8c28ad3f23a0
title: 投资档案检索与落点规范（AGENTS）
summary: 面向 Agent 的公司档案双环落点边界、冷启动三步命令与港交所披露易引用纪律。
wiki:
  sync: true
  order: 10
---

# 投资档案 · Agent 规范

每家跟踪公司对应 `投资/公司/<公司名>/`，严格区分三类落点：

1. **自研结论与快照** → `投资/公司/<公司>/笔记/`（如 `YYYY-MM-DD-快照.md`）。
2. **外部券商研报、业绩摘录与行业数据推算** → `投资/公司/<公司>/研报与专题/<日期_机构_主题>/`（可读 `.md` 与核心 `.pdf` 放主题顶层，原始抓包与重复底稿放 `_raw/`）。
3. **港交所官方披露原件与转换稿** → `投资/公司/<公司>/公告/`（仅由 `scripts/*.py` 自动维护，严禁手改 `index.md`、`announcements.csv`、`summary.json`）。

## 冷启动三步

```bash
ls 投资/公司/
cat 投资/公司/<公司>/公司.json
cd 投资/公司/<公司> && python3 scripts/brief.py --days 365
```

进入具体公司后先读其 `AGENTS.md`；查公告原文一律用 `python3 scripts/query.py` 收窄后再读取命中文件，不要全目录通读 `公告/markdown/`。

## 引用硬约束

- 引用港交所披露数字必须标注 `股票代码 · 公告日期与标题 · 第 N 页 · id <披露易 NEWS_ID>`，超宽财务表格数字须回核 `公告/raw/` PDF 原件。
- 财务指标口径唯一真源为各公司目录下的 `财务口径.json`。

## 新增跟踪公司

1. 复制 `公司/地平线机器人` 目录骨架（不含 `公告/raw`、`公告/markdown`、`笔记/*`、`研报与专题/*`、`index.md`）；
2. 填写新公司的 `公司.json` 与 `财务口径.json`；
3. 依次运行 `fetch_manifest.py` → `download.py` → `convert.py` → `check.py` → `build_index.py`。
