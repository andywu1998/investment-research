---
doc_id: doc_inv_8c28ad3f23a0
title: 投资档案检索与落点规范（AGENTS）
summary: 面向 WorkBuddy 与各类 AI Agent 的公司档案目录规范、冷启动命令、港股/A 股公告增量更新与新增公司流程。
wiki:
  sync: true
  order: 10
---

# 投资档案 · Agent 规范（WorkBuddy / Codex / Claude Code）

每家跟踪公司对应 `公司/<公司名>/`，严格区分三类落点：

1. **自研结论与快照** → `公司/<公司>/笔记/`（如 `YYYY-MM-DD-快照.md`）。
2. **外部券商研报、业绩摘录与行业数据推算** → `公司/<公司>/研报与专题/<日期_机构_主题>/`（可读 `.md` 与核心 `.pdf` 放主题顶层，原始抓包与重复底稿放 `_raw/`）。
3. **官方披露原件与转换稿** → `公司/<公司>/公告/`（港股来自港交所披露易，A 股来自巨潮资讯网；仅由 `scripts/*.py` 自动维护，严禁手改 `index.md`、`announcements.csv`、`summary.json`）。

## 首次 Clone 环境初始化（只需执行一次）

新克隆本仓库后，在仓库根目录创建 Python 虚拟环境并安装 PDF 转换依赖：

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

> Windows 下使用 `.venv\Scripts\pip install -r requirements.txt`。`convert.py` 会自动查找公司目录或仓库根目录下的 `.venv`。

## 冷启动三步（查已有公司）

```bash
ls 公司/
cat 公司/<公司>/公司.json
cd 公司/<公司> && python3 scripts/brief.py --days 365
```

进入具体公司后先读其 `AGENTS.md`；查公告原文一律用 `python3 scripts/query.py` 收窄后再读取命中文件，不要全目录通读 `公告/markdown/`。查看当前市值与 PS(TTM) 运行 `python3 scripts/valuation.py`。

## 引用硬约束

- 引用官方披露数字必须标注 `股票代码 · 公告日期与标题 · 第 N 页 · id <公告ID>`，超宽财务表格数字须回核 `公告/raw/` PDF 原件。
- 财务指标口径唯一真源为各公司目录下的 `财务口径.json`。

## 更新已有公司最新公告

进入目标公司目录 `cd 公司/<公司>`，依次执行（港股与 A 股命令完全一致）：

```bash
python3 scripts/fetch_manifest.py --from 2025-01-01
python3 scripts/download.py --workers 8
python3 scripts/convert.py --workers 6
python3 scripts/check.py
python3 scripts/build_index.py
```

## 新增跟踪公司

### 新增 A 股公司（沪市 / 深市 / 北交所）

在仓库根目录直接运行一键脚本（自动查询巨潮 `orgId`、生成目录与脚本、更新首页索引，加 `--run` 会自动执行全量抓包建库）：

```bash
python3 scripts/add_ashare_company.py --code 688012 --from 2025-01-01 --run
```

建库完成后，根据该公司的最新年报与季报回填 `公司/<公司>/财务口径.json` 即可使用 `valuation.py`。

### 新增港股公司（HKEX）

1. 复制 `公司/爱芯元智` 目录骨架（不含 `公告/raw`、`公告/markdown`、`笔记/*`、`研报与专题/*`、`index.md`）；
2. 填写新公司的 `公司.json` 与 `财务口径.json`；
3. 依次运行 `fetch_manifest.py` → `download.py` → `convert.py` → `check.py` → `build_index.py`。
