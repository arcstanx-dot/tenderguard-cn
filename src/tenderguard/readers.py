"""Local document readers.

Core text formats (TXT/Markdown/CSV) work with zero dependencies.
PDF, DOCX and XLSX use optional dependencies; when one is missing the
error message says exactly what to install instead of crashing with an
import traceback. Nothing here touches the network.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

from .text import clean_text, display


# DOCX/XLSX are ZIP containers: a small crafted file can expand to
# gigabytes (zip bomb) or declare a huge sparse sheet.  Refuse beyond
# generous budgets instead of dying with MemoryError; real tender
# documents are orders of magnitude below these caps.
_MAX_ZIP_MEMBERS = 5_000
_MAX_ZIP_UNCOMPRESSED = 256 * 1024 * 1024
_MAX_XLSX_CELLS = 2_000_000


def _check_zip_budget(path: Path) -> None:
    try:
        with zipfile.ZipFile(path) as zf:
            infos = zf.infolist()
    except (zipfile.BadZipFile, OSError) as exc:
        raise TenderGuardError(f"解析失败：{display(path.name)}（不是有效的 ZIP 容器）") from exc
    total = sum(info.file_size for info in infos)
    if len(infos) > _MAX_ZIP_MEMBERS or total > _MAX_ZIP_UNCOMPRESSED:
        raise TenderGuardError(
            f"拒绝解析：{display(path.name)} 解压后约 {total // (1024 * 1024)} MB"
            f"（{len(infos)} 个成员），超过安全上限，疑似压缩炸弹或异常文件"
        )


class TenderGuardError(Exception):
    """A user-facing error (bad file, missing optional dependency, ...)."""


def _missing(kind: str, package: str) -> TenderGuardError:
    return TenderGuardError(
        f"读取 {kind.upper()} 需要可选依赖 {package}。"
        f"请安装：pip install 'tenderguard-cn[{kind}]'"
        "（或 pip install 'tenderguard-cn[all]' 一次装齐）"
    )


def read_text_file(path: Path) -> str:
    """Read a text file: UTF-8 first, GB18030 fallback (common on Windows)."""
    raw = path.read_bytes()
    for bom, enc in (
        (b"\xff\xfe\x00\x00", "utf-32"),
        (b"\x00\x00\xfe\xff", "utf-32"),
        (b"\xff\xfe", "utf-16"),
        (b"\xfe\xff", "utf-16"),
    ):
        if raw.startswith(bom):
            try:
                return raw.decode(enc)
            except UnicodeDecodeError as exc:
                raise TenderGuardError(f"文件编码无法识别：{display(path.name)}") from exc
    if raw.startswith((b"%PDF-", b"PK\x03\x04", b"\x89PNG", b"\xff\xd8\xff")) or b"\x00" in raw:
        raise TenderGuardError(
            f"不是文本文件（疑似二进制文件改了后缀）：{display(path.name)}"
        )
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    raise TenderGuardError(f"文件编码无法识别（UTF-8/GBK 均失败）：{display(path.name)}")


def _read_pdf(path: Path) -> tuple[str, dict]:
    """Extract PDF text page by page (pypdf by default, BSD-licensed).

    PyMuPDF is used only when pypdf is absent: it is AGPL/commercial
    dual-licensed, so it stays an optional extra (``.[pdf-mupdf]``),
    never the default dependency. Per-page character counts are kept
    so mixed text/scanned documents can be reported honestly.
    """
    try:
        from pypdf import PdfReader
    except ImportError:
        PdfReader = None
    if PdfReader is not None:
        reader = PdfReader(str(path))
        page_texts = [(page.extract_text() or "") for page in reader.pages]
    else:
        try:
            import pymupdf
        except ImportError as exc:
            raise _missing("pdf", "pypdf") from exc
        with pymupdf.open(path) as doc:
            page_texts = [page.get_text() for page in doc]
    meta = {
        "pages": len(page_texts),
        "page_characters": [len("".join(p.split())) for p in page_texts],
    }
    return "\n".join(page_texts), meta


# Horizontal tables (header row + data rows) must be mapped by column:
# flattening them as ``项目编号 || 投标总价（元） || 工期（天）`` makes the
# header itself look like a field value.  With exactly one data row the
# columns become labelled lines; with several data rows the mapping is
# ambiguous (which row is this bid?) and no field is auto-extracted.
_HEADER_LABELS = (
    "项目名称", "工程名称", "项目编号", "招标编号", "采购编号", "标段名称",
    "标段", "包号", "投标人名称", "投标单位名称", "供应商名称", "投标人",
    "投标总价", "投标总报价", "投标报价总价", "报价总价", "总报价", "投标报价",
    "最高投标限价", "最高限价", "招标控制价", "控制价", "采购预算", "预算金额",
    "项目预算", "投标保证金", "保证金", "工期", "服务期限", "服务期",
    "投标有效期", "响应有效期", "项目经理", "总监理工程师", "项目总监",
    "投标截止时间", "开标时间",
)
_HEADER_UNIT_RE = re.compile(r"[（(]\s*(亿元|万元|亿|万|元|日历天|天|个月|月|年|%|％)\s*[）)]\s*$")


def _header_cell(cell: str) -> tuple[str, str] | None:
    """(label, unit) when a cell is exactly a known field header."""
    text = " ".join(str(cell).split()).strip(" ：:|")
    unit = ""
    m = _HEADER_UNIT_RE.search(text)
    if m:
        unit = m.group(1)
        text = text[: m.start()].strip()
    if text in _HEADER_LABELS:
        return text, unit
    return None


def _is_header_row(cells: list[str]) -> bool:
    nonempty = [c for c in cells if c.strip()]
    if len(nonempty) < 2:
        return False
    headers = sum(1 for c in nonempty if _header_cell(c))
    return headers >= 2 and headers >= len(nonempty) - 1


def _rows_to_lines(rows: list[list[str]]) -> tuple[list[str], int]:
    """Flatten table rows; returns (lines, ambiguous_table_count).

    Vertical label/value rows keep the ``label || value`` form.
    A horizontal header row is never emitted as a value row: one
    data row maps by column to labelled lines, multiple data rows
    are kept readable but unmapped and counted as ambiguous so
    coverage can report partial instead of guessing a row.
    """
    out: list[str] = []
    ambiguous = 0
    i = 0
    while i < len(rows):
        cells = [c.strip() for c in rows[i]]
        if not any(cells):
            i += 1
            continue
        if _is_header_row(cells):
            data: list[list[str]] = []
            j = i + 1
            while j < len(rows) and any(c.strip() for c in rows[j]):
                data.append([c.strip() for c in rows[j]])
                j += 1
            if len(data) == 1:
                for header, value in zip(cells, data[0]):
                    if not value:
                        continue
                    parsed = _header_cell(header)
                    if parsed:
                        label, unit = parsed
                        suffix = unit if unit and re.search(r"\d$", value) else ""
                        out.append(f"{label}：{value}{suffix}")
                    elif header:
                        out.append(f"{header}：{value}")
            elif len(data) > 1:
                ambiguous += 1
                out.append(
                    "表格多行数据歧义：表头为 "
                    + " / ".join(c for c in cells if c)
                    + f"，共 {len(data)} 行数据，未自动映射字段，需人工确认哪一行对应本文件"
                )
                for row in data:
                    out.append(" / ".join(row))
            i = j
            continue
        deduped = [c for k, c in enumerate(cells)
                   if c and (k == 0 or c != cells[k - 1])]
        out.append(" || ".join(deduped))
        i += 1
    return out, ambiguous


def _docx_table_rows(table) -> list[list[str]]:
    rows: list[list[str]] = []
    for row in table.rows:
        # python-docx repeats the same _tc for every grid column a
        # merged cell spans.  Keep one entry per grid column (text
        # repeated) so header/data columns stay aligned; dropping
        # spanned columns shifts later values under wrong headers
        # (e.g. a merged 330,000 price cell made 100 read as price).
        cells = [" ".join(cell.text.split()) for cell in row.cells]
        # Keep blank rows: they separate table blocks for the header
        # mapper; dropping them merges two single-row tables into one
        # ambiguous multi-row block.
        rows.append(cells)
        seen: set[int] = set()
        for cell in row.cells:
            if id(cell._tc) in seen:
                continue
            seen.add(id(cell._tc))
            for nested in cell.tables:
                rows.extend(_docx_table_rows(nested))
    return rows



def _docx_ordered_text(document) -> tuple[str, int]:
    """Paragraphs and tables interleaved in native document order.

    Evidence line order should follow the document: front-matter
    tables sit where they actually are, not after the whole body.
    Returns (text, ambiguous horizontal table count).
    """
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    out: list[str] = []
    ambiguous = 0

    def walk(element) -> None:
        nonlocal ambiguous
        for child in element.iterchildren():
            if child.tag.endswith("}p"):
                text = Paragraph(child, document).text
                if text.strip():
                    out.append(text)
            elif child.tag.endswith("}tbl"):
                lines, count = _rows_to_lines(
                    _docx_table_rows(Table(child, document)))
                ambiguous += count
                out.extend(lines)
            else:
                # Block containers (w:sdt/w:sdtContent, w:smartTag,
                # w:ins, ...) wrap real paragraphs/tables; descending
                # keeps their text instead of silently dropping it.
                walk(child)

    walk(document.element.body)
    return "\n".join(out), ambiguous


def _read_docx(path: Path) -> tuple[str, dict]:
    try:
        import docx
    except ImportError as exc:
        raise _missing("docx", "python-docx") from exc
    _check_zip_budget(path)
    document = docx.Document(str(path))
    text, ambiguous = _docx_ordered_text(document)
    return text, {"ambiguous_tables": ambiguous}


def _read_xlsx(path: Path) -> tuple[str, dict]:
    try:
        import openpyxl
    except ImportError as exc:
        raise _missing("xlsx", "openpyxl") from exc
    _check_zip_budget(path)
    wb = openpyxl.load_workbook(path, data_only=True)
    try:
        wb_formula = openpyxl.load_workbook(path, data_only=False)
    except Exception:
        wb_formula = None
    out: list[str] = []
    ambiguous = 0
    content_chars = 0
    for ws in wb.worksheets:
        cells = (ws.max_row or 0) * (ws.max_column or 0)
        if cells > _MAX_XLSX_CELLS:
            raise TenderGuardError(
                f"拒绝解析：工作表 {display(ws.title)} 范围 "
                f"{ws.max_row}×{ws.max_column} 共 {cells} 个单元格，"
                "超过安全上限（稀疏表或异常文件），请删去远端空单元格后重查"
            )
        out.append(f"## {ws.title}")
        ws_formula = wb_formula[ws.title] if wb_formula is not None else None
        rows: list[list[str]] = []
        for row in ws.iter_rows():
            vals: list[str] = []
            for cell in row:
                value = cell.value
                if value is None and ws_formula is not None:
                    formula = ws_formula[cell.coordinate].value
                    if isinstance(formula, str) and formula.startswith("="):
                        value = formula
                if isinstance(value, float) and value.is_integer():
                    value = int(value)
                text_value = (
                    "" if value is None
                    else str(value).replace("\n", " ").replace("|", "｜")
                )
                content_chars += len("".join(text_value.split()))
                vals.append(text_value)
            rows.append(vals)
        # Trim trailing empty columns so header detection sees the
        # real table width; blank rows separate table blocks.
        width = max((len(r) for r in rows), default=0)
        while width and all(not r[width - 1].strip() for r in rows if len(r) >= width):
            width -= 1
        lines, count = _rows_to_lines([r[:width] for r in rows])
        ambiguous += count
        out.extend(lines)
    if content_chars == 0:
        # Sheet titles alone are not content: an all-blank workbook
        # must not pass the empty-document check on generated headings.
        raise TenderGuardError(
            f"未抽到任何文本：{display(path.name)}（所有工作表均为空）"
        )
    return "\n".join(out), {
        "ambiguous_tables": ambiguous,
        "content_characters": content_chars,
    }


_READERS = {
    ".pdf": _read_pdf,
    ".docx": _read_docx,
    ".xlsx": _read_xlsx,
}

SUPPORTED_SUFFIXES = (".txt", ".md", ".markdown", ".csv", ".pdf", ".docx", ".xlsx")


def read_document_with_meta(path: str | Path) -> tuple[str, dict]:
    """Read ``path``; return (cleaned text, meta with format/pages).

    Raises :class:`TenderGuardError` with an actionable message for a
    missing file, an unsupported suffix, a missing optional dependency,
    or a document from which no text could be extracted (for example a
    scanned-image PDF, which needs OCR first).
    """
    p = Path(path)
    try:
        is_file = p.is_file()
    except OSError as exc:  # e.g. no search permission on a parent dir
        raise TenderGuardError(
            f"无法访问文件：{display(p)}（{display(exc)}）"
        ) from exc
    if not is_file:
        raise TenderGuardError(f"文件不存在：{display(p)}")
    suffix = p.suffix.lower()
    meta: dict = {"format": suffix.lstrip(".") or None, "pages": None}
    try:
        if suffix in (".txt", ".md", ".markdown", ".csv"):
            raw = read_text_file(p)
        elif suffix == ".pdf":
            raw, pdf_meta = _read_pdf(p)
            meta.update(pdf_meta)
        elif suffix in _READERS:
            raw, reader_meta = _READERS[suffix](p)
            meta.update(reader_meta)
        else:
            raise TenderGuardError(
                f"不支持的文件类型 {display(suffix) if suffix else '(无后缀)'}，"
                f"支持：{', '.join(SUPPORTED_SUFFIXES)}"
            )
    except TenderGuardError:
        raise
    except Exception as exc:  # corrupt file, encrypted PDF, ...
        raise TenderGuardError(
            f"解析失败：{display(p.name)}（{type(exc).__name__}: {display(exc)}）"
        ) from exc
    text = clean_text(raw)
    if not text.strip():
        raise TenderGuardError(
            f"未抽到任何文本：{display(p.name)}（空文件，或扫描件 PDF 需先 OCR）"
        )
    return text, meta


def read_document(path: str | Path) -> str:
    """Read ``path`` and return cleaned plain text (see *_with_meta)."""
    return read_document_with_meta(path)[0]
