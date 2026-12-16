import json

from tenderguard.cli import main

CLEAN = """项目名称：示例市图书馆信息化建设项目
投标截止时间：2027年3月22日09时30分
开标时间：2027年3月22日09时30分
投标总价：1180000元
大写：人民币壹佰壹拾捌万元整
投标文件应签字、盖章并密封，附技术偏离表。
"""

DIRTY = CLEAN + "工期：180天\n工期：150天\n联系人：【待填】\n"


def write(tmp_path, name, content):
    path = tmp_path / name
    path.write_text(content, encoding="utf-8")
    return path


def test_clean_file_exit_zero(tmp_path, capsys):
    path = write(tmp_path, "clean.md", CLEAN)
    assert main(["check", str(path)]) == 0
    assert "检查报告" in capsys.readouterr().out


def test_high_findings_exit_one(tmp_path):
    path = write(tmp_path, "dirty.md", DIRTY)
    assert main(["check", str(path)]) == 1


def test_fail_on_never_exit_zero(tmp_path):
    path = write(tmp_path, "dirty.md", DIRTY)
    assert main(["check", str(path), "--fail-on", "never"]) == 0


def test_json_output(tmp_path, capsys):
    path = write(tmp_path, "dirty.md", DIRTY)
    assert main(["check", str(path), "--json"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["tool"] == "tenderguard-cn"
    assert payload["summary"]["high"] >= 2
    assert payload["dates"]["submission"]["datetime"] == "2027-03-22 09:30"


def test_out_writes_report(tmp_path):
    path = write(tmp_path, "dirty.md", DIRTY)
    out = tmp_path / "report.md"
    assert main(["check", str(path), "--out", str(out)]) == 1
    assert "工期" in out.read_text(encoding="utf-8")


def test_missing_file_exit_two(tmp_path):
    assert main(["check", str(tmp_path / "nope.md")]) == 2


def test_unsupported_suffix_exit_two(tmp_path):
    path = write(tmp_path, "file.exe", "hello")
    assert main(["check", str(path)]) == 2


def test_out_same_as_source_refused(tmp_path):
    path = write(tmp_path, "dirty.md", DIRTY)
    assert main(["check", str(path), "--out", str(path)]) == 2
