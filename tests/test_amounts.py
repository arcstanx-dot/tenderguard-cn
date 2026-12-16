import pytest

from tenderguard import cn_amount_to_yuan


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("壹佰零陆万肆仟陆佰元整", 1064600.0),
        ("伍拾捌万元整", 580000.0),
        ("壹万贰仟元伍角叁分", 12000.53),
        ("人民币壹佰壹拾捌万元整", 1180000.0),
        ("贰亿元整", 200000000.0),
        ("拾万元整", 100000.0),
        ("壹佰元整", 100.0),
    ],
)
def test_cn_amount_valid(text, expected):
    assert cn_amount_to_yuan(text) == expected


@pytest.mark.parametrize("text", ["万万", "壹壹万", "拾佰", "", "abc", None, 123])
def test_cn_amount_invalid(text):
    assert cn_amount_to_yuan(text) is None
