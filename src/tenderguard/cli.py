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
import os
import sys
from pathlib import Path

from . import __version__
from .readers import SUPPORTED_SUFFIXES, TenderGuardError
from .compare import compare_files, compare_texts, render_compare_markdown
from .csv_report import render_findings_csv
from .html_report import render_html
from .report import check_file, render_markdown
from .text import display

_SEVERITY_RANK = {"notice": 0, "warning": 1, "high": 2}



def _add_csv_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--csv",
        metavar="PATH",
        help="另写一份 CSV 问题清单到 PATH（一行一条发现，可用 Excel 打开分工整改；"
        "含证据原文，请按原文件同等保管）",
    )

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

    _add_csv_argument(check)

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

    _add_csv_argument(compare)

    demo = sub.add_parser(
        "demo",
        help="用内置虚构样例演示招投标对照（pip 安装后无需克隆仓库）",
        description="运行内置虚构招标/投标样例的对照检查，样例故意埋了"
        "超限价、大小写不一致、工期超期等问题。演示不读取任何文件，"
        "退出码恒为 0（写出失败为 2）。",
    )
    demo.add_argument("--json", action="store_true", help="以 JSON 输出完整结果")
    demo.add_argument(
        "--html",
        metavar="PATH",
        help="另写一份单文件 HTML 报告到 PATH（无外部资源，可双击打开）",
    )
    demo.add_argument(
        "--out",
        metavar="PATH",
        help="把报告写入文件（.json 后缀写 JSON，其余写 Markdown）",
    )
    _add_csv_argument(demo)
    return parser


_DEMO_TENDER = """# 虚构示例项目招标文件（演示样例，非真实项目）
项目名称：虚构市图书馆信息化建设项目
项目编号：DEMO-2027-001
标段：第一标段
最高限价：120万元
投标保证金：20000元
工期：180天
投标有效期：90天
投标截止时间：2027年3月22日09时30分
开标时间：2027年3月22日09时30分
投标人资格要求：具有独立法人资格，持有有效的营业执照。
项目经理资格要求：具有信息系统项目管理师证书。
总监理工程师资格要求：具有注册监理工程师证书。
投标报价超过最高限价的，按废标处理。
"""

_DEMO_BID = """# 虚构示例项目投标文件（演示样例，非真实项目）
项目名称：虚构市图书馆信息化建设项目
项目编号：DEMO-2027-001
标段：第1标段
投标人名称：虚构科技有限公司
项目经理：张三
总监理工程师：王五
投标总价：1250000元
大写：人民币壹佰贰拾万元整
工期：200天
投标有效期：90天
投标保证金：20000元，以银行保函形式提交
联系人电话：【待填】
"""


def run_demo() -> dict:
    """Built-in fictional tender/bid pair with seeded problems."""
    return compare_texts(
        _DEMO_TENDER, _DEMO_BID,
        tender_source="demo_tender.md（内置虚构样例）",
        bid_source="demo_bid.md（内置虚构样例）",
    )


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


def _same_file(a: str | Path, b: str | Path) -> bool:
    """Same target path, or same underlying file via hard links."""
    pa, pb = Path(a), Path(b)
    try:
        if pa.resolve() == pb.resolve():
            return True
    except OSError:
        pass
    try:
        return pa.is_file() and pb.is_file() and os.path.samefile(pa, pb)
    except OSError:
        return False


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
    if args.command not in ("check", "compare", "demo"):
        parser.print_help()
        return 2

    if args.command == "demo":
        result = run_demo()
        markdown = (
            "# TenderGuard-CN 演示（内置虚构样例，非真实项目）\n\n"
            "样例故意埋了超限价、大小写金额不一致、工期超期与占位符，"
            "以下为对照报告。演示退出码恒为 0。\n\n"
            + render_compare_markdown(result)
        )
    elif args.command == "compare":
        sources = ([Path(args.tender), Path(args.bid)]
                   + [Path(a) for a in args.amendment]
                   + [Path(a) for a in args.bid_extra])
        for target in (args.out, args.html, args.csv):
            if target and any(_same_file(target, src) for src in sources):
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
        for target in (args.out, args.html, args.csv):
            if target and _same_file(target, source):
                print("拒绝：输出路径与源文件同路径，会覆盖源文件", file=sys.stderr)
                return 2
        try:
            result = check_file(source, role=args.role)
        except TenderGuardError as exc:
            print(f"错误：{exc}", file=sys.stderr)
            return 2
        markdown = render_markdown(result)
    targets = [("--out", args.out), ("--html", args.html), ("--csv", args.csv)]
    for i, (name_a, path_a) in enumerate(targets):
        for name_b, path_b in targets[i + 1:]:
            if path_a and path_b and _same_file(path_a, path_b):
                print(f"拒绝：{name_a} 与 {name_b} 指向同一文件，后写会覆盖先写",
                      file=sys.stderr)
                return 2
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    # With --json, stdout must stay pure JSON for scripts/CI: every
    # human notice (HTML/out written, summaries) goes to stderr.
    notice = sys.stderr if args.json else sys.stdout

    if args.html:
        html_path = Path(args.html)
        try:
            html_path.parent.mkdir(parents=True, exist_ok=True)
            html_path.write_text(render_html(result), encoding="utf-8")
        except OSError as exc:
            print(f"写出失败：{display(args.html)}（{display(exc)}）", file=sys.stderr)
            return 2
        print(f"HTML 报告已写入 {display(args.html)}", file=notice)
    if args.csv:
        csv_path = Path(args.csv)
        try:
            csv_path.parent.mkdir(parents=True, exist_ok=True)
            # utf-8-sig: Excel otherwise mojibakes Chinese checklists.
            csv_path.write_text(render_findings_csv(result), encoding="utf-8-sig")
        except OSError as exc:
            print(f"写出失败：{display(args.csv)}（{display(exc)}）", file=sys.stderr)
            return 2
        print(f"CSV 问题清单已写入 {display(args.csv)}"
              f"（{len(result['findings'])} 条发现）", file=notice)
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
            f"废标条款 {summary['rejection_clauses']} 条）",
            file=notice,
        )
    if args.json:
        print(payload)
    elif not args.out:
        if args.html or args.csv:
            summary = result["summary"]
            print(
                f"高危 {summary['high']}，提醒 {summary['warning']}，"
                f"废标条款 {summary['rejection_clauses']} 条"
            )
        else:
            print(markdown)
    if args.command == "demo":
        return 0
    return _exit_code(result, args.fail_on, strict=args.strict)


if __name__ == "__main__":
    sys.exit(main())
