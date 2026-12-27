---
doc_id: doc_inv_70d57e8d43a1
title: "黑芝麻智能（`02533.HK`）目录规范"
summary: 遵守仓库根目录 ../../AGENTS.md。
wiki:
  sync: true
  order: 10
---

# 黑芝麻智能（`02533.HK`）目录规范

遵守仓库根目录 `../../AGENTS.md`。

- 自研判断写 `笔记/`
- 外部研报与专题写 `研报与专题/`
- 官方披露 `公告/` 仅由 `scripts/*.py` 维护，禁止手改索引
- 时间轴数据 `时间轴.json` 用仓库根目录 `python3 scripts/build_timeline.py --company 黑芝麻智能` 构建
