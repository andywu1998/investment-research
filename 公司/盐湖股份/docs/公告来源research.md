---
doc_id: doc_inv_edcbc5f9bab8
title: 盐湖股份（000792.SZ）公告来源说明
summary: "- 官方平台：巨潮资讯网（CNINFO，证监会指定信息披露网站）"
wiki:
  sync: true
  order: 50
---

# 盐湖股份（000792.SZ）公告来源说明

- **官方平台**：巨潮资讯网（CNINFO，证监会指定信息披露网站）
- **股票代码**：`000792.SZ`（`cninfo_org_id=gssz0000792`，`column=szse`）
- **列表接口**：`POST http://www.cninfo.com.cn/new/hisAnnouncement/query`（`pageSize=30` 分页全量拉取）
- **原件地址**：`https://static.cninfo.com.cn/<adjunctUrl>`
- **本地存储**：`公告/raw/` 仅留本机（`.gitignore` 排除 `*.pdf`），`公告/markdown/` 与 `manifest.jsonl` 入库，VitePress 站内自动映射原文 PDF 与 `viewer.html` 直读页。
