#!/usr/bin/env python3
"""把 公告/raw/ 里的 PDF 转成 Markdown，落到 公告/markdown/ 下同名 .md。

两种引擎，按文档类型自动选：

- **叙述类**（公告及通告、业绩、年报、通函、招股章程）用 ``pymupdf4llm``：
  能识别标题、加粗、真正的 Markdown 表格和脚注，人看着舒服；
- **表单类**（月報表、翌日披露報表这种港交所网格表格）用 ``pdftotext -layout``：
  这类表格行列很宽，pymupdf4llm 会把单元格切碎、把「公司」拆成「公/司」，
  反而是保留排版的纯文本更准、更容易用正则抽数。

对外表现一致：一份公告 -> 一个 .md，带 front matter、页标记、原文链接。

用法：
    python3 scripts/convert.py                 # 全部（已转且未变则跳过）
    python3 scripts/convert.py --only 12308381
    python3 scripts/convert.py --engine poppler   # 强制单引擎
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import os
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from zhconv import t2s  # noqa: E402

ROOT = HERE.parent
DATA = ROOT / "公告"
RAW = DATA / "raw"
MD = DATA / "markdown"
MANIFEST = DATA / "manifest.jsonl"
VENV_CANDIDATES = [
    ROOT / ".venv" / "bin" / "python",
    ROOT / ".venv" / "Scripts" / "python.exe",
    ROOT.parents[1] / ".venv" / "bin" / "python",
    ROOT.parents[1] / ".venv" / "Scripts" / "python.exe",
]
VENV_PY = next((p for p in VENV_CANDIDATES if p.exists()), VENV_CANDIDATES[0])
COMPANY = json.loads((ROOT / "公司.json").read_text(encoding="utf-8"))

FORM_CATEGORIES = {"月報表", "翌日披露報表"}
TABLE_GAP = re.compile(r"\S\s{2,}\S")
PAGE_MARK = re.compile(r"<!-- page: (\d+) -->")
CJK = r"\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"
CJK_SPACE = re.compile(rf"(?<=[{CJK}])[ \t]+(?=[{CJK}])")


def have_pymupdf() -> bool:
    try:
        import pymupdf4llm  # noqa: F401
        return True
    except Exception:
        return False


def maybe_reexec_in_venv() -> None:
    """用系统 python3 跑、但装了 .venv 时，自动切到 .venv 解释器再跑一遍。"""
    if have_pymupdf() or not VENV_PY.exists():
        return
    if sys.executable == str(VENV_PY) or sys.prefix != sys.base_prefix:
        return
    print(f"[info] 切换到 {VENV_PY}（带 pymupdf4llm）", file=sys.stderr)
    os.environ["HZ_CONVERT_REEXEC"] = "1"
    os.execv(str(VENV_PY), [str(VENV_PY), "-u", str(Path(__file__).resolve()), *sys.argv[1:]])





# ---------------------------------------------------------------- 文本后处理
def cleanup(text: str, *, tables: bool, squeeze_cjk: bool) -> str:
    """去掉 PDF 抽取带来的噪声：单元格 <br>、行尾空白、被折行插进词中的空格。

    ``squeeze_cjk`` 只对 pymupdf4llm 生效：它按文本行抽取，会把「對其準確性 或」
    这种换行处的空格带进来。``pdftotext -layout`` 里的空格是**列对齐**，
    压掉就把表格压塌了（「截至月份: 2026年10月31日 狀態」会粘成一串）。
    """
    out: list[str] = []
    in_fence = False
    for ln in text.split("\n"):
        s = ln.rstrip()
        if s.startswith("```"):
            in_fence = not in_fence
        if tables:
            s = re.sub(r"<br\s*/?>", " ", s)
        if squeeze_cjk and not s.startswith("|") and not in_fence:
            s = CJK_SPACE.sub("", s)
        out.append(s)
    # 压掉三个以上连续空行
    res: list[str] = []
    blank = 0
    for s in out:
        if not s.strip():
            blank += 1
            if blank > 2:
                continue
        else:
            blank = 0
        res.append(s)
    return "\n".join(res).strip("\n")


def fence_tables(text: str) -> str:
    """（poppler 引擎）把连续「多列对齐」的行块包进 ```text，保住表格排版。"""
    lines = [ln.rstrip() for ln in text.split("\n")]
    out: list[str] = []
    block: list[str] = []

    def flush() -> None:
        if not block:
            return
        if len(block) >= 2:
            out.extend(["```text", *block, "```"])
        else:
            out.extend(block)
        block.clear()

    for idx, ln in enumerate(lines):
        if ln.strip() and TABLE_GAP.search(ln):
            block.append(ln)
            continue
        if not ln.strip() and block:
            # 表格行之间常有空行（-layout 抽出来就是这样），后面还是表格行就并进同一块
            nxt = next((x for x in lines[idx + 1:] if x.strip()), "")
            if nxt and TABLE_GAP.search(nxt):
                block.append("")
                continue
        flush()
        out.append(ln)
    flush()
    return "\n".join(out)


# ---------------------------------------------------------------- 各引擎入口
def poppler_pages(pdf: Path) -> list[str]:
    if shutil.which("pdftotext"):
        res = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), "-"],
                             capture_output=True)
        if res.returncode != 0:
            raise RuntimeError(f"pdftotext 失败：{res.stderr.decode('utf-8', 'replace')[:200]}")
        pages = res.stdout.decode("utf-8", "replace").split("")
        if pages and not pages[-1].strip():
            pages.pop()
        return pages
    # Fallback: C++ MuPDF get_text(sort=True) — ~150x faster than pymupdf4llm, no external binary needed
    import pymupdf
    doc = pymupdf.open(str(pdf))
    try:
        return [p.get_text("text", sort=True) for p in doc]
    finally:
        doc.close()



def pymupdf_pages(pdf: Path) -> list[str]:
    import pymupdf4llm
    chunks = pymupdf4llm.to_markdown(str(pdf), page_chunks=True, show_progress=False,
                                     write_images=False, embed_images=False)
    return [c["text"] for c in chunks]


def render_pages(pages: list[str], engine: str) -> str:
    parts = []
    for i, p in enumerate(pages, 1):
        body = p.strip("\n")
        if engine == "poppler":
            body = fence_tables(body)
        body = cleanup(body, tables=(engine == "pymupdf4llm"),
                       squeeze_cjk=(engine == "pymupdf4llm"))
        parts.append(f"<!-- page: {i} -->\n\n{body}" if body.strip() else f"<!-- page: {i} -->")
    return "\n\n".join(parts)


def front_matter(row: dict, converter: str, pages: int) -> str:
    def q(v: str) -> str:
        return json.dumps(v, ensure_ascii=False)

    title = row["title_en"] if (row.get("local") or {}).get("lang") == "en" else (row["title_zh"] or row["title_en"])
    return "\n".join([
        "---",
        f"id: {q(row['id'])}",
        f"date: {row['date']}",
        f"time: {q(row['time'])}",
        f"title: {q(title)}",
        f"title_hans: {q(t2s(title))}",
        f"title_en: {q(row['title_en'])}",
        f"category: {q(row['category'])}",
        f"tags: {json.dumps(row['tags'], ensure_ascii=False)}",
        f"pages: {pages}",
        f"source: {q((row.get('local') or {}).get('source_url') or row['url_zh'] or row['url_en'])}",
        f"converter: {q(converter)}",
        "---",
    ])


def pick_engine(row: dict, forced: str) -> str:
    if forced != "auto":
        return forced
    if row["category"] in FORM_CATEGORIES:
        return "poppler"
    return "pymupdf4llm" if have_pymupdf() else "poppler"


def ocr_pdf_pages(pdf_path: Path) -> list[str] | None:
    """扫描件 PDF 兜底 OCR：按可用环境优先调用 RapidOCR，其次 tesseract CLI；均不可用则返回 None。"""
    import tempfile
    # 1. 尝试 rapidocr_onnxruntime + pdftoppm / fitz
    try:
        from rapidocr_onnxruntime import RapidOCR  # type: ignore
        ocr = RapidOCR()
        with tempfile.TemporaryDirectory() as td:
            if shutil.which("pdftoppm"):
                subprocess.run(["pdftoppm", "-png", "-r", "180", str(pdf_path), f"{td}/p"], check=True, capture_output=True)
                imgs = sorted(Path(td).glob("p-*.png"))
                out_pages = []
                for im in imgs:
                    res, _ = ocr(str(im))
                    out_pages.append("\n".join(line[1] for line in (res or [])))
                if out_pages:
                    return out_pages
    except Exception:
        pass
    # 2. 尝试 tesseract CLI + pdftoppm
    if shutil.which("tesseract") and shutil.which("pdftoppm"):
        try:
            with tempfile.TemporaryDirectory() as td:
                subprocess.run(["pdftoppm", "-png", "-r", "200", str(pdf_path), f"{td}/p"], check=True, capture_output=True)
                imgs = sorted(Path(td).glob("p-*.png"))
                out_pages = []
                for im in imgs:
                    r = subprocess.run(["tesseract", str(im), "stdout", "-l", "chi_sim+eng"], capture_output=True, text=True)
                    out_pages.append((r.stdout or "").strip())
                if out_pages:
                    return out_pages
        except Exception:
            pass
    return None


def _avg_non_ws_chars(pages: list[str]) -> float:
    if not pages:
        return 0.0
    return sum(len(re.sub(r"\s+", "", p)) for p in pages) / len(pages)


def convert_row(row: dict, forced_engine: str = "auto") -> dict | None:
    local = row.get("local") or {}
    if local.get("unavailable"):
        return {"skipped": local.get("note", "无附件")}

    engine = pick_engine(row, forced_engine)
    title = row["title_en"] if local.get("lang") == "en" else (row["title_zh"] or row["title_en"])
    # 多檔案公告落在「年/日期_id_标题/」，取目录名，否则会撞成 index.md
    stem = (Path(local["index"]).parent.name if local.get("parts")
            else Path(local.get("pdf", "x")).stem)
    out = MD / row["date"][:4] / (stem + ".md")
    out.parent.mkdir(parents=True, exist_ok=True)
    needs_ocr = False

    if local.get("parts"):
        sections, total = [], 0
        for i, part in enumerate(local["parts"], 1):
            pdf_p = DATA / part["pdf"]
            pages = (poppler_pages if engine == "poppler" else pymupdf_pages)(pdf_p)
            if _avg_non_ws_chars(pages) < 30:
                ocr_p = ocr_pdf_pages(pdf_p)
                if ocr_p and _avg_non_ws_chars(ocr_p) > _avg_non_ws_chars(pages):
                    pages = ocr_p
                else:
                    needs_ocr = True
            total += len(pages)
            sections.append(f"## 第 {i} 部分：{part['label']}\n\n"
                            f"> 原件：`{part['pdf']}`\n\n" + render_pages(pages, engine))
        body = "\n\n".join(sections)
        converter = f"{engine}（多檔案按章节拼接）"
    else:
        pdf_p = DATA / local["pdf"]
        pages = (poppler_pages if engine == "poppler" else pymupdf_pages)(pdf_p)
        converter = "pymupdf4llm" if engine == "pymupdf4llm" else "poppler/pdftotext -layout"
        # 空壳检测：单页平均有效字数 <30 判定为扫描版图片 PDF，自动尝试 OCR 兜底
        if pages and _avg_non_ws_chars(pages) < 30:
            ocr_p = ocr_pdf_pages(pdf_p)
            if ocr_p and _avg_non_ws_chars(ocr_p) > _avg_non_ws_chars(pages):
                pages = ocr_p
                converter = f"{converter}+ocr"
                print(f"  [OCR] {row['id']} 扫描件 PDF 已通过 OCR 补提正文", file=sys.stderr)
            else:
                needs_ocr = True
                print(f"  [NEEDS_OCR] {row['id']} 疑似扫描件空壳（均页 <30 字）且未检测到本地 OCR 引擎", file=sys.stderr)
        total = len(pages)
        body = render_pages(pages, engine)

    tags = f" - [{'; '.join(row['tags'])}]" if row["tags"] else ""
    ex_map = {"SSE": "SH", "SH": "SH", "SZSE": "SZ", "SZ": "SZ", "BSE": "BJ", "BJ": "BJ", "HKEX": "HK", "HK": "HK"}
    suffix = ex_map.get(str(COMPANY.get("exchange", "SSE")).upper(), "SH")
    source_name = "港交所披露易" if suffix == "HK" else "巨潮资讯网（CNINFO）"
    md = (front_matter(row, converter, total)
          + f"\n\n# {title}\n\n"
          + f"> {source_name} · {COMPANY['code']}.{suffix} · {row['date']} {row['time']} · {row['category']}{tags}"
          + f" · 共 {total} 页\n>\n> 原文：<{local.get('source_url') or row['url_zh'] or row['url_en']}>\n\n"
          + body + "\n")
    tmp = out.with_suffix(".md.part")
    tmp.write_text(md, encoding="utf-8")
    tmp.replace(out)
    res = {"path": str(out.relative_to(DATA)), "chars": len(md), "pages": total,
           "sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(), "converter": converter}
    if needs_ocr:
        res["needs_ocr"] = True
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--engine", default="auto", choices=["auto", "poppler", "pymupdf4llm"])
    # 分片：#页数区间，方便多个进程并行（pymupdf4llm 约 0.6s/页，单进程跑 5000 页要一小时）
    ap.add_argument("--min-pages", type=int, default=0)
    ap.add_argument("--max-pages", type=int, default=10 ** 9)
    ap.add_argument("--no-manifest", action="store_true", help="只写 Markdown，不更新 manifest（并行分片用）")
    ap.add_argument("--forms-only", action="store_true",
                    help="只处理表单类（月報表 / 翌日披露報表），用于修排版后重刷")
    ap.add_argument("--relink", action="store_true",
                    help="不转换，只按磁盘上的 Markdown 回填 manifest 元数据")
    ap.add_argument("--workers", type=int, default=1,
                    help="并行转换进程数（默认 1；大批量首次转换可开 4–8）")
    args = ap.parse_args()
    maybe_reexec_in_venv()

    rows = [json.loads(l) for l in MANIFEST.read_text(encoding="utf-8").splitlines() if l.strip()]

    if args.relink:
        missing = 0
        for row in rows:
            local = row.get("local") or {}
            if local.get("unavailable"):
                row["markdown"] = {"skipped": local.get("note", "无附件")}
                continue
            stem = (Path(local["index"]).parent.name if local.get("parts")
                    else Path(local.get("pdf", "x")).stem)
            f = MD / row["date"][:4] / (stem + ".md")
            if not f.exists():
                missing += 1
                row["markdown"] = {}
                continue
            text = f.read_text(encoding="utf-8")
            row["markdown"] = {
                "path": str(f.relative_to(DATA)), "chars": len(text),
                "pages": len(PAGE_MARK.findall(text)),
                "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                "converter": (re.search(r"^converter: \"(.*)\"$", text, re.M) or [None, ""])[1],
            }
        tmp = MANIFEST.with_suffix(".jsonl.tmp")
        with tmp.open("w", encoding="utf-8") as fh:
            for row in rows:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        tmp.replace(MANIFEST)
        print(f"relink 完成：{len(rows) - missing} 条有 Markdown，{missing} 条缺")
        return 0

    def pages_of(r: dict) -> int:
        return (r.get("local") or {}).get("pages") or 0

    todo = [r for r in rows
            if (not args.only or r["id"].startswith(args.only))
            and args.min_pages <= pages_of(r) <= args.max_pages
            and (not args.forms_only or r["category"] in FORM_CATEGORIES)]
    print(f"待转换 {len(todo)} / {len(rows)} 条（engine={args.engine}, "
          f"pymupdf4llm={'可用' if have_pymupdf() else '不可用'}）")
    ok = skip = fail = 0

    def consume(n: int, row: dict, info: dict | None, err: Exception | None) -> None:
        nonlocal ok, skip, fail
        if err is not None:
            print(f"[{n}/{len(todo)}] {row['id']} 转换失败：{err}", file=sys.stderr)
            fail += 1
            return
        if not info or "skipped" in info:
            row["markdown"] = {"skipped": (info or {}).get("skipped")}
            skip += 1
            return
        if not args.force and (row.get("markdown") or {}).get("sha256") == info["sha256"]:
            skip += 1
            return
        row["markdown"] = info
        ok += 1
        print(f"[{n}/{len(todo)}] {row['date']} {row['id']} {info['pages']:>4}p "
              f"{info['chars']:>8}c {info['converter'][:14]:<14} {row['title_zh'][:30]}", flush=True)

    if args.workers > 1:
        with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers) as ex:
            futures = {ex.submit(convert_row, row, args.engine): (n, row)
                       for n, row in enumerate(todo, 1)}
            for fut in concurrent.futures.as_completed(futures):
                n, row = futures[fut]
                try:
                    consume(n, row, fut.result(), None)
                except Exception as e:
                    consume(n, row, None, e)
    else:
        for n, row in enumerate(todo, 1):
            try:
                consume(n, row, convert_row(row, args.engine), None)
            except Exception as e:
                consume(n, row, None, e)

    if not args.no_manifest:
        tmp = MANIFEST.with_suffix(".jsonl.tmp")
        with tmp.open("w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        tmp.replace(MANIFEST)
    print(f"\n完成：新转 {ok}，跳过 {skip}，失败 {fail}")
    return 1 if fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
