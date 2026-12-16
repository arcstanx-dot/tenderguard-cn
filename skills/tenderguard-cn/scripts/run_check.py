#!/usr/bin/env python3
"""TenderGuard-CN Agent Skill 薄封装：一条命令跑 check/compare，出 JSON 摘要。

用法：
    python run_check.py check <文件> [--role bid] [--fail-on high|warning|never]
    python run_check.py compare <招标文件> <投标文件> [--amendment 答疑文件]...

输出 JSON 摘要（summary + findings 要点；compare 另含 coverage）。
退出码与 tenderguard CLI 一致：0 无拦截发现 / 1 有拦截发现 /
2 未安装、用法错误、文件读不了或解析不完整（绝不假通过）。
零额外依赖；文件只在本机处理。
"""

from __future__ import annotations

import argparse
import json
import sys

INSTALL_HINT = (
    "tenderguard 未安装。请从 PyPI 安装（Python 3.10+）：\n"
    "  pip install tenderguard-cn\n"
    "  pip install 'tenderguard-cn[all]'   # 含 PDF/DOCX/XLSX 可选依赖\n"
    "连不上 PyPI 时可从源码安装："
    "git clone https://github.com/arcstanx-dot/tenderguard-cn.git"
    " 后在目录内 pip install '.[all]'。\n"
    "装完用 `tenderguard --version` 确认可用。"
)

_SEVERITY_RANK = {"notice": 0, "warning": 1, "high": 2}


def _load_engine():
    try:
        import tenderguard
    except ImportError:
        print(INSTALL_HINT, file=sys.stderr)
        raise SystemExit(2) from None
    return tenderguard


def _exit_code(result: dict, fail_on: str, strict: bool = False) -> int:
    statuses = [result.get("parse_status", {}).get("status")]
    for side in ("tender", "bid"):
        if isinstance(result.get(side), dict):
            statuses.append(result[side].get("parse_status", {}).get("status"))
    for info in result.get("amendments", []):
        if isinstance(info, dict):
            statuses.append(info.get("parse_status", {}).get("status"))
    if "partial" in statuses or "failed" in statuses:
        return 2
    if strict and result.get("coverage_status") == "partial":
        return 1
    if fail_on == "never":
        return 0
    threshold = _SEVERITY_RANK[fail_on]
    worst = max(
        (_SEVERITY_RANK.get(f.get("severity"), 0) for f in result.get("findings", [])),
        default=-1,
    )
    return 1 if worst >= threshold else 0


def _summarise(result: dict, mode: str) -> dict:
    summary = {
        "tool": "tenderguard-cn",
        "mode": mode,
        "summary": result.get("summary", {}),
        "coverage_status": result.get("coverage_status"),
        "required_items": result.get("required_items", []),
        "findings": [
            {
                "severity": f.get("severity"),
                "title": f.get("title"),
                **({"detail": f["detail"]} if f.get("detail") else {}),
                **({"tender_evidence": f["tender"]} if f.get("tender") else {}),
                **({"bid_evidence": f["bid"]} if f.get("bid") else {}),
                "occurrences": f.get("occurrences", []),
                **({"suggestion": f["suggestion"]} if f.get("suggestion") else {}),
            }
            for f in result.get("findings", [])
        ],
    }
    if mode == "check":
        summary["role"] = result.get("role")
        summary["parse_status"] = result.get("parse_status")
        summary["skipped_rules"] = result.get("skipped_rules", [])
        summary["rejection_clauses"] = len(result.get("rejection_clauses", []))
    else:
        summary["coverage"] = result.get("coverage", [])
        summary["overrides"] = result.get("overrides", [])
        summary["warnings"] = result.get("warnings", [])
    return summary


def _force_utf8_stdio() -> None:
    # Windows consoles default to a legacy code page (e.g. cp1252);
    # Chinese JSON output would raise UnicodeEncodeError there.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass


def main(argv: list[str] | None = None) -> int:
    _force_utf8_stdio()
    parser = argparse.ArgumentParser(
        description="TenderGuard-CN 薄封装：check/compare 并输出 JSON 摘要"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="检查一份招标/投标文件")
    p_check.add_argument("file", help="文件路径（.txt/.md/.csv/.pdf/.docx/.xlsx）")
    p_check.add_argument(
        "--role",
        default="auto",
        choices=["auto", "tender", "bid", "amendment", "report", "template"],
        help="文档角色（默认 auto 自动识别）",
    )
    p_check.add_argument(
        "--fail-on", default="high", choices=["high", "warning", "never"]
    )
    p_check.add_argument("--strict", action="store_true",
                         help="覆盖不完整时退出码 1")

    p_compare = sub.add_parser("compare", help="招投标对照")
    p_compare.add_argument("tender", help="招标文件路径")
    p_compare.add_argument("bid", help="投标文件路径")
    p_compare.add_argument(
        "--amendment", action="append", default=[], metavar="PATH",
        help="答疑/澄清/变更文件（可重复）",
    )
    p_compare.add_argument(
        "--fail-on", default="high", choices=["high", "warning", "never"]
    )
    p_compare.add_argument("--section", metavar="SECTION",
                           help="指定标段（双方都明确该标段时才执行依赖规则）")
    p_compare.add_argument("--strict", action="store_true",
                           help="必要字段未抽到/未检查时退出码 1")

    args = parser.parse_args(argv)
    engine = _load_engine()
    try:
        if args.command == "check":
            result = engine.check_file(args.file, role=args.role)
        else:
            # Direct API call with separate arguments: no shell is
            # involved, so paths cannot inject commands, and source
            # files are only read, never modified.
            result = engine.compare_files(
                args.tender, args.bid, amendments=args.amendment,
                section=args.section, strict=args.strict,
            )
    except engine.TenderGuardError as exc:
        print(f"检查失败（未检查完整，不等于通过）：{exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"文件读取失败（未检查完整，不等于通过）：{exc}", file=sys.stderr)
        return 2

    print(json.dumps(_summarise(result, args.command), ensure_ascii=False, indent=2))
    return _exit_code(result, args.fail_on, strict=args.strict)


if __name__ == "__main__":
    raise SystemExit(main())
