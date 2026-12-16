# Windows 快速上手（小白版）

这份教程面向没用过 Python 的标书从业者。全程在自己电脑上运行，
文件不上传、不联网调用任何 AI 服务。

## 1. 安装 Python

1. 打开 <https://www.python.org/downloads/>，下载 Python 3.10 或更新版本
   （3.12 即可）的 Windows 安装包。
2. 运行安装包，**务必勾选底部的 “Add python.exe to PATH”**，再点 Install Now。
3. 装完后按 `Win + R`，输入 `powershell` 回车，打开 PowerShell。
4. 输入下面命令确认装好（能显示版本号即可）：

```powershell
py --version
```

如果提示找不到命令，多半是第 2 步没勾选 PATH，重新运行安装包选 Modify 补上，
或者重启电脑后再试。

## 2. 安装 TenderGuard-CN

> 说明：PyPI 发布准备中。在此之前用源码安装，只需多一步下载。

1. 打开项目主页 <https://github.com/arcstanx-dot/tenderguard-cn>，
   点绿色的 **Code → Download ZIP**，解压到任意文件夹，例如 `D:\tenderguard-cn`。
2. 在 PowerShell 里进入该文件夹并安装（带 PDF/Word/Excel 支持）：

```powershell
cd D:\tenderguard-cn
py -m pip install ".[all]"
```

3. 确认装好：

```powershell
tenderguard --version
```

能显示 `tenderguard-cn 0.3.1`（或更新版本）即成功。
如果提示找不到 `tenderguard` 命令，关掉 PowerShell 重新打开再试；
仍不行可用 `py -m tenderguard --version` 代替，下文命令同理。

## 3. 第一次检查

把要检查的文件放到一个文件夹里，路径含中文和空格都没问题，
命令里用英文双引号把路径包起来即可。

检查单份投标文件：

```powershell
tenderguard check "D:\标书\某项目投标文件.docx"
```

招标文件和投标文件对照检查（推荐，能查超限价、工期超要求等问题）：

```powershell
tenderguard compare "D:\标书\招标文件.pdf" "D:\标书\投标文件.docx"
```

有答疑/变更文件时加上（可重复加多个）：

```powershell
tenderguard compare "招标文件.pdf" "投标文件.docx" --amendment "答疑文件.pdf"
```

生成一份双击就能看的 HTML 报告：

```powershell
tenderguard compare "招标文件.pdf" "投标文件.docx" --html 报告.html
```

报告里每条发现都带原文证据和整改建议；标着「未抽到 / 未检查」的项
表示工具没查成，**不等于没问题**，需要人工核对。

## 4. 看退出码（PowerShell）

命令跑完后立刻输入：

```powershell
$LASTEXITCODE
```

- `0`：没有高危发现（注意仍可能有未检查项，看报告覆盖状态）。
- `1`：有高危发现，逐条核对整改；加了 `--strict` 时，未检查的
  必查项也会返回 1。
- `2`：文件没读成（损坏、加密、扫描件无文本层等），
  先解决文件本身再重跑，不要把 2 当通过。

注意：`$LASTEXITCODE` 只反映上一条命令，中间别插其他命令。

## 5. 常见问题

- **中文乱码**：新版已强制 UTF-8 输出；若仍乱码，先执行
  `chcp 65001` 再跑命令。
- **PDF 提示扫描页未覆盖**：那几页是图片扫描件，工具读不到文字，
  报告会列出页码。请用 OCR 软件转成可复制文本的 PDF 后重查，
  或人工核对那几页。
- **提示缺依赖**：重跑 `py -m pip install ".[all]"`，
  确认当前目录是解压后的项目文件夹。
- **文件被占用**：检查前先关闭 Word 里打开的同一文件。

## 6. 反馈问题

误报、漏报、装不上，都可以到
<https://github.com/arcstanx-dot/tenderguard-cn/issues> 提 issue。
**不要上传真实标书**，用脱敏后的片段或自己编的示例复现即可。
