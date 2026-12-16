"""v0.4.1: DOCX merged-cell column alignment regression."""

import pytest


def test_docx_merged_first_two_data_cells_keep_columns(tmp_path):
    pytest.importorskip("docx")
    from docx import Document

    from tenderguard import read_document
    from tenderguard.compare import extract_bid

    doc = Document()
    grid = doc.add_table(rows=2, cols=3)
    for j, value in enumerate(["项目编号", "投标总价（元）", "工期（天）"]):
        grid.cell(0, j).text = value
    merged = grid.cell(1, 0).merge(grid.cell(1, 1))
    merged.text = "330,000"
    grid.cell(1, 2).text = "100"
    path = tmp_path / "bid.docx"
    doc.save(path)

    text = read_document(path)
    fields = extract_bid("投标文件\n" + text)
    assert (fields.get("total_price") or {}).get("value") == 330000
    assert (fields.get("duration") or {}).get("value") == 100
