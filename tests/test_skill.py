"""Agent Skill 入口测试：SKILL.md 格式、命令参数与真实 CLI 一致、封装脚本可跑。"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from tenderguard.cli import build_parser

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "tenderguard-cn"
SKILL_MD = SKILL_DIR / "SKILL.md"
RUN_CHECK = SKILL_DIR / "scripts" / "run_check.py"


def _frontmatter() -> dict:
    text = SKILL_MD.read_text(encoding="utf-8")
    assert text.startswith("---\n"), "SKILL.md 必须以 YAML frontmatter 开头"
    block = text.split("---\n", 2)[1]
    fields = {}
    for line in block.splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            fields[key.strip()] = value.strip()
    return fields


def _cli_flags() -> set[str]:
    flags: set[str] = set()
    parser = build_parser()
    stack = [parser]
    while stack:
        current = stack.pop()
        for action in current._actions:  # noqa: SLF001 - 测试内省 argparse
            flags.update(action.option_strings)
            choices = getattr(action, "choices", None)
            if isinstance(choices, dict):
                stack.extend(choices.values())
    return flags


def test_skill_md_exists_with_valid_frontmatter():
    assert SKILL_MD.is_file()
    fields = _frontmatter()
    assert fields.get("name") == "tenderguard-cn"
    description = fields.get("description", "")
    assert len(description) >= 20
    # description 必须写清触发场景
    for keyword in ("审标", "废标", "对照"):
        assert keyword in description


def test_skill_md_commands_match_real_cli():
    text = SKILL_MD.read_text(encoding="utf-8")
    mentioned = set(re.findall(r"--[a-z][a-z-]*", text))
    real = _cli_flags()
    assert mentioned, "SKILL.md 应包含真实 CLI 命令示例"
    assert mentioned <= real, f"SKILL.md 写了 CLI 不存在的参数：{mentioned - real}"
    # 核心命令与参数必须出现
    for token in ("tenderguard check", "tenderguard compare",
                  "--json", "--role", "--amendment", "--fail-on"):
        assert token in text


def test_skill_md_red_lines_present():
    text = SKILL_MD.read_text(encoding="utf-8")
    for phrase in ("未检出 ≠ 缺失", "不替代专业审标", "只本地处理",
                   "退出码 `2`", "不编造"):
        assert phrase in text


def test_run_check_check_sample_outputs_json():
    proc = subprocess.run(
        [sys.executable, str(RUN_CHECK), "check",
         str(ROOT / "examples" / "sample_bid.md")],
        capture_output=True, text=True, encoding="utf-8", timeout=60,
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
    )
    assert proc.returncode == 1  # 样例含占位符高危
    payload = json.loads(proc.stdout)
    assert payload["mode"] == "check"
    assert payload["summary"]["high"] >= 1
    assert payload["findings"]


def test_run_check_compare_sample_outputs_json():
    proc = subprocess.run(
        [sys.executable, str(RUN_CHECK), "compare",
         str(ROOT / "examples" / "sample_tender.md"),
         str(ROOT / "examples" / "sample_bid.md")],
        capture_output=True, text=True, encoding="utf-8", timeout=60,
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
    )
    assert proc.returncode == 1  # 样例对照含高危
    payload = json.loads(proc.stdout)
    assert payload["mode"] == "compare"
    assert payload["summary"]["high"] == 4  # section guard skips dependent rules
    assert payload["coverage"]
    # 双向证据在摘要里
    first = payload["findings"][0]
    assert first["tender_evidence"]["line"] > 0
    assert first["bid_evidence"]["line"] > 0


def test_run_check_missing_file_exit_2():
    proc = subprocess.run(
        [sys.executable, str(RUN_CHECK), "check",
         str(ROOT / "examples" / "does-not-exist.md")],
        capture_output=True, text=True, encoding="utf-8", timeout=60,
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
    )
    assert proc.returncode == 2
    assert "未检查完整" in proc.stderr
