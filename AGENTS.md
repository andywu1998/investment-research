---
doc_id: doc_inv_8c28ad3f23a0
title: 投资档案检索与落点规范（AGENTS）
summary: 面向 WorkBuddy 与各类 AI Agent 的自然语言指令执行手册：用户只说自然语言，Agent 按本文档自动完成环境配置、公告更新、新增 A 股/港股公司、数据查证与估值查询。
wiki:
  sync: true
  order: 10
---

# 投资档案 · Agent 执行手册（WorkBuddy / Codex / Claude Code）

> **核心原则**：本仓库面向非技术用户设计。用户只会用**自然语言**下达指令，**不要要求用户手动敲命令或改代码**。收到用户请求后，请直接按下方对应的标准执行步骤自动完成，最后用通俗中文汇报结果。

## 目录结构与落点边界

每家跟踪公司对应 `公司/<公司名>/`，严格区分三类落点：

1. **自研结论与快照** → `公司/<公司>/笔记/`（如 `YYYY-MM-DD-快照.md`）。
2. **外部券商研报、业绩摘录与行业数据推算** → `公司/<公司>/研报与专题/<日期_机构_主题>/`（可读 `.md` 与核心 `.pdf` 放主题顶层，原始抓包与重复底稿放 `_raw/`）。
3. **官方披露原件与转换稿** → `公司/<公司>/公告/`（港股来自港交所披露易，A 股来自巨潮资讯网；仅由 `scripts/*.py` 自动维护，**严禁手改** `index.md`、`announcements.csv`、`summary.json`）。
4. **公司时间轴与承诺对账** → `公司/<公司>/时间轴.json`（数据源，记录已发生事实与管理层/公告承诺及 DDL，标明来源等级 `official`/`management`/`broker`/`third_party`）与 `公司/<公司>/时间轴.html`（由仓库根目录 `python3 scripts/build_timeline.py --company <公司名>` 生成的单文件交互页面，自动识别逾期 MISS 与临近 DDL，并接入 VitePress 导航）。
5. **不适合公开的私密调研与交流纪要** → `私密/<公司名>/`（如 IR 交流、私下调研、非公开渠道资料；`私密/` 已加入 `.gitignore` 与 VitePress `srcExclude`，仅留本机，**严禁**提交到 Git 或发布到公开站点）。

---

## 自然语言指令 → 标准执行步骤

### 指令 1：首次下载项目 / 配置运行环境

**用户可能会说**：「帮我把这个仓库下载到本地并配好环境」「初始化一下环境」

**Agent 执行步骤**：
1. 若尚未克隆，执行：`git clone https://github.com/andywu1998/investment-research.git` 并进入目录。
2. 检查本机是否已安装 `python3`（Windows 为 `python`）。
3. 在仓库根目录创建虚拟环境并安装 PDF 转换依赖：
   - macOS / Linux：
     ```bash
     python3 -m venv .venv
     .venv/bin/pip install -r requirements.txt
     ```
   - Windows：
     ```powershell
     python -m venv .venv
     .venv\Scripts\pip install -r requirements.txt
     ```
4. 验证 `.venv` 可正常导入 `pymupdf4llm`（`convert.py` 会自动探测公司目录或仓库根目录下的 `.venv`）。
5. 向用户汇报：环境已就绪，并列出当前 `公司/` 目录下已有的公司名单。

---

### 指令 2：更新某家已有公司的最新公告

**用户可能会说**：「帮我更新一下中微公司/地平线机器人的最新公告」「同步一下最新财报和公告」

**Agent 执行步骤**：
1. 确认目标公司目录 `公司/<公司名>/`，先读取其 `公司.json` 了解起始日期与交易所（港股或 A 股）。
2. 进入目标公司目录 `cd 公司/<公司名>`，按顺序执行以下 5 步（港股与 A 股命令完全一致，且均幂等）：
   ```bash
   python3 scripts/fetch_manifest.py --from 2025-01-01
   python3 scripts/download.py --workers 8
   python3 scripts/convert.py --workers 6
   python3 scripts/check.py
   python3 scripts/build_index.py
   ```
   > 若该公司原有公告起始早于 2025 年，请保留其 `公告/summary.json` 里的 `date_range[0]` 作为 `--from` 参数，避免截断历史记录。
3. 若本次更新包含新的定期报告（年报 / 半年报 / 季报），读取新报告的营收数字并同步更新 `公司/<公司名>/财务口径.json`。
4. 向用户汇报：本次新增了多少条公告、最新公告日期是什么、重点新公告标题有哪些。

---

### 指令 3：新增一家 A 股公司（沪市 / 深市 / 北交所）

**用户可能会说**：「帮我新增一家 A 股公司：宁德时代（300750）」「把比亚迪加进研究库，抓 2025 年至今的公告」

**Agent 执行步骤**：
1. 确认 6 位 A 股代码（如用户只说了简称，先查清准确的 6 位代码与公司简称）。
2. 在**仓库根目录**运行一键建库脚本（自动向巨潮资讯网反查 `orgId`、判断沪深北交易所、生成目录与全套脚本、更新首页 `README.md` 公司表格，并自动执行抓取/下载/转换/自检/建索引）：
   ```bash
   python3 scripts/add_ashare_company.py --code <6位代码> --name <公司简称> --from 2025-01-01 --run
   ```
   > 如有已知信息，可一并传入 `--name-en`、`--listing-date`、`--industry`、`--website`。
3. 建库完成后，进入 `公司/<公司简称>`，用 `python3 scripts/query.py --theme 业绩与财报` 找到最新年报（或年报摘要）和最新季报/半年报，读取官方营业收入数字，回填 `财务口径.json`（保留精确到元的 `value_cny` 和巨潮 `announcement_id`）。
4. 运行 `python3 scripts/valuation.py` 和 `python3 scripts/brief.py --company <6位代码> --days 90` 验收。
5. 向用户汇报：共抓取转换了多少条公告、时间跨度、最新营收与当前估值（市值 / PS）。

---

### 指令 4：新增一家港股公司（HKEX）

**用户可能会说**：「帮我新增一家港股公司：小米集团（01810.HK）」「把某港股公司加进来」

**Agent 执行步骤**：
1. 确认 5 位港股代码（前补 0，如 `01810`）。
2. 复制 `公司/爱芯元智` 的目录骨架到 `公司/<公司简称>/`（仅复制 `scripts/`、`README.md`、`AGENTS.md`、`requirements.txt`、`公司.json`、`财务口径.json`、`docs/`、`笔记/README.md`、`研报与专题/README.md`，**不要**复制对方的 `公告/`、`index.md` 和已有笔记/研报）。
3. 修改 `公司/<公司简称>/公司.json`（填写 `code`、`name_zh`、`name_hans`、`name_en`、`listing_date`、`industry`、`aliases`，将 `hkex_stock_id` 置空以便首次自动从披露易 `prefix.do` 解析），并同步更新该公司的 `README.md` 与 `AGENTS.md`。
4. 进入 `公司/<公司简称>` 依次执行：
   ```bash
   python3 scripts/fetch_manifest.py --from 2025-01-01
   python3 scripts/download.py --workers 8
   python3 scripts/convert.py --workers 6
   python3 scripts/check.py
   python3 scripts/build_index.py
   ```
5. 从刚转换好的最新业绩公告中提取收入数字，回填 `财务口径.json`，运行 `python3 scripts/valuation.py` 验收。
6. 更新仓库根目录 `README.md` 中 `<!-- AUTO-INDEX:START -->` 表格（加入新公司一行）。
7. 向用户汇报建库条数、时间跨度与最新估值。

---

### 指令 4B：新增一家美股公司（SEC EDGAR，保留英文原文）

**用户可能会说**：「帮我新增一家美股公司：特斯拉（TSLA）」「把微软加进研究库，抓 SEC 公告原文」

**Agent 执行步骤**：
1. 确认美股 Ticker（如 `TSLA`、`MSFT`、`NVDA`、`GOOGL`）与中文目录简称。
2. 在**仓库根目录**运行一键建库脚本（自动从 SEC EDGAR 反查 CIK、抓取核心申报表 `10-K/10-Q/8-K/DEF 14A/20-F/6-K`、纯标准库转为英文原文 Markdown、更新首页 `README.md` 表格）：
   ```bash
   python3 scripts/add_us_company.py --code <Ticker> --name <中文简称> --from 2025-01-01 --run
   ```
3. 建库完成后，从刚转换好的最新 `10-K` 与 `10-Q` 提取官方美元营收回填 `公司/<中文简称>/财务口径.json`（单位亿美元），运行 `python3 scripts/valuation.py` 验收。
4. 向用户汇报共抓取转换的 SEC 公告条数、时间跨度与最新美元估值。

---

### 指令 5：在公告里查数据 / 考古某个说法

**用户可能会说**：「查一下地平线某年的出货量」「中微公司最新三季报研发费用是多少」「某产品在哪份公告里提过」

**Agent 执行步骤**：
1. 进入 `公司/<公司名>`，**禁止**全目录通读 `公告/markdown/`。
2. 先用 `query.py` 精准定位：
   ```bash
   python3 scripts/query.py --stats
   python3 scripts/query.py --theme 业绩与财报
   python3 scripts/query.py --grep <关键词> --context 2
   ```
3. 对命中的公告，用 `python3 scripts/query.py --id <公告ID> --path` 获取路径后局部读取相关页码内容。
4. **引用硬约束**：回复给用户的每一个财务或业务数字，必须标注 `股票代码 · 公告日期与标题 · 第 N 页 · id <公告ID>`；遇到超宽财务表格时须回核 `公告/raw/` PDF 原件。

---

### 指令 6：查看公司最新估值与近期动态

**用户可能会说**：「看看中微公司现在估值怎么样」「地平线最近三个月有什么重要公告」

**Agent 执行步骤**：
1. 进入 `公司/<公司名>`，依次运行：
   ```bash
   python3 scripts/valuation.py
   python3 scripts/brief.py --company <股票代码> --days 90
   ```
2. 结合输出，向用户清晰汇总：当前股价、总市值、总股本、PS(TTM) 及营收口径、近 90 天内影响投资逻辑的重要公告。

---

### 指令 7：为公司构建或更新时间轴（含承诺 DDL 与原文划线）

**用户可能会说**：「帮我构建 xx 公司的时间轴」「给腾讯控股建一个时间轴」「把地平线的时间轴更新一下」「把这条承诺加到 xx 公司时间轴里」

**Agent 执行步骤**：
1. **确认公司目录与素材**：确认 `公司/<公司名>/` 已存在，并盘点四类来源（全部纳入，按来源等级标注；**严禁硬编**，公告未达披露门槛的事件不得编造，汇报时说明披露边界即可）：
   - `official`（官方公告/财报/招股书）：**按公告类型系统普查，禁止只凭印象按词抽样**，必须覆盖四类必查项：
     1. **高管与治理人事变动**：美股必须全量扫描 `8-K Item 5.02`（CEO / CFO / 董事长 / 核心高管任免与交接）；港/A 股必须扫描董监高任免与核心技术人员变动公告；
     2. **业务、分部与并购剥离**：定期报告（`10-K/10-Q`/年报/中报）中的核心产品线里程碑、**分部口径变更（Segment Reporting）**、**重大并购与剥离（Acquisitions / Discontinued Operations）**；
     3. **资本与股本**：融资/配售/可转债/优先股、拆股与特殊股权结构变更、首次分红/大额回购、解禁、关连交易、重大合同与指引；
     4. **监管与诉讼**：重大反垄断调查/罚单、核心诉讼（Legal Proceedings）的立案、判决、救济与和解。
   - `management`（管理层公开表态）：检查 `研报与专题/` 中的股东大会纪要、业绩会/访谈逐字稿；
   - `broker`（券商研报/纪要）：检查 `研报与专题/` 与 `笔记/` 中的外资/券商研报；
   - `third_party`（三方/行业数据）：检查 `笔记/` 中的月度销量、市占率、政策/外部事件记录。
2. **完备性自检（落盘 `时间轴.json` 前强制核对）**：
   - **业务主线逐线覆盖**：先列出该公司的全部核心业务主线（如主业、新增长曲线、硬件/生态、前沿业务），逐线在公告中检索，防止只盯最新财报热点而遗漏老基本盘。
   - **时间跨度空窗自检**：对多年度长历史公司，按年份段检查节点密度——凡连续 **2–3 年以上**无节点，必须回查该区间的年报与 `8-K`/重大事项公告，确认是否遗漏关键转折。
   - **事件成对闭环（禁止有头无尾）**：涉及状态演进的 `fact` 节点必须交代完整生命周期，且新增节点时须回头联检已有旧节点的标题与摘要是否衔接：
     - 核心高管：上任 → 升任/转岗 → 卸任/退休；
     - 重大并购：签约/收购 → 交割（若后续剥离亦须闭环）；
     - 重大诉讼/监管：立案/罚单 → 裁定 → 救济/上诉/和解。
3. **编写或更新 `公司/<公司名>/时间轴.json`**（完整范例见 `公司/地平线机器人/时间轴.json`）：
   - 顶层结构：`company`（`name` / `code` / `exchange` / `industry`）、`updated_at`（`YYYY-MM-DD`）、`events` 数组。
   - 每条事件核心字段：
     - `id`（唯一短 ID）、`type`（`fact` 客观事实 或 `commitment` 承诺/预期/硬节点）、`category`（`产品与量产` / `客户与订单` / `资本与股本` / `业绩与指引` / `治理与关联` / `竞争与外部`）、`source_trust`（`official` / `management` / `broker` / `third_party`）。
     - 若为 `fact`：填 `event_date`、`title`、`summary`。
     - 若为 `commitment`：填 `announced_date`（发声日）、`ddl`（支持 `YYYY-MM-DD` / `YYYY-MM` / `YYYYQ1–Q4` / `YYYYH1–H2` / `YYYY`）、`status`（`pending` / `met` / `beat` / `delayed` / `missed`；凡 `pending` 且超过基准日 `ddl` 的条目，前端会自动标红为 🔴 `MISSED` 并置顶警示，距 `ddl` ≤45 天自动标橙为 🟠 `DUE_SOON`）。若有延期/展期，保留 `original_ddl` 并在 `revisions` 数组记录变更链，禁止静默改口。
     - 可选但推荐：`quote`（原文/管理层原话摘录）、`impact`（投资含义与观察要点）。
   - **原文划线锚点 `citations`（数组，支持一条事件挂多个出处）**：
     - 不依赖页码，统一采用 **头锚点 + 尾锚点 + 字符距离** 字符串匹配：
       ```json
       "citations": [
         {
           "label": "2026 年中期报告（简要说明）",
           "short_label": "2026中报",
           "announcement_id": "12352727",
           "start": "头 10–18 个唯一关键词",
           "end": "尾 10–18 个唯一关键词（短句可留空）",
           "distance": 45
         }
       ]
       ```
     - 官方公告只需填 `announcement_id`（构建脚本自动从 `公告/manifest.jsonl` 解析 MD 路径和官方 PDF 链接）；非公告 Markdown（股东大会转写稿、研报、笔记）直接填仓库相对路径 `file`（如 `公司/<公司名>/研报与专题/...md`）。
     - 若一条事件对应多个出处，须全部填入 `citations` 数组并为每条提供简洁的 `short_label`，前端会在卡片与对账表上并排渲染多个直达徽章。
     - `start` / `end` 必须取自目标 Markdown **去除格式标记与空白后的真实原文**，`distance` 为 `start` 结尾到 `end` 开头的去空白字符数。
4. **生成页面并强制校验锚点**（在仓库根目录执行）：
   ```bash
   python3 scripts/build_timeline.py --company <公司名>
   ```
   - 必须检查终端输出的 `锚点校验: 命中 X 条，未命中 0 条`。若出现 `[MISS]`，立刻核对原文修正 `start`/`end`/`distance` 后重跑，直到 `未命中 0 条`。
   - 产物为单文件自包含页面 `公司/<公司名>/时间轴.html`（已适配桌面端与移动端；`.vitepress/config.mts` 会自动将其挂入左侧栏「时间轴与承诺对账」，并在 `npm run docs:build` 时自动同步非公告引用 MD 到 `raw-md/`）。
5. **本地交互调整划线（如用户需要微调划线范围）**：
   - 运行 `python3 scripts/timeline_studio.py`，在浏览器打开 `http://127.0.0.1:8765/`，点出处跳入 `viewer.html` 后点「✏️ 调整划线」拖选保存，即可直接写回 `时间轴.json` 并自动重建 `时间轴.html`。
6. **向用户汇报**：共收录多少条节点（事实几条 / 承诺与 DDL 几条）、当前标红的 🔴 MISS / 延期项与 🟠 临近 DDL 有哪些、锚点校验是否全部命中，并询问是否需要推送到远程仓库。
