---
doc_id: doc_inv_9cb9d91d3d1f
title: 中广核技（000881.SZ）公告来源说明
summary: "- 官方平台：巨潮资讯网（CNINFO，证监会指定信息披露网站）"
wiki:
  sync: true
  order: 50
---

# 中广核技（000881.SZ）公告来源说明

- **官方平台**：巨潮资讯网（CNINFO，证监会指定信息披露网站）
- **股票代码**：`000881.SZ`（`cninfo_org_id=gssz0000881`，`column=szse`）
- **列表接口**：`POST http://www.cninfo.com.cn/new/hisAnnouncement/query`（`pageSize=30` 分页全量拉取）
- **原件地址**：`https://static.cninfo.com.cn/<adjunctUrl>`
- **本地存储**：`公告/raw/` 仅留本机（`.gitignore` 排除 `*.pdf`），`公告/markdown/` 与 `manifest.jsonl` 入库，VitePress 站内自动映射原文 PDF 与 `viewer.html` 直读页。
