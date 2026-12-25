#!/usr/bin/env python3
"""将 SEC EDGAR 原件（HTML / iXBRL）转为干净的英文原文 Markdown，落到 公告/markdown/。

纯 Python 标准库实现（零外部依赖）：
- 自动跳过 <script>、<style>、<ix:header>、<ix:hidden> 与 display:none 隐藏节点；
- 保留标题、段落与完整 Markdown 表格；
- 自动插入 <!-- page: N --> 标记以兼容 query.py / check.py / viewer.html；
- 保留英文原文，不做翻译。
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "公告"
MD = DATA / "markdown"
MANIFEST = DATA / "manifest.jsonl"
COMPANY = json.loads((ROOT / "公司.json").read_text(encoding="utf-8"))

SKIP_TAGS = {"script", "style", "head", "title", "noscript", "ix:header", "ix:hidden", "ix:resources"}
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
BLOCK_TAGS = {"p", "div", "section", "article", "header", "footer", "blockquote", "li", "h1", "h2", "h3", "h4", "h5", "h6"}
HEADING_MAP = {"h1": "# ", "h2": "## ", "h3": "### ", "h4": "#### ", "h5": "##### ", "h6": "###### "}
HIDDEN_RE = re.compile(r"display\s*:\s*none", re.I)
PAGE_BREAK_RE = re.compile(r"page-break-(?:before|after)\s*:\s*always", re.I)
FALLBACK_STRIP_BLOCKS_RE = re.compile(
    r"<(script|style|head|title|noscript|ix:header|ix:hidden|ix:resources)\b[^>]*>.*?</\1>",
    re.I | re.S,
)
FALLBACK_TAG_RE = re.compile(r"<[^>]+>")


def clean_ws(s: str) -> str:
    s = html.unescape(s).replace("\xa0", " ").replace("\u200b", "")
    return re.sub(r"[ \t\r\n]+", " ", s).strip()


def format_table(rows: list[list[str]]) -> str:
    # Remove completely empty rows & empty columns
    cleaned_rows = []
    for r in rows:
        cells = [clean_ws(c).replace("|", "\\|") for c in r]
        # Merge standalone currency symbol '$' or '(' / ')' adjacent cells cleanly
        merged: list[str] = []
        i = 0
        while i < len(cells):
            cur = cells[i]
            if cur in ("$", "€", "£") and i + 1 < len(cells) and cells[i + 1]:
                merged.append(cur + cells[i + 1])
                i += 2
            elif cur == "%" and merged:
                merged[-1] = merged[-1] + "%"
                i += 1
            elif cur == ")" and merged:
                merged[-1] = merged[-1] + ")"
                i += 1
            else:
                merged.append(cur)
                i += 1
        if any(merged):
            cleaned_rows.append(merged)
    if not cleaned_rows:
        return ""

    max_cols = max(len(r) for r in cleaned_rows)
    padded = [r + [""] * (max_cols - len(r)) for r in cleaned_rows]
    # Drop all-empty columns
    keep_cols = [c for c in range(max_cols) if any(r[c] for r in padded)]
    if not keep_cols:
        return ""
    final_rows = [[r[c] for c in keep_cols] for r in padded]
    # Single-column layout tables -> render as normal paragraphs
    if len(keep_cols) == 1:
        return "\n\n".join(r[0] for r in final_rows if r[0])

    header = final_rows[0]
    sep = ["---"] * len(header)
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join(sep) + " |"]
    for r in final_rows[1:]:
        lines.append("| " + " | ".join(r) + " |")
    return "\n".join(lines)


class SecHtmlToMarkdown(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skip_depth = 0
        self.hidden_stack: list[tuple[str, bool]] = []
        self.blocks: list[str] = []
        self.buf: list[str] = []
        self.in_table = 0
        self.table_rows: list[list[str]] = []
        self.cur_row: list[str] | None = None
        self.cur_cell: list[str] | None = None
        self.heading_prefix = ""
        self.in_li = False

    def flush_buf(self) -> None:
        txt = clean_ws("".join(self.buf))
        self.buf = []
        if not txt:
            return
        if self.heading_prefix:
            self.blocks.append(f"{self.heading_prefix}{txt}")
            self.heading_prefix = ""
        elif self.in_li:
            self.blocks.append(f"- {txt}")
        else:
            self.blocks.append(txt)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        style = attr_map.get("style", "")

        # 进入 <body> 时强制清理未闭合 <head>/<meta> 导致的残留 skip_depth
        if t == "body":
            self.hidden_stack.clear()
            self.skip_depth = 0

        if t not in VOID_TAGS:
            is_hidden = t in SKIP_TAGS or bool(HIDDEN_RE.search(style))
            self.hidden_stack.append((t, is_hidden))
            if is_hidden:
                self.skip_depth += 1
                return
        if self.skip_depth > 0:
            return

        if t == "hr" or PAGE_BREAK_RE.search(style):
            if self.in_table == 0:
                self.flush_buf()
                self.blocks.append("<<<PAGE_BREAK>>>")

        if t == "table":
            if self.in_table == 0:
                self.flush_buf()
                self.table_rows = []
            self.in_table += 1
            return
        if self.in_table > 0:
            if t == "tr" and self.in_table == 1:
                self.cur_row = []
            elif t in ("td", "th") and self.in_table == 1:
                self.cur_cell = []
            elif t == "br" and self.cur_cell is not None:
                self.cur_cell.append(" ")
            return

        if t == "br":
            self.buf.append("\n")
        elif t in HEADING_MAP:
            self.flush_buf()
            self.heading_prefix = HEADING_MAP[t]
        elif t == "li":
            self.flush_buf()
            self.in_li = True
        elif t in BLOCK_TAGS:
            self.flush_buf()

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in VOID_TAGS:
            return
        # 按标签名匹配回退，避免未闭合旧式 HTML 标签造成 skip_depth 永久错位
        for idx in range(len(self.hidden_stack) - 1, -1, -1):
            if self.hidden_stack[idx][0] == t:
                popped = self.hidden_stack[idx:]
                del self.hidden_stack[idx:]
                for _, was_hidden in popped:
                    if was_hidden:
                        self.skip_depth = max(0, self.skip_depth - 1)
                if popped[0][1]:
                    return
                break
        if self.skip_depth > 0:
            return

        if t == "table":
            if self.in_table == 1:
                tbl = format_table(self.table_rows)
                if tbl:
                    self.blocks.append(tbl)
                self.table_rows = []
                self.cur_row = None
                self.cur_cell = None
            self.in_table = max(0, self.in_table - 1)
            return

        if self.in_table > 0:
            if t in ("td", "th") and self.in_table == 1 and self.cur_cell is not None:
                if self.cur_row is not None:
                    self.cur_row.append("".join(self.cur_cell))
                self.cur_cell = None
            elif t == "tr" and self.in_table == 1 and self.cur_row is not None:
                self.table_rows.append(self.cur_row)
                self.cur_row = None
            return

        if t == "li":
            self.flush_buf()
            self.in_li = False
        elif t in BLOCK_TAGS:
            self.flush_buf()

    def handle_data(self, data: str) -> None:
        if self.skip_depth > 0:
            return
        if self.in_table > 0:
            if self.cur_cell is not None:
                self.cur_cell.append(data)
            return
        self.buf.append(data)


def paginate_blocks(blocks: list[str]) -> tuple[str, int]:
    """把块序列按 SEC 分页符（或约 3500 字符一块）切成带 <!-- page: N --> 的正文。"""
    pages: list[list[str]] = [[]]
    cur_chars = 0
    has_explicit_breaks = any(b == "<<<PAGE_BREAK>>>" for b in blocks)

    for b in blocks:
        if b == "<<<PAGE_BREAK>>>":
            if pages[-1]:
                pages.append([])
                cur_chars = 0
            continue
        if not has_explicit_breaks and cur_chars >= 3500 and pages[-1]:
            pages.append([])
            cur_chars = 0
        pages[-1].append(b)
        cur_chars += len(b)

    pages = [p for p in pages if p] or [[""]]
    rendered = []
    for idx, p in enumerate(pages, 1):
        rendered.append(f"<!-- page: {idx} -->\n\n" + "\n\n".join(p))
    return "\n\n".join(rendered), len(pages)


def q(v: str) -> str:
    return json.dumps(v or "", ensure_ascii=False)


def fallback_extract_blocks(raw_html: str) -> list[str]:
    """空壳兜底提取：当 HTMLParser 因畸形嵌套导致正文丢失时，直接剥离隐藏块与标签。"""
    cleaned = FALLBACK_STRIP_BLOCKS_RE.sub("\n", raw_html)
    cleaned = re.sub(r"</?(?:p|div|tr|li|br|h[1-6]|hr)\b[^>]*>", "\n", cleaned, flags=re.I)
    cleaned = FALLBACK_TAG_RE.sub(" ", cleaned)
    blocks = []
    for line in cleaned.splitlines():
        t = clean_ws(line)
        if t:
            blocks.append(t)
    return blocks


def extract_sgml_primary_blocks(raw_txt: str) -> tuple[list[str], str]:
    """解析 1994-2001 早期 SEC EDGAR 整包 SGML .txt（提取主文件 <TEXT> 正文）。"""
    m_doc = re.search(r"<DOCUMENT>(.*?)</DOCUMENT>", raw_txt, re.I | re.S)
    doc_chunk = m_doc.group(1) if m_doc else raw_txt
    m_txt = re.search(r"<TEXT>(.*?)</TEXT>", doc_chunk, re.I | re.S)
    inner = m_txt.group(1) if m_txt else doc_chunk
    # 如果内部实为 HTML，交给主 HTML 解析器
    if re.search(r"<(?:html|body|div|p|table)\b", inner[:4000], re.I):
        parser = SecHtmlToMarkdown()
        parser.feed(inner)
        parser.flush_buf()
        if sum(len(b) for b in parser.blocks if b != "<<<PAGE_BREAK>>>") >= 200:
            return parser.blocks, "sec-sgml-html"
    # 纯文本 SGML：处理 <PAGE> 分页标记，剥离 <TABLE>/<CAPTION>/<S>/<C> 等排版标签
    text = re.sub(r"<PAGE>", "\n<<<PAGE_BREAK>>>\n", inner, flags=re.I)
    text = re.sub(r"</?(?:TABLE|CAPTION|S|C|FN|F\d+)\b[^>]*>", "", text, flags=re.I)
    text = html.unescape(text).replace("\r\n", "\n").replace("\r", "\n")
    blocks: list[str] = []
    cur: list[str] = []
    for ln in text.split("\n"):
        s = ln.strip()
        if s == "<<<PAGE_BREAK>>>":
            if cur:
                blocks.append("\n".join(cur))
                cur = []
            blocks.append("<<<PAGE_BREAK>>>")
        elif not s:
            if cur:
                blocks.append("\n".join(cur))
                cur = []
        else:
            cur.append(ln.rstrip())
    if cur:
        blocks.append("\n".join(cur))
    return blocks, "sec-sgml-txt"


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _xml_text(el: ET.Element | None, path: str) -> str:
    if el is None:
        return ""
    cur: ET.Element | None = el
    for part in path.split("/"):
        nxt = None
        for ch in list(cur):
            if _strip_ns(ch.tag) == part:
                nxt = ch
                break
        if nxt is None:
            return ""
        cur = nxt
    return clean_ws("".join(cur.itertext()))


def _xml_findall(el: ET.Element | None, name: str) -> list[ET.Element]:
    if el is None:
        return []
    return [x for x in el.iter() if _strip_ns(x.tag) == name]


def extract_xml_blocks(raw_xml: str, form: str) -> tuple[list[str], str]:
    """解析 SEC Form 3/4/5、Form 144、Schedule 13G XML 为结构化英文 Markdown 块。"""
    root = ET.fromstring(raw_xml)
    rtag = _strip_ns(root.tag)
    blocks: list[str] = []

    if rtag == "ownershipDocument":
        owner_name = _xml_text(root, "reportingOwner/reportingOwnerId/rptOwnerName")
        owner_cik = _xml_text(root, "reportingOwner/reportingOwnerId/rptOwnerCik")
        is_dir = _xml_text(root, "reportingOwner/reportingOwnerRelationship/isDirector")
        is_off = _xml_text(root, "reportingOwner/reportingOwnerRelationship/isOfficer")
        is_10 = _xml_text(root, "reportingOwner/reportingOwnerRelationship/isTenPercentOwner")
        title = _xml_text(root, "reportingOwner/reportingOwnerRelationship/officerTitle")
        period = _xml_text(root, "periodOfReport")
        aff_10b5 = _xml_text(root, "aff10b5One")
        blocks.append("## Ownership Report Summary")
        blocks.append(format_table([
            ["Field", "Value"],
            ["Form", _xml_text(root, "documentType") or form],
            ["Period of Report", period],
            ["Reporting Owner", f"{owner_name} (CIK {owner_cik})" if owner_cik else owner_name],
            ["Relationship", f"Director={is_dir}, Officer={is_off}, 10%Owner={is_10}"],
            ["Officer Title", title or "—"],
            ["Rule 10b5-1(c) Plan", aff_10b5 or "—"],
            ["Foreign Trading Symbol", _xml_text(root, "issuer/issuerForeignTradingSymbol") or "—"],
        ]))

        nd_txs = _xml_findall(root, "nonDerivativeTransaction")
        if nd_txs:
            rows = [["Date", "Security", "Code", "A/D", "Shares", "Price ($)", "Shares After", "Direct/Indirect", "Nature"]]
            for tx in nd_txs:
                rows.append([
                    _xml_text(tx, "transactionDate/value"),
                    _xml_text(tx, "securityTitle/value"),
                    _xml_text(tx, "transactionCoding/transactionCode"),
                    _xml_text(tx, "transactionAmounts/transactionAcquiredDisposedCode/value"),
                    _xml_text(tx, "transactionAmounts/transactionShares/value"),
                    _xml_text(tx, "transactionAmounts/transactionPricePerShare/value"),
                    _xml_text(tx, "postTransactionAmounts/sharesOwnedFollowingTransaction/value"),
                    _xml_text(tx, "ownershipNature/directOrIndirectOwnership/value"),
                    _xml_text(tx, "ownershipNature/natureOfOwnership/value"),
                ])
            blocks.append("## Non-Derivative Securities Acquired, Disposed of, or Beneficially Owned")
            blocks.append(format_table(rows))

        nd_holds = _xml_findall(root, "nonDerivativeHolding")
        if nd_holds:
            rows = [["Security", "Shares Owned", "Direct/Indirect", "Nature of Indirect Ownership"]]
            for h in nd_holds:
                rows.append([
                    _xml_text(h, "securityTitle/value"),
                    _xml_text(h, "postTransactionAmounts/sharesOwnedFollowingTransaction/value"),
                    _xml_text(h, "ownershipNature/directOrIndirectOwnership/value"),
                    _xml_text(h, "ownershipNature/natureOfOwnership/value"),
                ])
            blocks.append("## Non-Derivative Holdings")
            blocks.append(format_table(rows))

        d_txs = _xml_findall(root, "derivativeTransaction")
        if d_txs:
            rows = [["Date", "Security", "Code", "A/D", "Shares", "Price ($)", "Underlying Shares", "Shares After"]]
            for tx in d_txs:
                rows.append([
                    _xml_text(tx, "transactionDate/value"),
                    _xml_text(tx, "securityTitle/value"),
                    _xml_text(tx, "transactionCoding/transactionCode"),
                    _xml_text(tx, "transactionAmounts/transactionAcquiredDisposedCode/value"),
                    _xml_text(tx, "transactionAmounts/transactionShares/value"),
                    _xml_text(tx, "transactionAmounts/transactionPricePerShare/value"),
                    _xml_text(tx, "underlyingSecurity/underlyingSecurityShares/value"),
                    _xml_text(tx, "postTransactionAmounts/sharesOwnedFollowingTransaction/value"),
                ])
            blocks.append("## Derivative Securities Transactions")
            blocks.append(format_table(rows))

        d_holds = _xml_findall(root, "derivativeHolding")
        if d_holds:
            rows = [["Security", "Exercise Price", "Underlying", "Shares", "Direct/Indirect"]]
            for h in d_holds:
                rows.append([
                    _xml_text(h, "securityTitle/value"),
                    _xml_text(h, "conversionOrExercisePrice/value"),
                    _xml_text(h, "underlyingSecurity/underlyingSecurityTitle/value"),
                    _xml_text(h, "underlyingSecurity/underlyingSecurityShares/value"),
                    _xml_text(h, "ownershipNature/directOrIndirectOwnership/value"),
                ])
            blocks.append("## Derivative Holdings")
            blocks.append(format_table(rows))

        fns = _xml_findall(root, "footnote")
        if fns:
            blocks.append("## Footnotes")
            for fn in fns:
                blocks.append(f"- [{fn.attrib.get('id', '')}] {clean_ws(''.join(fn.itertext()))}")

        sig_name = _xml_text(root, "ownerSignature/signatureName")
        sig_date = _xml_text(root, "ownerSignature/signatureDate")
        if sig_name or sig_date:
            blocks.append(f"Signature: {sig_name} ({sig_date})")
        return blocks, "sec-ownership-xml"

    if rtag == "edgarSubmission" and form.upper().startswith("144"):
        fd = _xml_findall(root, "formData")
        node = fd[0] if fd else root
        seller = _xml_text(node, "issuerInfo/nameOfPersonForWhoseAccountTheSecuritiesAreToBeSold")
        rels = ", ".join(clean_ws("".join(r.itertext())) for r in _xml_findall(node, "relationshipToIssuer"))
        blocks.append("## Form 144 Notice of Proposed Sale")
        blocks.append(format_table([
            ["Field", "Value"],
            ["Seller Name", seller],
            ["Relationship to Issuer", rels or "—"],
            ["Class of Securities", _xml_text(node, "securitiesInformation/securitiesClassTitle")],
            ["Broker", _xml_text(node, "securitiesInformation/brokerOrMarketmakerDetails/name")],
            ["Shares / Units to Be Sold", _xml_text(node, "securitiesInformation/noOfUnitsSold")],
            ["Aggregate Market Value ($)", _xml_text(node, "securitiesInformation/aggregateMarketValue")],
            ["Approx. Sale Date", _xml_text(node, "securitiesInformation/approxSaleDate")],
            ["Exchange", _xml_text(node, "securitiesInformation/securitiesExchangeName")],
            ["Units Outstanding", _xml_text(node, "securitiesInformation/noOfUnitsOutstanding")],
            ["10b5-1 Plan Adoption Date", _xml_text(node, "noticeSignature/planAdoptionDates/planAdoptionDate") or "—"],
            ["Signature", f"{_xml_text(node, 'noticeSignature/signature')} ({_xml_text(node, 'noticeSignature/noticeDate')})"],
        ]))
        past = _xml_findall(node, "securitiesSoldInPast3Months")
        if past:
            rows = [["Sale Date", "Seller", "Class", "Amount Sold", "Gross Proceeds ($)"]]
            for p in past:
                rows.append([
                    _xml_text(p, "saleDate"),
                    _xml_text(p, "sellerDetails/name"),
                    _xml_text(p, "securitiesClassTitle"),
                    _xml_text(p, "amountOfSecuritiesSold"),
                    _xml_text(p, "grossProceeds"),
                ])
            blocks.append("## Securities Sold During the Past 3 Months")
            blocks.append(format_table(rows))
        remarks = _xml_text(node, "noticeSignature/remarks")
        if remarks:
            blocks.append("## Remarks")
            blocks.append(remarks)
        return blocks, "sec-form144-xml"

    # Generic SEC XML fallback (e.g. SCHEDULE 13G/A XML)
    fd = _xml_findall(root, "formData")
    node = fd[0] if fd else root
    blocks.append(f"## {form} XML Summary")
    for ch in node.iter():
        if len(list(ch)) == 0:
            t = clean_ws(ch.text or "")
            if t:
                blocks.append(f"- {_strip_ns(ch.tag)}: {t}")
    return blocks, "sec-xml-generic"


def convert_row(row: dict) -> dict:
    local = row.get("local") or {}
    if local.get("unavailable") or not local.get("html"):
        return {"skipped": local.get("note", "无 HTML 原件")}

    src = DATA / local["html"]
    raw_html = src.read_text(encoding="utf-8", errors="replace")
    if src.suffix.lower() == ".xml":
        blocks, converter_name = extract_xml_blocks(raw_html, row.get("category", ""))
    elif src.suffix.lower() == ".txt" or raw_html.lstrip().startswith(("<SEC-DOCUMENT>", "<IMS-DOCUMENT>")):
        blocks, converter_name = extract_sgml_primary_blocks(raw_html)
    else:
        parser = SecHtmlToMarkdown()
        parser.feed(raw_html)
        parser.flush_buf()
        blocks = parser.blocks
        converter_name = "sec-html-stdlib"

    # 空壳自检：原件 >1KB 但解析结果 <200 字符时自动切换兜底纯文本提取
    extracted_chars = sum(len(b) for b in blocks if b != "<<<PAGE_BREAK>>>")
    if len(raw_html) > 1000 and extracted_chars < 200:
        fb_blocks = fallback_extract_blocks(raw_html)
        fb_chars = sum(len(b) for b in fb_blocks)
        if fb_chars > extracted_chars:
            blocks = fb_blocks
            converter_name = "sec-html-fallback"
            print(f"  [FALLBACK] {row['id']} 主解析仅 {extracted_chars}c，兜底提取恢复 {fb_chars}c", file=sys.stderr)

    body, total_pages = paginate_blocks(blocks)

    title = row["title_en"] or row["title_zh"]
    stem = src.stem
    out = MD / row["date"][:4] / f"{stem}.md"
    out.parent.mkdir(parents=True, exist_ok=True)

    fm = "\n".join([
        "---",
        f"id: {q(row['id'])}",
        f"date: {row['date']}",
        f"time: {q(row['time'])}",
        f"title: {q(title)}",
        f"title_hans: {q(title)}",
        f"title_en: {q(title)}",
        f"category: {q(row['category'])}",
        f"tags: {json.dumps(row.get('tags') or [], ensure_ascii=False)}",
        f"pages: {total_pages}",
        f"source: {q(local.get('source_url') or row.get('url_en') or '')}",
        f'converter: "{converter_name}"',
        "---",
    ])
    tags = f" - [{'; '.join(row['tags'])}]" if row.get("tags") else ""
    md = (
        fm
        + f"\n\n# {title}\n\n"
        + f"> SEC EDGAR · {COMPANY['code']}.US · {row['date']} · {row['category']}{tags} · {total_pages} sections\n"
        + f">\n> Source: <{local.get('source_url') or row.get('url_en')}>\n\n"
        + body
        + "\n"
    )
    tmp = out.with_suffix(".md.part")
    tmp.write_text(md, encoding="utf-8")
    tmp.replace(out)
    return {
        "path": str(out.relative_to(DATA)),
        "chars": len(md),
        "pages": total_pages,
        "sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
        "converter": converter_name,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--workers", type=int, default=1, help="兼容参数")
    args = ap.parse_args()

    rows = [json.loads(l) for l in MANIFEST.read_text(encoding="utf-8").splitlines() if l.strip()]
    todo = [r for r in rows if not args.only or r["id"].startswith(args.only)]
    print(f"待转换 {len(todo)} / {len(rows)} 条（SEC HTML -> Markdown 原文）")

    ok = skip = fail = 0
    for n, row in enumerate(todo, 1):
        try:
            info = convert_row(row)
        except Exception as e:
            print(f"[{n}/{len(todo)}] {row['id']} 失败：{e}", file=sys.stderr)
            fail += 1
            continue
        if "skipped" in info:
            row["markdown"] = info
            skip += 1
            continue
        row["markdown"] = info
        ok += 1
        print(f"[{n}/{len(todo)}] {row['date']} {row['category']:<7} {info['pages']:>4}p "
              f"{info['chars']:>8}c {row['title_en'][:42]}", flush=True)

    tmp = MANIFEST.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    tmp.replace(MANIFEST)
    print(f"\n完成：新转 {ok}，跳过 {skip}，失败 {fail}")
    return 1 if fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
