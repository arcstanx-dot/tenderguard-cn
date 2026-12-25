"""TenderGuard-CN: offline compliance checker for Chinese tender documents.

Deterministic rules only. No network access, no external API, no API key:
documents never leave the local machine.
"""

__version__ = "0.4.3"

from .amounts import cn_amount_to_yuan
from .compare import compare_files, compare_texts, render_compare_markdown
from .csv_report import render_findings_csv
from .html_report import render_compare_html, render_html
from .readers import TenderGuardError, read_document
from .report import check_file, check_text, render_markdown
from .roles import detect_role

__all__ = [
    "__version__",
    "TenderGuardError",
    "check_file",
    "compare_files",
    "compare_texts",
    "render_compare_markdown",
    "render_findings_csv",
    "render_html",
    "render_compare_html",
    "check_text",
    "cn_amount_to_yuan",
    "detect_role",
    "read_document",
    "render_markdown",
]
