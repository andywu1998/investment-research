---
doc_id: doc_inv_e082a7f4ee1a
title: 宁德时代（300750.SZ）公告来源说明
summary: "- 官方平台：巨潮资讯网（CNINFO，证监会指定信息披露网站）"
wiki:
  sync: true
  order: 50
---

# 宁德时代（300750.SZ）公告来源说明

- **官方平台**：巨潮资讯网（CNINFO，证监会指定信息披露网站）
- **股票代码**：`300750.SZ`（`cninfo_org_id=GD165627`，`column=szse`）
- **列表接口**：`POST http://www.cninfo.com.cn/new/hisAnnouncement/query`（`pageSize=30` 分页全量拉取）
- **原件地址**：`https://static.cninfo.com.cn/<adjunctUrl>`
- **本地存储**：`公告/raw/` 仅留本机（`.gitignore` 排除 `*.pdf`），`公告/markdown/` 与 `manifest.jsonl` 入库，VitePress 站内自动映射原文 PDF 与 `viewer.html` 直读页。
