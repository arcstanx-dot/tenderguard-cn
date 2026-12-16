"""v0.2.6 credibility fixes: per-page PDF coverage, DOCX order,
unspecified deadline times, amount wording, install hints."""

from tenderguard.cli import build_parser
from tenderguard.compare import compare_texts
from tenderguard.consistency import check_consistency
from tenderguard.extract import extract_dates
from tenderguard.readers import TenderGuardError, _missing, read_document
from tenderguard.report import check_file, check_text

LONG = "招标文件正文内容用于填充文本量，确保解析完整性判断有足够字符。" * 12


def _minimal_pdf(pages_text):
    """Build a tiny valid PDF; empty string page = scanned/blank page."""
    objects = []

    def obj(body):
        objects.append(body if isinstance(body, bytes) else body.encode())
        return len(objects)

    font = obj("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    page_ids = []
    content_ids = []
    for text in pages_text:
        if text:
            stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
        else:
            stream = b""
        cid = obj(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream))
        content_ids.append(cid)
    pages_placeholder = len(objects) + len(pages_text) + 1
    for cid in content_ids:
        pid = obj(
            f"<< /Type /Page /Parent {pages_placeholder} 0 R "
            f"/MediaBox [0 0 612 792] /Contents {cid} 0 R "
            f"/Resources << /Font << /F1 {font} 0 R >> >> >>"
        )
        page_ids.append(pid)
    kids = " ".join(f"{p} 0 R" for p in page_ids)
    pages_id = obj(f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>")
    assert pages_id == pages_placeholder
    catalog = obj(f"<< /Type /Catalog /Pages {pages_id} 0 R >>")
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root {catalog} 0 R >>\n"
        f"startxref\n{xref}\n%%EOF\n"
    ).encode()
    return bytes(out)


def test_mixed_pdf_blank_pages_partial_coverage(tmp_path):
    # Two text pages + one blank (scanned-insert) page.
    text = " ".join(["TenderGuardMixedPageText"] * 30)
    path = tmp_path / "mixed.pdf"
    path.write_bytes(_minimal_pdf([text, "", text]))
    result = check_file(path)
    assert result["parse_status"]["blank_pages"] == [2]
    assert result["parse_status"]["mixed_pages"] is True
    assert result["coverage_status"] == "partial"
    assert "第 2 页" in result["parse_status"]["message"]


def test_mixed_meta_strict_coverage_partial():
    result = check_text(
        LONG, parse_meta={"format": "pdf", "pages": 3,
                          "page_characters": [500, 0, 500]}
    )
    assert result["parse_status"]["status"] == "ok"
    assert result["coverage_status"] == "partial"


def test_docx_native_order(tmp_path):
    import docx

    doc = docx.Document()
    doc.add_paragraph("第一段正文")
    table = doc.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "项目名称"
    table.rows[0].cells[1].text = "示例项目"
    doc.add_paragraph("表格之后正文")
    path = tmp_path / "ordered.docx"
    doc.save(str(path))
    text = read_document(path)
    assert text.index("第一段正文") < text.index("项目名称")
    assert text.index("项目名称") < text.index("表格之后正文")


def test_deadline_without_time_not_specified():
    dates, warnings = extract_dates("投标截止时间：2027年3月22日。")
    entry = dates["submission"]
    assert entry["time_status"] == "not_specified"
    assert not entry["datetime"].endswith("17:00")
    assert any("时刻未指定" in w for w in warnings)


def test_amendment_dateless_time_does_not_override():
    tender = LONG + "\n项目名称：示例项目\n投标截止时间：2027年3月22日09时00分\n"
    bid = LONG + "\n项目名称：示例项目\n"
    amendment = "答疑文件\n投标截止时间：2027年3月22日\n"
    result = compare_texts(
        tender, bid, amendments=[("答疑", amendment)]
    )
    deadline = result["tender"]["requirements"]["submission_deadline"]
    assert deadline["value"] == "2027-03-22 09:00"
    assert any("时刻未指定" in w for w in result["warnings"])


def test_amount_wording_no_default_uppercase():
    text = "投标总价：1185000元\n大写：人民币壹佰壹拾捌万元整\n"
    findings = check_consistency(text)
    titles = [f["title"] for f in findings]
    assert any("核对实际报价及招标文件修正规则" in t for t in titles)
    assert not any("以大写为准" in t for t in titles)


def test_missing_dependency_hint_is_pypi_install():
    err = _missing("pdf", "pypdf")
    assert isinstance(err, TenderGuardError)
    message = str(err)
    assert "尚未发布到 PyPI" not in message
    assert "pip install 'tenderguard-cn[pdf]'" in message
    assert "pip install 'tenderguard-cn[all]'" in message


def test_amendment_help_wording(capsys):
    parser = build_parser()
    try:
        parser.parse_args(["compare", "-h"])
    except SystemExit:
        pass
    out = capsys.readouterr().out
    assert "可重复传入" in out
    assert "无冲突变更覆盖原要求" in out
    assert "需人工确认" in out
