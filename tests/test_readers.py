import pytest

from tenderguard import TenderGuardError, read_document
from tenderguard.readers import _missing


def test_read_utf8_and_gbk(tmp_path):
    utf8 = tmp_path / "a.txt"
    utf8.write_text("投标截止时间：2027年3月22日", encoding="utf-8")
    assert "投标截止时间" in read_document(utf8)

    gbk = tmp_path / "b.txt"
    gbk.write_bytes("投标截止时间：2027年3月22日".encode("gbk"))
    assert "投标截止时间" in read_document(gbk)


def test_binary_with_text_suffix_rejected(tmp_path):
    path = tmp_path / "fake.txt"
    path.write_bytes(b"%PDF-1.7 binary")
    with pytest.raises(TenderGuardError):
        read_document(path)


def test_empty_file_rejected(tmp_path):
    path = tmp_path / "empty.md"
    path.write_text("   \n", encoding="utf-8")
    with pytest.raises(TenderGuardError):
        read_document(path)


def test_missing_dependency_hint_is_actionable():
    err = _missing("pdf", "pypdf")
    assert "pip install 'tenderguard-cn[pdf]'" in str(err)
    assert "尚未发布到 PyPI" not in str(err)
