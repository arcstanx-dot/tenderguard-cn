"""Regression tests from the 2026-12-17 external audit (gpt-6.1-sol).

Each test reproduces a finding that was verified against the code
before fixing; see CHANGELOG for the list.
"""

from tenderguard.compare import compare_texts, normalize_section, render_compare_markdown
from tenderguard.consistency import check_consistency
from tenderguard.extract import extract_dates
from tenderguard.report import check_text, render_markdown


def test_noon_eleven_is_not_23():
    dates, _ = extract_dates("开标时间：2027年3月22日中午11点")
    assert dates["opening"]["datetime"] == "2027-03-22 11:00"
    dates, _ = extract_dates("开标时间：2027年3月22日中午1点")
    assert dates["opening"]["datetime"] == "2027-03-22 13:00"


def test_invalid_clock_time_flagged_invalid_not_unspecified():
    dates, _ = extract_dates("开标时间：2027年3月22日25点")
    assert dates["opening"]["time_status"] == "invalid"
    result = check_text("开标时间：2027年3月22日25点\n" + "项目名称：某市道路工程\n" * 10)
    assert "原文时刻无效" in render_markdown(result)


def test_yearless_date_tie_goes_to_latest_year_deterministically():
    text = (
        "公告日期：2025年12月20日\n"
        "投标截止时间：1月5日09时30分\n"
        "开标时间：2026年1月5日09时30分\n"
    )
    dates, _ = extract_dates(text)
    assert dates["submission"]["datetime"] == "2026-01-05 09:30"
    assert dates["submission"]["year_inferred"] is True


def test_section_eleven_and_twenty():
    assert normalize_section("第十一标段") == normalize_section("第11标段") == "11"
    assert normalize_section("第二十标段") == normalize_section("第20标段") == "20"
    assert normalize_section("第二十一标段") == "21"


def test_negative_amount_with_chinese_prefix_not_positive():
    findings = check_consistency(
        "投标总价：负100万元\n投标总价：100万元\n"
    )
    assert not any(f["title"] == "投标总价" for f in findings)


def test_registered_capital_uppercase_not_bid_total():
    result = compare_texts(
        "项目名称：某市道路工程\n最高限价：200万元\n工期：100天",
        "项目名称：某市道路工程\n注册资本：人民币壹亿元整\n"
        "投标总价：100万元\n大写：人民币壹佰万元整\n工期：90天",
    )
    assert not any(f["rule"] == "amount_cn_mismatch" for f in result["findings"])


def test_markdown_report_escapes_document_html():
    result = compare_texts(
        "项目名称：某市<img src=x onerror=alert(1)>工程\n最高限价：200万元\n工期：100天",
        "项目名称：某市道路工程\n投标总价：100万元\n工期：90天",
    )
    md = render_compare_markdown(result)
    assert "<img" not in md
    assert "&lt;img" in md


def test_deadline_and_opening_different_times_no_conflict():
    findings = check_consistency(
        "投标截止时间：2027年3月22日09时00分\n开标时间：2027年3月22日10时00分\n"
    )
    assert not any("时间" in f["title"] for f in findings)
    findings = check_consistency(
        "开标时间：2027年3月22日10时00分\n开标时间：2027年3月22日11时00分\n"
    )
    assert any(f["title"] == "开标时间" for f in findings)


def test_partial_parse_never_coverage_complete():
    from tenderguard.cli import _DEMO_BID, _DEMO_TENDER

    meta = {"pages": 100, "page_characters": [50] * 100, "format": "pdf"}
    result = compare_texts(_DEMO_TENDER, _DEMO_BID, tender_meta=meta)
    assert result["tender"]["parse_status"]["status"] == "partial"
    assert result["coverage_status"] == "partial"


def test_xlsx_blank_workbook_rejected(tmp_path):
    pytest = __import__("pytest")
    pytest.importorskip("openpyxl")
    from openpyxl import Workbook

    from tenderguard.readers import TenderGuardError, read_document

    wb = Workbook()
    for i in range(9):
        wb.create_sheet(f"空白工作表{i:02d}")
    path = tmp_path / "blank.xlsx"
    wb.save(path)
    with pytest.raises(TenderGuardError):
        read_document(path)


def test_xlsx_sparse_huge_sheet_refused(tmp_path):
    pytest = __import__("pytest")
    pytest.importorskip("openpyxl")
    from openpyxl import Workbook

    from tenderguard.readers import TenderGuardError, read_document

    wb = Workbook()
    ws = wb.active
    ws["A1"] = "项目名称：某市道路工程"
    ws["XFD1048576"] = "远端"
    path = tmp_path / "sparse.xlsx"
    wb.save(path)
    with pytest.raises(TenderGuardError, match="安全上限"):
        read_document(path)


def test_zip_bomb_budget_refused(tmp_path):
    import zipfile

    pytest = __import__("pytest")
    from tenderguard import readers

    path = tmp_path / "bomb.docx"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", "x" * 2_000_000)
    original = readers._MAX_ZIP_UNCOMPRESSED
    readers._MAX_ZIP_UNCOMPRESSED = 1_000_000
    try:
        with pytest.raises(readers.TenderGuardError, match="安全上限"):
            readers.read_document(path)
    finally:
        readers._MAX_ZIP_UNCOMPRESSED = original


def test_docx_sdt_content_not_dropped(tmp_path):
    pytest = __import__("pytest")
    pytest.importorskip("docx")
    import docx
    from docx.oxml.ns import qn
    from lxml import etree

    from tenderguard.readers import read_document

    doc = docx.Document()
    doc.add_paragraph("项目名称：某市道路工程建设项目招标文件正文内容填充。" * 3)
    sdt = etree.SubElement(doc.element.body, qn("w:sdt"))
    content = etree.SubElement(sdt, qn("w:sdtContent"))
    p = etree.SubElement(content, qn("w:p"))
    r = etree.SubElement(p, qn("w:r"))
    t = etree.SubElement(r, qn("w:t"))
    t.text = "投标总价：1200000元"
    path = tmp_path / "sdt.docx"
    doc.save(path)
    assert "投标总价：1200000元" in read_document(path)


def test_docx_blank_row_separates_table_blocks(tmp_path):
    pytest = __import__("pytest")
    pytest.importorskip("docx")
    import docx

    from tenderguard.readers import read_document_with_meta

    doc = docx.Document()
    doc.add_paragraph("某市道路工程投标文件正文内容填充用于文本量。" * 3)
    table = doc.add_table(rows=0, cols=2)
    for row in (
        ("项目编号", "投标总价（元）"),
        ("XM-001", "1000000"),
        ("", ""),
        ("工期（天）", "投标有效期（天）"),
        ("90", "60"),
    ):
        cells = table.add_row().cells
        cells[0].text, cells[1].text = row
    path = tmp_path / "blocks.docx"
    doc.save(path)
    text, meta = read_document_with_meta(path)
    assert meta["ambiguous_tables"] == 0
    assert "投标总价：1000000元" in text
    assert "工期：90天" in text


def test_hardlink_out_refused_and_out_html_same_refused(tmp_path):
    import os

    from tenderguard.cli import main

    src = tmp_path / "bid.md"
    src.write_text("项目名称：某市道路工程\n" * 10, encoding="utf-8")
    link = tmp_path / "report.md"
    os.link(src, link)
    assert main(["check", str(src), "--out", str(link)]) == 2
    assert "项目名称" in src.read_text(encoding="utf-8")
    same = tmp_path / "same.html"
    assert main(["demo", "--html", str(same), "--out", str(same)]) == 2
    assert not same.exists()


def test_html_check_report_has_dates_and_formal(tmp_path):
    from tenderguard.html_report import render_html
    from tenderguard.report import check_text

    text = (
        "投标文件\n项目名称：某市道路工程\n投标截止时间：2027年3月22日09时30分\n"
        "投标人名称：示例科技有限公司\n" + "正文内容填充用于文本量检查。" * 10
    )
    html = render_html(check_text(text, role="bid"))
    assert "关键日期" in html
    assert "2027-03-22 09:30" in html
    assert "形式要件清单" in html


def test_mixed_pdf_header_only_page_is_unchecked():
    from tenderguard.report import check_text

    result = check_text(
        "正文" * 1000,
        parse_meta={"format": "pdf", "pages": 2,
                    "page_characters": [2000, 15]},
    )
    assert result["parse_status"]["blank_pages"] == [2]
    assert result["parse_status"]["mixed_pages"] is True


def test_unsupported_suffix_ansi_stripped(tmp_path):
    pytest = __import__("pytest")
    from tenderguard.readers import TenderGuardError, read_document

    path = tmp_path / "bad.\x1b[8m"
    try:
        path.write_text("hello", encoding="utf-8")
    except OSError:
        pytest.skip("ESC in filename not supported on this platform (Windows)")
    with pytest.raises(TenderGuardError) as exc:
        read_document(path)
    assert "\x1b" not in str(exc.value)
