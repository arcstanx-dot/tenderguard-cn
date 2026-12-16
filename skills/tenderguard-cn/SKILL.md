---
name: tenderguard-cn
description: 用确定性规则离线检查中文招标/投标文件。当用户让 agent 审标书、查废标风险、核对投标文件与招标文件是否一致（招投标对照）、检查金额大小写/工期/有效期/占位符等机械错误时使用。文件只在本机处理，不上传、不调外部 API。
---

# TenderGuard-CN：确定性标书检查

## 定位：引擎查机械错误，agent 做语义判断

TenderGuard-CN 是离线运行的确定性规则引擎（CLI + Python 库），不是
提示词，也不是大模型审标。分工要说清、也要守住：

- **引擎负责**：可重复、可核对的机械检查——废标/否决条款扫描、金额
  大小写核对、全文一致性冲突（名称/总价/工期/人员）、占位符残留、
  招标要求 vs 投标响应逐项对照。每条发现带原文证据行号，同一文件
  跑多少次结果都一样。
- **agent 负责**：读懂条款语义、判断资质是否满足、解释风险、把发现
  整理成用户能执行的整改清单、改完后复查。
- **与纯提示词审标的区别**：提示词审标靠模型通读，容易漏掉金额差
  5000、工期 180 天写成 150 天这类机械错误，且结果不可复现。本
  skill 先用引擎把机械错误查干净、给出证据，agent 再在此基础上做
  语义审查，两者互补，不要只靠通读下结论。

## 安装

需要 Python 3.10+。核心文本检查零依赖。

从 PyPI 安装：

```bash
pip install tenderguard-cn

# PDF / DOCX / XLSX 需要可选依赖，按需装
pip install 'tenderguard-cn[pdf]'    # pypdf（BSD）；PyMuPDF 为可选 tenderguard-cn[pdf-mupdf]（AGPL/商业双许可）
pip install 'tenderguard-cn[docx]'   # python-docx（含表格抽取）
pip install 'tenderguard-cn[xlsx]'   # openpyxl
pip install 'tenderguard-cn[all]'    # 一次装齐
```

连不上 PyPI 时也可从源码安装：

```bash
git clone https://github.com/arcstanx-dot/tenderguard-cn.git
cd tenderguard-cn
pip install '.[all]'
```

装完用 `tenderguard --version` 确认可用。支持格式：`.txt`、`.md`、
`.markdown`、`.csv`、`.pdf`、`.docx`、`.xlsx`。

也可以用本 skill 自带的薄封装脚本，一条命令出 JSON 摘要（未安装时
会给出清晰报错和安装提示）：

```bash
python skills/tenderguard-cn/scripts/run_check.py check 投标文件.docx
python skills/tenderguard-cn/scripts/run_check.py compare 招标文件.pdf 投标文件.docx
```

## 工作流

### 1. 单文件检查（check）

用户只给一份文件（招标或投标）时：

```bash
tenderguard check 投标文件.docx            # Markdown 报告
tenderguard check 投标文件.docx --json     # 机器可读 JSON，agent 优先用这个
tenderguard check 投标文件.docx --out 报告.md   # 报告写文件（.json 后缀写 JSON）
```

工具会自动识别文档角色（招标/投标/答疑变更/分析报告/模板/未知），
投标专属规则（签字/盖章/密封/偏离表等形式要件）只对投标文件执行，
其余角色在报告中明列“未执行”，不计为通过。识别不准时手动指定：

```bash
tenderguard check 文件.pdf --role bid
# --role 可选：auto（默认）/ tender / bid / amendment / report / template
```

### 2. 招投标对照（compare）

用户同时有招标文件和投标文件时，优先用对照，不要两份分开查：

```bash
tenderguard compare 招标文件.pdf 投标文件.docx --json
```

逐项核对：项目名称/编号/标段、投标总价 vs 最高限价、大小写金额、
工期、投标有效期、保证金、关键人员、占位符。报告以覆盖表打头，
每条问题带双向证据（招标第几行要求什么、投标第几行写了什么）和
一句具体改法。

有答疑/澄清/变更文件时用 `--amendment` 传入（可重复），变更后的
截止时间/限价以变更为准，报告会注明；多份答疑数值冲突时工具不自动
取一、提示人工确认，工期/保证金/有效期/人员/资质等未自动应用的变更
会标记“可能存在未处理变更”并降级相关高危，必须提醒用户人工确认：

```bash
tenderguard compare 招标文件.pdf 投标文件.docx --amendment 答疑变更.pdf --json
```

### 3. 退出码语义（必须正确解读）

| 退出码 | 含义 |
| --- | --- |
| `0` | 检查完成，未达到拦截等级（默认：无高危发现） |
| `1` | 检查完成，存在达到拦截等级的发现（默认高危；`--fail-on warning` 时警告也拦截，`--fail-on never` 只报告不拦截） |
| `2` | 用法错误、文件读不了，或解析不完整（如扫描件无文本层）——**绝不等于通过**，必须告诉用户这份文件没有检查完整 |

注意：`--fail-on never` 也挡不住退出码 `2`。解析不完整时任何
设置都不会假通过。

多标段护栏：标段冲突或文件混杂多标段无法隔离时，依赖标段的规则
（限价/工期/保证金/关键人员）会被跳过并标“未检查”，绝不跨标段
比较；`--section 第一标段` 仅在双方都明确该标段时才执行依赖规则，
否则建议用户拆分单标段文件分别对照。报告带 `coverage_status`
（complete/partial）；递交前复查建议加 `--strict`，必要项未抽到/
未检查时退出码为 `1`，`partial` 不许汇报成“检查通过”。

## 结果解读规范

向用户汇报时按这个顺序和口径，不要自由发挥：

1. **先看覆盖/完整性**：compare 先报覆盖表（一致/不一致/未抽到/
   未检查各几项）；check 先报文档角色和解析状态。退出码 `2` 或
   `parse_status: partial` 时，第一句就说明“未检查完整”，不要先
   报“没发现问题”。
2. **高危先报**：按高危 → 警告 → 提醒的顺序，每条带证据行号和
   原文，compare 的问题同时给招标侧和投标侧行号。
3. **未检出 ≠ 缺失**：形式要件“未检出签字/盖章/密封”只说明文本层
   里没找到，签章可能在扫描图或纸质页上，必须提醒用户人工核查，
   不许下“缺签字”的结论。
4. **未抽到/未检查不算通过**：覆盖表里“未抽到”“未检查”的项要
   单独列出来请用户人工确认，不许合并进“其余都一致”。
5. **给可执行整改清单**：每条问题落到“改哪个文件第几行、改成
   什么或核对什么”，不要只复述问题。涉及金额/工期等数值时，指出
   以哪一侧为准（如大小写不一致须核对实际报价及招标文件修正规则、总价超限价须降价或
   核对限价是否已被答疑变更）。
6. **改完复查对比**：用户改完后重跑同一条命令，对比前后高危/
   警告数量和覆盖表状态，确认问题真的消了、没有引入新问题，再
   向用户确认。不要凭用户口头说“改好了”就宣布通过。
7. **废标条款单独提醒**：报告列出的废标/否决条款是供人工核对的
   清单，逐条提醒用户确认投标文件没有触发，不要替用户判定
   “不会废标”。

## 红线

- **标书文件只本地处理**：绝不把招标/投标文件或报告内容上传到
  任何在线服务、在线 OCR、在线大模型接口或公开仓库/issue。复现
  问题只用虚构脱敏片段。
- **隐私边界**：TenderGuard-CN runs locally. The surrounding agent may transmit tool outputs or document excerpts to its model provider. Use the standalone CLI for sensitive documents unless the agent environment has been explicitly approved for such data.
  中文说明：TenderGuard-CN 本身在本机运行，但外围 agent 可能把工具输出或文档片段传给其模型服务商。敏感文件请使用独立 CLI 检查，除非该 agent 环境已被明确批准处理此类数据。
- **不编造**：不编造公司事实、资质、业绩、人员、金额、日期。
  工具抽不到的值就是抽不到，报告里写“未抽到”，不要替用户补。
- **不替代专业审标**：本工具是递交前的机械检查，不判定投标是否
  合规、不保证中标或不废标。“无高危发现”不等于“完全合规”，
  资质满足与否、报价合理性、条款解释仍需人工审阅原文，汇报时
  要把这句话带上。
- **扫描件明说**：扫描件 PDF 没有文本层，工具会以退出码 `2`
  报错。此时明确告诉用户需要先在本地 OCR 或提供可复制文本的
  版本，不许把“查不出”说成“没问题”，也不许把文件传到在线
  OCR 服务。

## 示例

### 示例 1：审一份投标文件

用户：“帮我审一下这份投标文件，看看有没有废标风险。”

```bash
tenderguard check 投标文件.docx --json
```

agent 汇报口径：先说角色识别为投标文件、解析完整；高危逐条报
（如占位符残留、大小写金额不一致，带行号）；形式要件未检出的
提醒人工核查签章密封；最后给整改清单，并声明这不替代专业审标。

### 示例 2：招投标对照

用户：“招标文件和投标文件都在，帮我对一遍。”

```bash
tenderguard compare 招标文件.pdf 投标文件.docx --json
```

agent 汇报口径：先报覆盖表（15 项里一致/不一致/未抽到/未检查
各几项）；不一致项逐条给双向证据和改法（如总价超限价、工期超
要求、有效期不足）；未抽到项列出来请用户人工确认。

### 示例 3：带答疑变更复查

用户：“出了答疑变更，限价和截止时间都改了，改完的投标文件再
查一遍。”

```bash
tenderguard compare 招标文件.pdf 投标文件.docx --amendment 答疑变更.pdf --json
```

agent 汇报口径：注明限价/截止时间已按答疑变更覆盖；与上次结果
对比高危数量变化，确认旧问题已消、新限价下总价是否仍超限；
覆盖表未抽到/未检查项仍单独提醒人工核查。
