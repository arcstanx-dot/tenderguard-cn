"""Role detection, rule applicability, parse completeness, exit codes."""

import json

from tenderguard import check_text, detect_role
from tenderguard.cli import main

TENDER = """# 示例项目招标文件

## 第一章 招标公告
项目名称：示例市图书馆信息化建设项目
最高限价：120万元
投标截止时间：2027年3月22日09时30分

## 第二章 投标人须知
投标人资格要求：具有独立法人资格。
评标办法：综合评分法。
投标报价超过最高限价的，按废标处理。
"""

TENDER_2 = """示例市道路养护项目采购文件

采购公告
供应商须知：响应文件递交截止时间见前附表。
评审办法：最低评标价法。
供应商资格要求：持有有效营业执照。
"""

BID = """# 示例项目投标文件

## 投标函
我方承诺按合同约定完成本项目。
投标人名称：示例科技有限公司
投标总价：1180000元
大写：人民币壹佰壹拾捌万元整
工期：180天

## 开标一览表
投标总价：1180000元
"""

BID_2 = """示例项目响应文件

响应函：我方已认真阅读采购文件。
开标一览表附后，投标人（盖章）处已用印。
法定代表人或其委托代理人到场参加开标。
技术偏离表与商务偏离表附后。
"""

AMENDMENT = """# 示例项目答疑文件

关于投标人提问，现澄清如下：
问题一：工期如何计算？
答复：自开工令之日起算。
其余内容不变。
"""

AMENDMENT_2 = """示例项目更正公告

现更正如下：投标截止时间延期至2027年3月29日09时30分。
原招标文件其他内容不变。
"""

REPORT = """# 示例项目招标分析报告

## 风险提示
废标风险清单：保证金、密封、签字三处需重点核对。
## 结论与建议
审查结论：可以投标，但须复核报价。
"""

REPORT_2 = """示例项目标书检查报告

检查结论：发现两处金额不一致。
风险分析：大小写金额不一致可能导致否决投标。
"""

TEMPLATE = """# 投标文件模板

填写说明：括号内为填写提示，成稿后删除。
投标人名称：【填写】
联系人：【待填】
报价：XXX元
"""

TEMPLATE_2 = """响应文件范本

填表说明：按格式范例填写。
项目名称：【名称】
日期：____年__月__日
"""

UNKNOWN = """今天天气不错，我们去公园散步。
顺便买了一些水果和蔬菜，晚上做饭吃。
"""

UNKNOWN_2 = """会议纪要
参会人员讨论了下季度的预算安排和人员分工，
决定下周再开一次会确认细节。
"""


def test_detect_tender():
    assert detect_role(TENDER)["role"] == "tender"
    assert detect_role(TENDER_2)["role"] == "tender"


def test_detect_bid():
    assert detect_role(BID)["role"] == "bid"
    assert detect_role(BID_2)["role"] == "bid"


def test_detect_amendment():
    assert detect_role(AMENDMENT)["role"] == "amendment"
    assert detect_role(AMENDMENT_2)["role"] == "amendment"


def test_detect_report():
    assert detect_role(REPORT)["role"] == "report"
    assert detect_role(REPORT_2)["role"] == "report"


def test_detect_template():
    assert detect_role(TEMPLATE)["role"] == "template"
    assert detect_role(TEMPLATE_2)["role"] == "template"


def test_detect_unknown_low_confidence():
    for text in (UNKNOWN, UNKNOWN_2):
        info = detect_role(text)
        assert info["role"] == "unknown"
        assert info["confidence"] == "low"


def test_formal_checklist_skipped_for_tender():
    result = check_text(TENDER)
    assert result["role"]["role"] == "tender"
    assert result["formal_checklist"] == []
    assert result["summary"]["skipped"] == 1
    assert result["summary"]["not_applicable"] == 1
    assert result["skipped_rules"][0]["rule"] == "formal_checklist"
    assert not any(
        f["category"] == "formal_requirement" for f in result["findings"]
    )


def test_formal_checklist_runs_for_bid():
    result = check_text(BID)
    assert result["role"]["role"] == "bid"
    assert result["formal_checklist"]
    assert result["summary"]["skipped"] == 0
    missing = {
        f["values"][0]
        for f in result["findings"]
        if f["category"] == "formal_requirement"
    }
    assert missing == {"签字", "盖章", "密封", "偏离表"}
    assert all("未检出≠缺失" in f["title"] for f in result["findings"])


def test_template_placeholders_not_high():
    result = check_text(TEMPLATE)
    assert result["role"]["role"] == "template"
    placeholder = [f for f in result["findings"] if f["category"] == "placeholder"]
    assert placeholder
    assert all(f["severity"] == "notice" for f in placeholder)
    assert result["summary"]["placeholders"] == 0


def test_template_section_placeholders_not_high():
    text = TENDER + """
## 第六章 投标文件格式
投标人名称：【填写】
联系人：【待填】
## 第七章 合同条款
甲方：【名称】
"""
    result = check_text(text)
    assert result["summary"]["high"] == 0
    notices = [
        f
        for f in result["findings"]
        if f["category"] == "placeholder" and f["severity"] == "notice"
    ]
    assert notices and len(notices[0]["occurrences"]) == 3


def test_report_conflicts_downgraded():
    text = REPORT + "\n工期：180天\n工期：150天\n"
    result = check_text(text)
    assert result["role"]["role"] == "report"
    assert result["summary"]["high"] == 0
    assert any(
        f["category"] == "consistency" and f["severity"] == "warning"
        for f in result["findings"]
    )


def test_manual_role_override():
    result = check_text(TENDER, role="bid")
    assert result["role"]["role"] == "bid"
    assert result["role"]["source"] == "manual"
    assert result["formal_checklist"]


def test_scanned_like_text_not_passed(tmp_path, capsys):
    path = tmp_path / "scan.md"
    path.write_text("第1页\n第2页\n", encoding="utf-8")
    assert main(["check", str(path), "--json"]) == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["parse_status"]["status"] == "partial"
    assert "未检查完整" in payload["parse_status"]["message"]


def test_pdf_low_chars_per_page_partial():
    result = check_text(
        "页眉 页脚 " * 30,
        parse_meta={"format": "pdf", "pages": 40},
    )
    assert result["parse_status"]["status"] == "partial"
    assert result["parse_status"]["pages"] == 40


def test_cli_role_flag(tmp_path, capsys):
    path = tmp_path / "tender.md"
    path.write_text(TENDER, encoding="utf-8")
    assert main(["check", str(path), "--json", "--role", "bid"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["role"]["role"] == "bid"
    assert payload["formal_checklist"]


def test_cli_exit_codes_unchanged(tmp_path):
    dirty = tmp_path / "dirty.md"
    dirty.write_text(
        "项目名称：示例市图书馆信息化建设项目\n"
        "投标截止时间：2027年3月22日09时30分\n"
        "工期：180天\n工期：150天\n联系人：【待填】\n"
        "补充说明：本文件为合成测试文本，用于验证退出码语义保持不变。\n",
        encoding="utf-8",
    )
    assert main(["check", str(dirty)]) == 1
    assert main(["check", str(dirty), "--fail-on", "never"]) == 0
    assert main(["check", str(tmp_path / "nope.md")]) == 2
