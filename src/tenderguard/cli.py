"""Command-line interface.

Exit codes (CI gate):
  0  no finding at or above the --fail-on severity
  1  findings at or above the --fail-on severity (default: high)
  2  usage error, the document could not be read, or parsing was
     incomplete (e.g. a scanned-image PDF) so no verdict is possible
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .readers import SUPPORTED_SUFFIXES, TenderGuardError
from .compare import compare_files, render_compare_markdown
from .html_report import render_html
from .report import check_file, render_markdown
from .text import display

_SEVERITY_RANK = {"notice": 0, "warning": 1, "high": 2}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tenderguard",
        description=(
            "离线标书合规检查：关键信息/日期抽取、废标条款扫描、"
            "全文一致性冲突与占位符检查，每条发现带原文证据行。"
            "本地运行，不上传、不调外部 API、无需 API Key。"
        ),
    )
    parser.add_argument("--version", action="version", version=f"tenderguard-cn {__version__}")
    sub = parser.add_subparsers(dest="command")
    check = sub.add_parser(
        "check",
        help="检查一份招标/投标文件（PDF/DOCX/XLSX/TXT/MD）",
        description="检查一份招标/投标文件，输出 Markdown 报告（默认）或 JSON。",
    )
    check.add_argument("file", help=f"文件路径，支持：{', '.join(SUPPORTED_SUFFIXES)}")
    check.add_argument("--json", action="store_true", help="以 JSON 输出完整结果")
    check.add_argument(
        "--out",
        metavar="PATH",
        help="把报告写入文件（.json 后缀写 JSON，其余写 Markdown）；仍按发现等级返回退出码",
    )
    check.add_argument(
        "--html",
        metavar="PATH",
        help="另写一份单文件 HTML 报告到 PATH（无外部资源，可双击打开）",
    )
    check.add_argument(
        "--fail-on",
        choices=["high", "warning", "never"],
        default="high",
        help="达到该等级即退出码 1（默认 high；never 表示只报告不拦截发现，"
        "但解析不完整仍退出码 2）",
    )
    check.add_argument(
        "--strict",
        action="store_true",
        help="严格模式：覆盖不完整（coverage_status=partial）时退出码 1；"
        "解析不完整仍退出码 2",
    )
    check.add_argument(
        "--role",
        choices=["auto", "tender", "bid", "amendment", "report", "template"],
        default="auto",
        help="文档角色：auto 自动识别（默认）；tender 招标文件 / bid 投标文件 / "
        "amendment 答疑变更 / report 分析报告 / template 模板。"
        "形式要件等投标专属规则仅对 bid 执行",
    )

    compare = sub.add_parser(
        "compare",
        help="招投标对照：招标要求 vs 投标响应逐项核对",
        description="对照招标文件与投标文件：项目名称/编号/标段、限价与总价、"
        "大小写金额、工期、有效期、保证金、关键人员、占位符，"
        "输出覆盖表与双向证据。答疑/变更文件用 --amendment 传入（可重复传入），"
        "无冲突的变更（新截止时间/限价）覆盖原招标要求并在报告中注明；"
        "多份答疑数值冲突时不自动取舍，需人工确认。",
    )
    compare.add_argument("tender", help="招标文件路径")
    compare.add_argument("bid", help="投标文件路径")
    compare.add_argument(
        "--amendment",
        action="append",
        default=[],
        metavar="PATH",
        help="答疑/澄清/变更文件（可重复传入；无冲突变更覆盖原要求，"
        "冲突时不自动取舍、需人工确认）",
    )
    compare.add_argument(
        "--bid-extra",
        action="append",
        default=[],
        metavar="PATH",
        help="附加投标文件（商务标/技术标/报价表等，可重复传入）；"
        "字段补主投标文件的缺项并标注来源文件，不拼接文本",
    )
    compare.add_argument(
        "--section",
        metavar="SECTION",
        help="指定标段（如 第一标段 / 1）：仅当双方都明确该标段且无其他标段"
        "数据混杂时才执行依赖标段的规则，否则跳过并说明",
    )
    compare.add_argument(
        "--strict",
        action="store_true",
        help="严格模式：必要字段未抽到/未检查（coverage_status=partial）"
        "时退出码 1；解析不完整仍退出码 2（优先级最高）",
    )
    compare.add_argument("--json", action="store_true", help="以 JSON 输出完整结果")
    compare.add_argument(
        "--html",
        metavar="PATH",
        help="另写一份单文件 HTML 报告到 PATH（无外部资源，可双击打开）",
    )
    compare.add_argument(
        "--out",
        metavar="PATH",
        help="把报告写入文件（.json 后缀写 JSON，其余写 Markdown）；仍按发现等级返回退出码",
    )
    compare.add_argument(
        "--fail-on",
        choices=["high", "warning", "never"],
        default="high",
        help="达到该等级即退出码 1（默认 high；解析不完整仍退出码 2）",
    )
    return parser


def _exit_code(result: dict, fail_on: str, strict: bool = False) -> int:
    # Incomplete parsing means no trustworthy verdict: never a pass.
    statuses = [result.get("parse_status", {}).get("status")]
    for side in ("tender", "bid"):
        if isinstance(result.get(side), dict):
            statuses.append(result[side].get("parse_status", {}).get("status"))
    for info in result.get("amendments", []) + result.get("bid_extras", []):
        if isinstance(info, dict):
            statuses.append(info.get("parse_status", {}).get("status"))
    if any(status not in (None, "ok") for status in statuses):
        return 2
    if strict and result.get("coverage_status") == "partial":
        return 1
    if fail_on == "never":
        return 0
    threshold = _SEVERITY_RANK[fail_on]
    worst = max(
        (_SEVERITY_RANK.get(f["severity"], 0) for f in result["findings"]),
        default=-1,
    )
    return 1 if worst >= threshold else 0


def _force_utf8_stdio() -> None:
    # Windows consoles default to a legacy code page (e.g. cp1252);
    # Chinese report text would raise UnicodeEncodeError there.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass


def main(argv: list[str] | None = None) -> int:
    _force_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command not in ("check", "compare"):
        parser.print_help()
        return 2

    if args.command == "compare":
        sources = ([Path(args.tender), Path(args.bid)]
                   + [Path(a) for a in args.amendment]
                   + [Path(a) for a in args.bid_extra])
        for target in (args.out, args.html):
            if target and any(
                src.is_file() and Path(target).resolve() == src.resolve()
                for src in sources
            ):
                print("拒绝：输出路径与源文件同路径，会覆盖源文件", file=sys.stderr)
                return 2
        try:
            result = compare_files(args.tender, args.bid, amendments=args.amendment,
                               section=args.section, strict=args.strict,
                               bid_extras=args.bid_extra)
        except TenderGuardError as exc:
            print(f"错误：{exc}", file=sys.stderr)
            return 2
        markdown = render_compare_markdown(result)
    else:
        source = Path(args.file)
        for target in (args.out, args.html):
            if target and source.is_file() and Path(target).resolve() == source.resolve():
                print("拒绝：输出路径与源文件同路径，会覆盖源文件", file=sys.stderr)
                return 2
        try:
            result = check_file(source, role=args.role)
        except TenderGuardError as exc:
            print(f"错误：{exc}", file=sys.stderr)
            return 2
        markdown = render_markdown(result)
    payload = json.dumps(result, ensure_ascii=False, indent=2)

    if args.html:
        html_path = Path(args.html)
        try:
            html_path.parent.mkdir(parents=True, exist_ok=True)
            html_path.write_text(render_html(result), encoding="utf-8")
        except OSError as exc:
            print(f"写出失败：{display(args.html)}（{display(exc)}）", file=sys.stderr)
            return 2
        print(f"HTML 报告已写入 {display(args.html)}")
    if args.out:
        out_path = Path(args.out)
        content = payload if out_path.suffix.lower() == ".json" else markdown
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(content + "\n", encoding="utf-8")
        except OSError as exc:
            print(f"写出失败：{display(args.out)}（{display(exc)}）", file=sys.stderr)
            return 2
        summary = result["summary"]
        print(
            f"报告已写入 {display(args.out)}"
            f"（高危 {summary['high']}，提醒 {summary['warning']}，"
            f"废标条款 {summary['rejection_clauses']} 条）"
        )
    elif args.json:
        print(payload)
    elif args.html:
        summary = result["summary"]
        print(
            f"高危 {summary['high']}，提醒 {summary['warning']}，"
            f"废标条款 {summary['rejection_clauses']} 条"
        )
    else:
        print(markdown)
    return _exit_code(result, args.fail_on, strict=args.strict)


if __name__ == "__main__":
    sys.exit(main())
