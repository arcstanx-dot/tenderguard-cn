<div align="center">

<picture>
<source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
<img src="https://raw.githubusercontent.com/arcstanx-dot/tenderguard-cn/main/assets/logo.svg" width="80" alt="TenderGuard-CN logo">
</picture>

# TenderGuard-CN

[English](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/README.md) | **简体中文**

**本地检查招投标文件，让每一项风险发现有据可查。**

[![CI](https://github.com/arcstanx-dot/tenderguard-cn/actions/workflows/ci.yml/badge.svg)](https://github.com/arcstanx-dot/tenderguard-cn/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/tenderguard-cn.svg)](https://pypi.org/project/tenderguard-cn/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-142D46.svg)](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/pyproject.toml)
[![License: MIT](https://img.shields.io/badge/License-MIT-0D9488.svg)](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/LICENSE)

<img src="https://raw.githubusercontent.com/arcstanx-dot/tenderguard-cn/main/assets/demo.png" width="920" alt="TenderGuard-CN 对自带样例对做招投标对照：覆盖表与高危发现带双向证据，退出码 1">

</div>

*上图为自带虚构样例的对照输出。*

## 这是什么

TenderGuard-CN 是一个在本地运行的招投标文件检查工具。

主要检查那些容易因为复制粘贴、反复修改而出现的问题，例如项目编号前后不一致、投标金额大小写冲突、工期不符合明确要求、拟派人员信息矛盾，以及没有替换干净的模板占位符。

目前支持 PDF、Word、Excel、TXT 和 Markdown，也可以将招标文件与投标文件放在一起检查。每条发现都会尽可能给出原文证据和位置，方便人工核对。检查过程不需要联网，不需要 API Key。

项目目前还处于早期阶段。扫描件暂不支持 OCR，复杂表格和多标段文件仍有局限。没有报出问题，不代表标书没有问题。具体能查什么，请看[规则文档](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/docs/rules.md)。

## 生态项目

TenderGuard-CN 是同一作者维护的一套开源工具的核心引擎：

| 项目 | 用途 |
| --- | --- |
| [TenderGuard-CN](https://github.com/arcstanx-dot/tenderguard-cn) | 招投标文件离线一致性检查（本仓库） |
| [TenderGuard-MCP](https://github.com/arcstanx-dot/tenderguard-mcp) | MCP Server + Agent Skill，AI 辅助检查与答疑复查 |
| [TenderGuard Desktop](https://github.com/arcstanx-dot/tenderguard-desktop) | 离线桌面 GUI |
| [TenderGuard Action](https://github.com/arcstanx-dot/tenderguard-action) | GitHub Action CI 检查 |
| [白嫖雷达 FreebieRadar](https://github.com/arcstanx-dot/freebie-radar) | 免费权益发现、核验与本地管理 |

## 快速开始

需要 Python 3.10+，核心文本检查零依赖。从 PyPI 安装：
没用过 Python 的 Windows 用户请看
[Windows 快速上手（小白版）](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/docs/windows-quickstart.md)。

```bash
pip install tenderguard-cn
tenderguard demo
```

`demo` 直接跑内置虚构招标/投标样例（故意埋了超限价、大小写不一致、
工期超期、占位符），不用克隆仓库、不用真实文件。更完整的样例
文件在仓库里：

```bash
git clone https://github.com/arcstanx-dot/tenderguard-cn.git
cd tenderguard-cn
tenderguard check examples/sample_tender.md
echo $? # 1 — 样例故意埋入了不一致
tenderguard compare examples/sample_tender.md examples/sample_bid.md
```

自带样例是虚构招标文件，埋了 5 处高危问题，逐条报出并附证据行，退出码 `1`（完整报告见 [examples/sample_report.md](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/examples/sample_report.md)）。

PDF / DOCX / XLSX 解析是可选依赖，按需安装：

```bash
pip install 'tenderguard-cn[pdf]' # pypdf（BSD 许可）
pip install 'tenderguard-cn[docx]' # python-docx（含表格抽取）
pip install 'tenderguard-cn[xlsx]' # openpyxl
pip install 'tenderguard-cn[all]' # 一次装齐
```

> [!NOTE]
> PyMuPDF 是可选的 `tenderguard-cn[pdf-mupdf]` extra，仅在没有 pypdf 时使用。它是 AGPL/商业双许可，因此不作默认依赖；商用前请核对许可条款。

缺可选依赖时工具会给出确切的 `pip install` 命令，不会抛导入堆栈。

从源码安装（开发用，或连不上 PyPI 时）：

```bash
git clone https://github.com/arcstanx-dot/tenderguard-cn.git
cd tenderguard-cn
pip install .
pip install '.[all]' # PDF / DOCX / XLSX 支持
```

然后检查你自己的文件：

```bash
tenderguard check path/to/your-bid.docx --out report.md
```

## 检查什么

- 项目名称、项目编号、标段、拟派人员信息前后不一致。
- 报价冲突、金额大小写不一致、截止时间与投标有效期矛盾。
- 模板占位符残留，以及文本可支持的形式要件检查。
- 招标要求与投标响应之间可核对的不一致，双向证据。

已实现规则与局限见[规则文档](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/docs/rules.md)。本地运行、无需 API Key；`--strict` 可让覆盖不完整在自动化流程中失败（退出码 `1`）。

## 支持格式

| 格式 | 依赖 | 说明 |
| --- | --- | --- |
| `.txt` `.md` `.markdown` `.csv` | 无 | UTF-8 / GBK 自动识别 |
| `.pdf` | `tenderguard-cn[pdf]`（pypdf） | 需要文本层；扫描/空白页逐页列出页码，覆盖标 partial |
| `.docx` | `tenderguard-cn[docx]`（python-docx） | 段落与表格按文档原生顺序抽取 |
| `.xlsx` | `tenderguard-cn[xlsx]`（openpyxl） | 逐表抽取单元格文本 |

证据行号指抽取后文本的行号（一段落/一表格行/一电子表格行对应一行），不是 PDF 页码；凭证据原文可在原文件中定位。

## 检查能力

五类检查，全部确定性模式匹配；完整规则清单（触发条件、风险级、示例、误报边界）见 [docs/rules.md](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/docs/rules.md)。

- **废标风险条款**：废标/否决投标/投标无效/不予受理/取消投标资格等条款逐条列出带证据，递交前逐条核对（“关注”级，招标文件列自己的规则不是缺陷）。
- **全文一致性**：同标签多值即报冲突——项目/投标人名称、投标总价、大写金额及大小写互校、费率、工期、截止/开标时间、关键人员。“见投标人须知前附表”类指向句不是值；限价/保证金不会被当总价。
- **完整性与占位符**：、`XXX`、`××`、`____`、`TBD` 等残留为高危（模板文档及投标文件格式/合同条款等引用区域内为“关注”级，那里本来就该留空待填）。关键信息与四个关键日期带证据抽取，缺失如实报缺失、绝不编造；无具体时刻标 `time_status: not_specified`，不猜 17:00。
- **形式要件**：12 项清单（签字/盖章/密封/偏离表等）仅查投标文件，措辞“未检出≠缺失，需人工核查”，签章可能在图片或实物上。
- **文档角色**：招标/投标/答疑/分析报告/模板/未知，按标题与章节特征识别；投标专属规则只对投标文件执行，未执行规则明确列出、不计通过，可用 `--role` 指定。扫描件报“未检查完整”退出码 `2`；文字页+扫描页混合文档列出未查页码、覆盖 partial，绝不假通过。

### 招投标对照

`tenderguard compare tender.pdf bid.docx` 逐项对照结构化要求与响应（项目名/编号/标段、限价 vs 总价、大小写金额、工期、有效期、保证金、关键人员、占位符），报告以**覆盖表**开头：招标值、投标值、状态（一致/不一致/未抽到/未检查）与双向证据行号。未抽到/未检查绝不显示为通过，每条发现带具体整改建议。

多文件投标（商务标/技术标/报价表分文件）用 `--bid-extra` 传入（可重复传入）：字段逐文件抽取、补主投标文件缺项并标注来源文件，不拼接文本；同一同语义字段（总价/工期/编号/投标人/保证金/有效期/人员等）在不同分文件取值不同会报 TG-C007，相关覆盖项改未检查、覆盖 partial；异标段附加文件排除不合并（TG-G006），不跨标段拼接。采购预算不等于最高限价：仅有预算时不报超限价，超预算单独报 TG-A007 且限价项未检查。DOCX/XLSX 横向表按表头列映射（单数据行），表头不作字段值，多数据行歧义不自动抽取并报 partial。答疑/变更文件用 `--amendment` 传入（可重复传入）：先判适用标段，异标段答疑不覆盖本标段（TG-G005），范围不明不自动覆盖；无冲突的新截止时间/限价覆盖原要求并在报告注明；多份答疑限价冲突时限价覆盖项为未检查（TG-G003）、不自动取舍、需人工确认；工期/保证金/有效期/人员/资质等未支持字段的变更会标记并降级相关高危。**多标段护栏**：标段冲突或无法隔离时，依赖标段的规则跳过标未检查，绝不跨标段比较；`--section` 仅在双方都明确同一标段时解锁。报告带 `coverage_status`，`--strict` 时 partial 退出码 `1`。示例见 [examples/sample_compare_report.md](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/examples/sample_compare_report.md)。

## 命令行用法

```bash
tenderguard check tender.pdf # Markdown 报告
tenderguard check bid.docx --out report.md # 写文件
tenderguard check bid.docx --json # JSON 输出
tenderguard check bid.docx --fail-on warning # 警告也拦截
tenderguard check bid.docx --fail-on never # 只报告（解析不完整仍退出 2）
tenderguard check bid.docx --strict # 覆盖 partial 退出 1
tenderguard check bid.docx --role bid # 指定文档角色
tenderguard compare tender.pdf bid.docx --out compare-report.md
tenderguard compare tender.pdf bid.docx --amendment clarification.pdf
tenderguard compare tender.pdf 商务标.docx --bid-extra 技术标.docx --bid-extra 报价表.xlsx
tenderguard compare tender.pdf bid.docx --html report.html # 单文件 HTML，无外部资源
tenderguard compare tender.pdf bid.docx --csv checklist.csv # 一行一条发现，Excel 分工整改清单
```

也可作库使用：

```python
from tenderguard import check_file, compare_files, render_compare_markdown

result = check_file("bid.docx")
print(result["summary"])
compared = compare_files("tender.pdf", "bid.docx",
amendments=["clarification.pdf"])
print(render_compare_markdown(compared))
```

完整参数见 [docs/cli.md](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/docs/cli.md)，设计说明与路线图见 [docs/design.md](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/docs/design.md)。

## 输出与证据

冲突类发现给出冲突值与确切原文行；其他发现（占位符、未检出项、废标条款）给出证据行或未检查原因：

```markdown
### [高危] 大小写金额不一致（核对实际报价及招标文件修正规则后修正）：小写 1,185,000.00元 vs 大写 1,180,000.00元
- 第 41 行：投标总价：1185000元
- 第 42 行：大写：人民币壹佰壹拾捌万元整
```

工具只报发现与证据，绝不修改文件——哪一处为准由人工定夺。

## 退出码

| 退出码 | 含义 |
| --- | --- |
| `0` | 无达到 `--fail-on` 等级的发现 |
| `1` | 有达到 `--fail-on` 等级的发现（默认高危），或 `--strict` 下覆盖 partial |
| `2` | 用法错误、文件读不了（缺失/不支持/缺可选依赖），或解析不完整——无法判定 |

## CI 集成

用退出码做流水线门禁，GitHub Actions 示例见 [examples/ci/github-actions.yml](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/examples/ci/github-actions.yml)。

> [!WARNING]
> 云 CI 会把文件上传到第三方。保密标书请在本机或自托管 runner 上运行——工具本身不上传任何东西。

## Agent Skill

仓库自带 skill：[`skills/tenderguard-cn/`](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/skills/tenderguard-cn/SKILL.md)。确定性引擎跑机械检查并给证据行，agent 负责语义与整改清单。把 skill 目录复制到 agent 的 skills 文件夹，再用 `pip install 'tenderguard-cn[all]'` 安装引擎（含 PDF/DOCX/XLSX 支持）。CLI 是唯一事实源。

## 隐私与安全

- 全部检查在本机运行：不联网、不上传、不调外部 API、无需 API Key、无遥测。
- 报告含抽取值与证据行，按原文件同等保密。
- 不要把真实招投标文件附到公开 issue/PR，用简短虚构脱敏片段复现。见 [CONTRIBUTING.md](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/CONTRIBUTING.md) 与 [SECURITY.md](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/SECURITY.md)。
- Agent Skill 隐私边界：TenderGuard-CN runs locally. The surrounding agent may transmit tool outputs or document excerpts to its model provider. Use the standalone CLI for sensitive documents unless the agent environment has been explicitly approved for such data.
中文说明：TenderGuard-CN 本身在本机运行，但外围 agent 可能把工具输出或文档片段传给其模型服务商。敏感文件请使用独立 CLI 检查，除非该 agent 环境已被明确批准处理此类数据。

## 测试与可靠性

**213 项测试**覆盖金额解析、一致性冲突、占位符、废标条款、日期抽取（含时刻未指定）、读取器（GBK、空/二进制、DOCX 原生顺序、混合扫描 PDF）、CLI 退出码、JSON、文档角色、解析完整性护栏与招投标对照，每项检查带误报防线用例。CI 跑 Ubuntu Python 3.10/3.11/3.12 与 Windows Python 3.12（含中文文件名冒烟），冒烟断言退出码 `1`/`0`/`2`。每条发现带稳定规则编号（如 `TG-A002`，见 docs/rules.md）；JSON 输出带 `schema_version: 1.0`，结构见 schemas/ 下的 JSON Schema。不宣称覆盖率或准确率。

```bash
pip install -e '.[dev,all]'
pytest
```

## 范围与局限

> [!IMPORTANT]
> TenderGuard-CN 是递交前机械检查，不是法律审查。它不判定是否合规、不保证中标，“无高危发现”不等于“完全合规”。资质、报价合理性与法律解释仍需人工审阅原文。

- 扫描件需先 OCR；混合文档列出未查页码并标 partial，不装完整。
- 规则抓“数值互相矛盾”，不抓“数值本身写错”。
- 日期按原文北京时间报告；无时刻标 `not_specified`，无年份按全文推断，均在报告标注。

## 常见问题

**这是 AI 工具吗？** 不是——确定性规则，不调大模型、无需 API Key。

**会上传我的文件吗？** 不会，本地检查不需要联网。

**能保证不废标吗？** 不能；它消除一类机械错误并列出废标条款供人工核对。

**扫描件怎么办？** 先 OCR。无文本层退出码 `2` 并说明；混合文档点名未查页码。

**误报怎么办？** 证据行能看出触发原因；用简短虚构片段开 issue，规则边界见 [docs/rules.md](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/docs/rules.md)。自定义规则暂不支持配置，规则需求走 issue 模板。

## 参与贡献

欢迎 issue 与 PR，先读 [CONTRIBUTING.md](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/CONTRIBUTING.md)：不附真实文件、核心保持确定性与本地运行、新检查带误报防线测试。

## 贡献者墙 / Contributors

用真实合并的 PR 改进过这个项目的人，谢谢你们：

| 贡献者 | 贡献 |
| --- | --- |
| [@kristianalbertyn-svg](https://github.com/kristianalbertyn-svg) | 首位外部贡献者：招标校验 fixtures 方向（[PR #7](https://github.com/arcstanx-dot/tenderguard-cn/pull/7)，2026-12-18 合并） |
| [@limeefun](https://github.com/limeefun) | 第二位外部贡献者：服务采购虚构招标/投标样本对（[PR #9](https://github.com/arcstanx-dot/tenderguard-cn/pull/9)，2026-12-19 合并，关闭 good first issue #8） |

下一个可以是你：挑一个 [good first issue](https://github.com/arcstanx-dot/tenderguard-cn/issues)，或带一份你自己的虚构样本来。

## 许可证

[MIT](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/LICENSE)。可选依赖各自许可：pypdf（BSD）、python-docx（MIT）、openpyxl（MIT）；可选 PyMuPDF extra 为 AGPL/商业双许可。
