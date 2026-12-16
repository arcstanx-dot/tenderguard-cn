"""Local document readers.

Core text formats (TXT/Markdown/CSV) work with zero dependencies.
PDF, DOCX and XLSX use optional dependencies; when one is missing the
error message says exactly what to install instead of crashing with an
import traceback. Nothing here touches the network.
"""

from __future__ import annotations

from pathlib import Path

from .text import clean_text, display


class TenderGuardError(Exception):
    """A user-facing error (bad file, missing optional dependency, ...)."""


def _missing(kind: str, package: str) -> TenderGuardError:
    # Not on PyPI yet: point at a source checkout, never at a package
    # name that does not exist there.
    return TenderGuardError(
        f"读取 {kind.upper()} 需要可选依赖 {package}。本项目尚未发布到 PyPI，"
        f"请在源码目录安装：pip install '.[{kind}]'"
        "（或 pip install '.[all]' 一次装齐；"
        "仓库：https://github.com/arcstanx-dot/tenderguard-cn）"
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


def _docx_table_text(table) -> str:
    """Flatten one DOCX table to ``label || value`` lines.

    Key facts (deadlines, bonds, caps) usually live in the
    "instructions to bidders" front table, which paragraph-only
    extraction misses entirely.
    """
    out: list[str] = []

    def walk(table) -> None:
        for row in table.rows:
            seen: set[int] = set()
            cells: list[str] = []
            for cell in row.cells:
                if id(cell._tc) in seen or not cell.text.strip():
                    continue
                seen.add(id(cell._tc))
                cells.append(" ".join(cell.text.split()))
                for nested in cell.tables:
                    walk(nested)
            if cells:
                out.append(" || ".join(cells))

    walk(table)
    return "\n".join(out)



def _docx_ordered_text(document) -> str:
    """Paragraphs and tables interleaved in native document order.

    Evidence line order should follow the document: front-matter
    tables sit where they actually are, not after the whole body.
    """
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    out: list[str] = []
    for child in document.element.body.iterchildren():
        if child.tag.endswith("}p"):
            text = Paragraph(child, document).text
            if text.strip():
                out.append(text)
        elif child.tag.endswith("}tbl"):
            table_text = _docx_table_text(Table(child, document))
            if table_text:
                out.append(table_text)
    return "\n".join(out)


def _read_docx(path: Path) -> str:
    try:
        import docx
    except ImportError as exc:
        raise _missing("docx", "python-docx") from exc
    document = docx.Document(str(path))
    return _docx_ordered_text(document)


def _read_xlsx(path: Path) -> str:
    try:
        import openpyxl
    except ImportError as exc:
        raise _missing("xlsx", "openpyxl") from exc
    wb = openpyxl.load_workbook(path, data_only=True)
    try:
        wb_formula = openpyxl.load_workbook(path, data_only=False)
    except Exception:
        wb_formula = None
    out: list[str] = []
    for ws in wb.worksheets:
        out.append(f"## {ws.title}")
        ws_formula = wb_formula[ws.title] if wb_formula is not None else None
        for row in ws.iter_rows():
            vals: list[str] = []
            for cell in row:
                value = cell.value
                if value is None and ws_formula is not None:
                    formula = ws_formula[cell.coordinate].value
                    if isinstance(formula, str) and formula.startswith("="):
                        value = formula
                vals.append(
                    "" if value is None else str(value).replace("\n", " ").replace("|", "｜")
                )
            if any(vals):
                out.append(" | ".join(vals))
    return "\n".join(out)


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
    if not p.is_file():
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
            raw = _READERS[suffix](p)
        else:
            raise TenderGuardError(
                f"不支持的文件类型 {suffix or '(无后缀)'}，"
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
