<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
  <img src="assets/logo.svg" width="80" alt="TenderGuard-CN logo">
</picture>

# TenderGuard-CN

[English](README.md) | **简体中文**

**本地检查招投标文件，让每一项风险发现有据可查。**

确定性规则 · 原文证据追溯 · 可接入 CI

[![CI](https://github.com/arcstanx-dot/tenderguard-cn/actions/workflows/ci.yml/badge.svg)](https://github.com/arcstanx-dot/tenderguard-cn/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-142D46.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/License-MIT-0D9488.svg)](LICENSE)

<img src="assets/demo.png" width="920" alt="TenderGuard-CN 对自带样例对做招投标对照：覆盖表与高危发现带双向证据，退出码 1">

</div>

*上图为自带虚构样例的对照输出。*

## 这是什么

TenderGuard-CN 是一个在本地运行的招投标文件检查工具。

主要检查那些容易因为复制粘贴、反复修改而出现的问题，例如项目编号前后不一致、投标金额大小写冲突、工期不符合明确要求、拟派人员信息矛盾，以及没有替换干净的模板占位符。

目前支持 PDF、Word、Excel、TXT 和 Markdown，也可以将招标文件与投标文件放在一起检查。每条发现都会尽可能给出原文证据和位置，方便人工核对。

检查过程不需要联网，不需要 API Key。

项目目前还处于早期阶段。扫描件暂不支持 OCR，复杂表格和多标段文件仍有局限。没有报出问题，不代表标书没有问题。具体能查什么，请看[规则文档](docs/rules.md)。

## 快速开始

```bash
git clone https://github.com/arcstanx-dot/tenderguard-cn.git
cd tenderguard-cn
pip install .
tenderguard check examples/sample_tender.md
echo $?   # 1 — 样例故意埋入了不一致

# 自带样例对做招投标对照
tenderguard compare examples/sample_tender.md examples/sample_bid.md
```

自带样例是一份虚构招标文件，故意埋了 5 处高危问题。检查会逐条报出并附
证据行，退出码为 `1`。完整报告见
[examples/sample_report.md](examples/sample_report.md)。


然后检查你自己的文件：

```bash
tenderguard check path/to/your-bid.docx --out report.md
```

## 安装

需要 Python 3.10+。核心文本检查**零依赖**。TenderGuard-CN 尚未发布到
PyPI，请从源码安装：

```bash
git clone https://github.com/arcstanx-dot/tenderguard-cn.git
cd tenderguard-cn
pip install .
```

PDF / DOCX / XLSX 解析是可选依赖，按需安装：

```bash
pip install '.[pdf]'    # PyMuPDF
pip install '.[docx]'   # python-docx（含表格抽取）
pip install '.[xlsx]'   # openpyxl
pip install '.[all]'    # 一次装齐
```

缺可选依赖时工具会给出明确的安装提示，不会抛导入堆栈。

## 支持格式

| 格式 | 依赖 | 说明 |
| --- | --- | --- |
| `.txt` `.md` `.markdown` `.csv` | 无 | UTF-8 / GBK 自动识别 |
| `.pdf` | `.[pdf]`（PyMuPDF） | 需要文本层；扫描件需先 OCR |
| `.docx` | `.[docx]`（python-docx） | 段落**和表格**都抽取 |
| `.xlsx` | `.[xlsx]`（openpyxl） | 逐表抽取单元格文本 |

**关于行号：**证据行号指抽取后文本的行号（一段落 / 一表格行 / 一电子
表格行对应一行）。同一文件行号稳定可复现，凭证据原文可在原文件中立即
定位；它不是 PDF 页码。

## 检查能力

四类检查，全部是确定性模式匹配。完整规则清单（触发条件、风险级、示例、
误报边界）见 [docs/rules.md](docs/rules.md)。

### 废标风险条款

废标 / 否决投标 / 投标无效 / 不予受理 / 取消投标资格 / 拒绝接收等
决定投标是否被否决的条款逐条列出，带行号与原文，递交前逐条核对。
这类是“关注”级提示——招标文件列出自己的废标规则本身不是缺陷。

### 全文一致性

同标签多值即报冲突：项目名称、投标人名称、投标总价、大写金额、
**大小写金额互校**、投标费率、工期/服务期、投标截止与开标时间、
项目经理、总监理工程师、专业监理工程师。

内置误报防线：只比较带标签的值；“见投标人须知前附表”这类指向句不是值；
预算/最高限价/保证金不会被当成投标总价；工期跨单位（天 vs 月）不报冲突。

### 完整性与占位符

【待填】、`XXX`、`××`、`____`、`TBD`、待填写等模板残留为高危发现。

关键信息同样带证据抽取：项目名称、采购人/招标人、投标截止、开标时间、
预算/最高限价、投标保证金、工期/服务期、资质要求、评标办法，以及四个
关键日期（获取截止、澄清截止、递交截止、开标）。找不到就明说，不编造；
无时刻默认 17:00 并在报告中标注。

### 形式要件

12 项清单报告是否检出：签字、盖章、密封、偏离表、授权委托书、法定
代表人身份证明、营业执照、资质证书、投标保证金、业绩证明、社保证明、
财务报表/审计报告。核心四项（签字 / 盖章 / 密封 / 偏离表）未检出给出提醒，
措辞为“未检出≠缺失，需人工核查”——签章/密封可能以图片或实物形式存在，
不在文本层里。

### 文档角色与规则适用性

检查前先识别文档角色——招标文件 / 投标文件 / 答疑变更 / 分析报告 /
模板 / 未知（按标题与章节特征打分），只运行适用于该角色的规则：

- 形式要件清单**仅对投标文件执行**；其他角色在报告 `skipped_rules` 中
  明列“未执行（角色不适用）”，绝不计为通过。
- 模板文件中的占位符、以及投标文件格式/合同条款等引用区域内的占位符，
  只报“关注”，不计高危。
- 分析报告中的一致性冲突降级为提醒（报告常引用原文）。
- 置信不足判为“未知”，不启用投标专属规则；可用
  `--role tender|bid|amendment|report|template` 手动指定。

解析完整性也做检查：扫描件 PDF（每页抽出字数极少）或文本量异常低时，
报告明说“未检查完整”并以退出码 `2` 结束，绝不假通过。

### 招投标对照

`tenderguard compare 招标文件.pdf 投标文件.docx` 从招标文件结构化抽取
要求、从投标文件结构化抽取响应，逐项对照：项目名称/编号/标段、最高
限价 vs 投标总价、大小写金额、工期、投标有效期、投标保证金、关键
人员（项目经理/总监理工程师）、投标文件占位符残留。名称比对做归一化
（去空格/标点/全半角），格式差异不误报；金额支持元/万元/亿元换算。

报告开头是**对照覆盖表**：每项要求列招标要求值、投标响应值、状态
（一致/不一致/未抽到/未检查）与双向证据行号。未抽到和未检查绝不
显示为通过。每条高危/提醒附具体整改建议。答疑/变更文件用
`--amendment` 传入（可重复）：其中的新截止时间/限价覆盖原招标数值，
报告会注明以变更为准；多份答疑数值冲突时不自动取一、提示人工确认，
工期/保证金/有效期/人员/资质等未自动应用的变更会标记“可能存在未处理
变更”并降级相关高危。**多标段护栏**：标段编号冲突或任一文件混杂多
标段无法隔离时，依赖标段的规则（限价/工期/保证金/关键人员）跳过并
标“未检查”，绝不跨标段比较；`--section 第一标段` 仅在双方都明确该
标段时才执行依赖规则。报告带 `coverage_status`（complete/partial），
`--strict` 时必要项未抽到/未检查退出码为 1。两个文件疑似传反（招标位识别为投标文件）时
报告会警告，仍按传入位置对照。完整示例见
[examples/sample_compare_report.md](examples/sample_compare_report.md)。

## CLI 用法

```bash
# Markdown 报告打到终端
tenderguard check tender.pdf

# 报告写入文件
tenderguard check bid.docx --out report.md

# JSON 输出（供脚本/CI 消费）
tenderguard check bid.docx --json

# 提醒级发现也拦截（默认只拦高危）
tenderguard check bid.docx --fail-on warning

# 只报告、不拦截发现（解析不完整仍退出码 2）
tenderguard check bid.docx --fail-on never

# 手动指定文档角色，不走自动识别
tenderguard check bid.docx --role bid

# 招投标对照：覆盖表 + 双向证据 + 整改建议
tenderguard compare tender.pdf bid.docx --out compare-report.md

# 带答疑/变更文件（可重复；新限价/截止时间覆盖原招标数值）
tenderguard compare tender.pdf bid.docx --amendment clarification.pdf
```

也可以作为库使用：

```python
from tenderguard import check_file, compare_files, render_compare_markdown

result = check_file("bid.docx")
print(result["summary"])        # {'high': ..., 'warning': ..., ...}

compared = compare_files("tender.pdf", "bid.docx",
                         amendments=["clarification.pdf"])
print(compared["summary"])      # 高危/提醒 + 覆盖计数
print(render_compare_markdown(compared))
```

完整参数参考：[docs/cli.md](docs/cli.md)。

## 输出与证据

每条发现都给出冲突值与确切的原文行：

```markdown
### [高危] 大小写金额不一致（以大写为准，递交前必须修正）：小写 1,185,000.00元 vs 大写 1,180,000.00元
  - 第 41 行：投标总价：1185000元
  - 第 42 行：大写：人民币壹佰壹拾捌万元整

### [高危] 工期（天）：180天 vs 150天
  - 第 15 行：工期：180天
  - 第 43 行：工期：150天
```

工具只报冲突和证据，不自动改文件——哪一处为准由人工定夺。

## 退出码

| 退出码 | 含义 |
| --- | --- |
| `0` | 无达到 `--fail-on` 等级的发现 |
| `1` | 有达到 `--fail-on` 等级的发现（默认：高危 = 一致性冲突或占位符残留） |
| `2` | 用法错误、文件读不了（不存在、格式不支持、缺可选依赖），或解析不完整（扫描件/文本量异常低，无法给出结论） |

## CI/CD 接入

用退出码给文档流水线做门禁。可直接复制的 GitHub Actions 示例在
[examples/ci/github-actions.yml](examples/ci/github-actions.yml)：

```yaml
- name: Lint bid document
  run: tenderguard check bid.docx --json --out tenderguard-report.json
```

> [!WARNING]
> 云端 CI runner 会把文件上传到第三方。保密标书请在本机或 self-hosted
> runner 上运行——工具本身从不上传任何东西。

## 工作原理

解析层在本机抽取文本（DOCX 表格一并抽取，前附表不漏）。规则引擎在清洗
后的文本上运行抽取、一致性、废标条款与占位符检查。发现渲染为 Markdown
或 JSON 证据报告，退出码反映最高风险级。

## 为什么不用大模型

大模型擅长理解语义。TenderGuard-CN 做的是相反的活：机械、可重复、
带证据地检查一份不能离开本机的文件。

| 能力 | 人工审查 | 通用大模型审查 | TenderGuard-CN |
| --- | --- | --- | --- |
| 复杂语义判断 | 强 | 强 | 不做 |
| 确定性、可重复 | 因人而异 | 因运行而异 | 是 |
| 每条发现带证据行 | 看记录习惯 | 有时 | 始终 |
| 本地运行 | 是 | 通常否 | 是 |
| 无需 API Key / 按次付费 | 是 | 通常否 | 是 |
| CLI 自动化与 CI 门禁 | 否 | 别扭 | 是 |
| 法律判断 | 人工责任 | 非权威 | 不做 |

语义交给人或大模型；机械错误——金额对不上、工期被改、占位符残留——
交给 TenderGuard-CN，别让它们走到递交那一步。

## Agent Skill

给 coding agent（Claude Code、Codex 等支持 Agent Skill 的工具）准备了
现成的 skill，在 [`skills/tenderguard-cn/`](skills/tenderguard-cn/SKILL.md)。
它把分工写死：确定性引擎做机械检查、每条发现带证据行号，agent 做
语义理解、风险判断和整改清单——而不是靠纯提示词通读审标、漏掉大小写
金额差 5000 这种错误。

安装：把 skill 目录复制到 agent 的 skills 目录，再装引擎本身：

```bash
cp -r skills/tenderguard-cn <你的 agent skills 目录>/
pip install .          # 发布到 PyPI 后可用 pip install tenderguard-cn
pip install '.[all]'   # PDF/DOCX/XLSX 支持
```

skill 里写清了 `check` / `compare` 工作流（含 `--amendment` 答疑变更）、
退出码语义（`2` = 未检查完整，绝不等于通过）、结果解读规范（高危先报、
带证据行号、未检出≠缺失），以及红线：标书只本地处理绝不上传、不编造
公司事实、不替代专业审标。另有薄封装脚本
`skills/tenderguard-cn/scripts/run_check.py`，agent 一条命令拿 JSON 摘要。
CLI 仍是唯一事实来源，skill 只是包同一套确定性引擎。

## 隐私与安全

- 全部检查在本机完成：不联网、不上传文件、不调用外部 API、无需
  API Key、无遥测。
- 报告包含从文件中抽取的值与证据行，请按文件本身的保密等级保管报告。
- 绝不要把真实招标/投标文件附到公开 issue 或 PR。复现问题请用短小的
  虚构脱敏片段——见 [CONTRIBUTING.md](CONTRIBUTING.md) 与
  [SECURITY.md](SECURITY.md)。
- 仓库 `.gitignore` 默认排除 PDF/DOCX/XLSX 与报告目录。
- Agent Skill 隐私边界：TenderGuard-CN runs locally. The surrounding agent may transmit tool outputs or document excerpts to its model provider. Use the standalone CLI for sensitive documents unless the agent environment has been explicitly approved for such data.
  中文说明：TenderGuard-CN 本身在本机运行，但外围 agent 可能把工具输出或文档片段传给其模型服务商。敏感文件请使用独立 CLI 检查，除非该 agent 环境已被明确批准处理此类数据。

## 测试与可靠性

测试套件目前 **134 项**，覆盖大写金额解析、一致性冲突、占位符、废标条款
扫描、日期抽取、文件读取（含 GBK、空文件、二进制输入）、CLI 退出码、
JSON 输出与报告写入、文档角色与规则适用性、扫描件防假通过，以及招投标
对照（每条对照规则正反例、名称/标段归一化、万元换算、答疑变更覆盖、
覆盖表状态）。每项检查都配误报防线用例：一份**不该**被报的文件。

```bash
pip install -e '.[dev,all]'
pytest
```

CI 在 Python 3.10、3.11、3.12 上跑全套测试，并对自带样例做 CLI 冒烟。
我们不宣称覆盖率或准确率百分比——确定性规则逐条用例验证，漏报/误报
欢迎带虚构片段提 issue。

## 范围与局限

> [!IMPORTANT]
> TenderGuard-CN 是机械性的递交前检查，不是法律审查。它不判定投标是否
> 合规，不保证中标；“无高危发现”**不等于**“完全合规”。资质是否满足、
> 报价是否合理、条款如何解释，仍需人工审阅原文。

- 扫描件 PDF 没有文本层，需要先 OCR；工具会明确报错，不会假装无发现。
- 规则是确定性模式匹配：能抓“对不上”，不能判断“写得对不对”。
- 日期按文件原文的北京时间报告；无时刻默认 17:00、无年份按全文推断，
  都会在报告中标注。

## 常见问题

**这是 AI 工具吗？**
不是。核心检查是确定性规则，没有大模型调用、没有模型下载、没有 API Key。

**会上传我的文件吗？**
不会。全部在本机离线运行。

**能保证不废标吗？**
任何工具都不能。它消除一类机械错误，并把废标条款列出来供人工核对；
合规判断仍在你。

**扫描件 PDF 怎么办？**
需要先 OCR。没有文本层时工具以退出码 `2` 明确报错，而不是报一份
“干净”结果。

**发现是误报怎么办？**
先看证据行——它写明了触发规则的原文。若规则确实错了，用一小段虚构
片段提 issue 复现；每条规则的已知边界见 [docs/rules.md](docs/rules.md)。

**能加自定义规则吗？**
暂不支持配置化（在路线图中）。欢迎通过 issue 模板提规则请求；贡献流程
见 [CONTRIBUTING.md](CONTRIBUTING.md)。

**怎么报问题？**
提 issue 时只用虚构脱敏片段，绝不附真实文件。安全问题见
[SECURITY.md](SECURITY.md)。

## 路线图

不承诺日期，顺序为当前意向。

- [ ] PyPI 发布
- [ ] 更多一致性标签（联系人、电话、统一社会信用代码、证书编号）
- [x] 招投标对照（招标要求 vs 投标响应逐项核对，v0.2.0）
- [x] Agent Skill 入口（包一层确定性引擎，v0.2.1）
- [ ] 本地 MCP 入口（包一层确定性引擎）
- [ ] 自定义规则文件（YAML 配置标签与阈值）
- [ ] 扫描件 OCR 可选集成（本地引擎）

## 贡献

欢迎 issue 与 PR。请先读 [CONTRIBUTING.md](CONTRIBUTING.md)——尤其：
绝不附真实文件、核心保持确定性与离线、每项新检查配测试含误报防线用例。

## License

[MIT](LICENSE)
