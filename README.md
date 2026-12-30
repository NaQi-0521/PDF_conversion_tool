<div align="center">

# PDF 转化神器

**Word / PPT 转 PDF · PDF 转 Word —— 完全本地运行的 Windows 桌面工具**

![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%7C%2011-0078D6?logo=windows11&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Microsoft Office](https://img.shields.io/badge/Microsoft%20Office-Required-D83B01?logo=microsoftoffice&logoColor=white)
![Local Only](https://img.shields.io/badge/Privacy-100%25%20Local-2EA043)

导入文件 → 选择转换类型 → 点击「开始转化」，转换结果直接保存在**源文件所在文件夹**，全程不联网、不上传。

<sub>A local, privacy-friendly Windows desktop app for converting Word / PPT to PDF and PDF to Word.</sub>

</div>

<p align="center">
  <img src="docs/screenshot.png" alt="PDF 转化神器界面预览" width="840">
</p>

## 目录

- [功能特性](#功能特性)
- [环境要求](#环境要求)
- [安装](#安装)
  - [一键脚本](#一键脚本)
  - [手动安装](#手动安装)
- [使用指南](#使用指南)
  - [图形界面](#图形界面)
  - [输出命名规则](#输出命名规则)
  - [命令行用法](#命令行用法)
- [项目结构](#项目结构)
- [实现说明](#实现说明)
- [测试](#测试)
- [常见问题与限制](#常见问题与限制)
- [隐私说明](#隐私说明)
- [贡献指南](#贡献指南)
- [致谢](#致谢)

## 功能特性

- **三种转换模式**
  - **Word → PDF**：支持 `.docx` / `.doc` / `.docm` / `.rtf`
  - **PPT → PDF**：支持 `.pptx` / `.ppt` / `.pptm` / `.ppsx` / `.pps`
  - **PDF → Word**：生成可编辑的 `.docx`，文字、表格、图片按原版面还原
- **批量处理与自动匹配**：一次可导入多个文件；程序按文件类型自动选择转换方式，也可随时点击卡片手动切换。
- **同目录输出，默认不覆盖**：`报告.docx` 转换为同文件夹下的 `报告.pdf`；若目标已存在，默认自动改名为 `报告 (1).pdf`，也可勾选「覆盖已存在的同名文件」。
- **进度与结果清晰**：每个文件单独显示「等待转换 / 转换中 / 已完成（页数）/ 失败」；失败文件可点「查看原因」，转换完成后可一键打开输出文件夹。
- **完全本地处理**：文件不会上传到任何服务器；Word / PPT 转换由本机 Microsoft Office 完成，PDF 转 Word 使用离线排版引擎 [pdf2docx](https://github.com/ArtifexSoftware/pdf2docx)。
- **稳定可靠**：批量转换共用 Office 进程以加快速度；先写临时文件、校验通过后再替换为目标文件，失败不留半成品；自动跳过类型不匹配的文件并给出提示。
- **细节打磨**：后台线程转换不卡界面；高分屏自适应；支持中文、空格与长文件名路径。

## 环境要求

| 项目 | 要求 |
| --- | --- |
| 操作系统 | Windows 10 / 11（64 位） |
| Microsoft Office | 已安装并激活的 **Word** 与 **PowerPoint**（建议 Office 2016 及以上或 Microsoft 365）；仅安装 WPS 无法完成 Word / PPT 转 PDF |
| Python | 3.10 及以上（64 位，需包含 tkinter；python.org 官方安装包默认自带） |

> **说明**：只有 Word、PPT 转 PDF 需要调用本机 Office；PDF 转 Word 使用纯 Python 引擎，不依赖 Office。

## 安装

将本仓库克隆或下载到本地，以下命令均在项目根目录执行。

### 一键脚本

双击运行 `install.bat`。脚本会创建 `.venv` 虚拟环境，并安装 `requirements-dev.txt` 中的全部依赖（含测试依赖）。安装完成后双击 `启动.bat` 即可打开图形界面。

> `启动.bat` 通过 `pythonw.exe` 启动，不会弹出黑色命令行窗口。若提示找不到 `.venv`，请先运行 `install.bat`。

### 手动安装

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

- 仅运行程序：安装 `requirements.txt`（`pywin32`、`pdf2docx`、`Pillow`）。
- 需要运行自动化测试：安装 `requirements-dev.txt`（在运行依赖基础上增加 `PyMuPDF`、`python-docx`、`python-pptx`）。

手动启动图形界面：

```bat
.venv\Scripts\pythonw.exe app.py
```

需要查看控制台日志时，把 `pythonw.exe` 换成 `python.exe` 即可。

## 使用指南

### 图形界面

1. **导入文件**：点击右上角「导入文件」（或按 `Ctrl+O`），可按住 `Ctrl` / `Shift` 多选。不支持的格式（如 `.txt`、`.jpg`）会被忽略并提示。
2. **选择转换类型**：程序会按导入的文件自动选中对应类型；如需转换其他类型，点击对应的卡片即可。
   - 与当前类型不匹配的文件会以橙色「类型不匹配」标出，并在转换时自动跳过，不影响其余文件。
   - 只想转换其中一部分时，可点该行右侧「移除」，或用「清空列表」后重新导入。
3. **点击「开始转化」**：按钮位于左下角。转换过程中会显示逐文件状态和整体进度条，此期间导入、类型切换等操作会暂时锁定，避免冲突。
4. **查看结果**：完成后每个成功文件右侧出现「打开目录」，底部「打开输出文件夹」会打开最近一次输出所在目录；失败文件可点「查看原因」。

### 输出命名规则

| 源文件 | 输出文件 | 说明 |
| --- | --- | --- |
| `报告.docx` | `报告.pdf` | 同目录、同主文件名，仅更换扩展名 |
| `汇报.pptx` | `汇报.pdf` | 多页幻灯片逐页导出为 PDF 页面 |
| `论文.pdf` | `论文.docx` | 保留页面尺寸与版面 |
| `报告.docx`（`报告.pdf` 已存在） | `报告 (1).pdf` | 默认不覆盖，自动编号 |
| `报告.docx`（勾选覆盖） | `报告.pdf` | 覆盖已有输出；不会改动源文件 |

多个源文件主文件名相同（例如同目录下的 `报告.doc` 与 `报告.docx`）时，后转换的那个也会自动加 `(1)`，不会互相覆盖。

### 命令行用法

除图形界面外，还提供 `cli.py`，方便批处理、脚本集成或排查问题：

```bat
:: 自动识别每个文件的类型，可混合传入 Word / PPT / PDF
.venv\Scripts\python.exe cli.py 报告.docx 汇报.pptx 论文.pdf

:: 指定转换类型；-f / --overwrite 表示覆盖同名输出
.venv\Scripts\python.exe cli.py -t pdf2word 论文.pdf
.venv\Scripts\python.exe cli.py -t word2pdf -f 报告.docx 总结.docx

:: 查看帮助
.venv\Scripts\python.exe cli.py -h
```

| 参数 | 说明 |
| --- | --- |
| `files` | 待转换的文件，可一次传入多个 |
| `-t, --type` | 转换类型：`auto`（默认，按扩展名逐个判断）、`word2pdf` / `word`、`ppt2pdf` / `ppt`、`pdf2word` / `pdf` |
| `-f, --overwrite` | 覆盖已存在的同名输出文件；默认自动重命名 |

全部成功时退出码为 `0`，有文件失败时为 `1`。输出文件同样保存在各源文件所在文件夹。

> 通配符由 Shell 展开：PowerShell 或 Git Bash 可以直接写 `*.docx`，Windows CMD 不会展开通配符，请逐个列出文件或在 PowerShell 中运行。

## 项目结构

```text
.
├── app.py                  # 图形界面入口（DPI 适配、窗口尺寸、启动）
├── converter.py            # 转换核心（无界面依赖，可单独导入或测试）
├── cli.py                  # 命令行入口
├── ui/
│   ├── theme.py            # 颜色、字体与高 DPI 缩放工具
│   ├── widgets.py          # 自绘圆角按钮、类型卡片、进度条、复选框等
│   └── main_window.py      # 主界面、状态管理与后台线程通信
├── assets/                 # 应用图标（app.ico / app.png）
├── docs/screenshot.png     # 界面截图
├── tools/make_icon.py      # 图标生成脚本（开发用）
├── tests/
│   ├── test_converter.py   # 转换核心测试（真实调用 Office 与 pdf2docx）
│   └── test_ui_logic.py    # 界面状态机与后台转换测试
├── 启动.bat                # 双击启动图形界面
├── install.bat             # 重建虚拟环境并安装依赖
├── requirements.txt        # 运行依赖
└── requirements-dev.txt    # 运行 + 测试依赖
```

## 实现说明

- **Word → PDF**：通过 `pywin32` 调用 `Word.Application`，以只读方式打开文档后使用 `ExportAsFixedFormat` 导出，保留书签、结构标签与打印级清晰度；转换时禁用宏、关闭提示框，结束后统一退出，不残留 `WINWORD.EXE`。
- **PPT → PDF**：调用 `PowerPoint.Application`，以无窗口方式后台打开演示文稿并导出 PDF，同样禁用宏与提示框，结束后退出进程。
- **PDF → Word**：使用 `pdf2docx` 还原版面并输出 `.docx`；PDF 几乎无可提取文字（扫描件 / 纯图片 PDF）时仍会生成文档，但会明确提示「文字可能无法编辑」。
- **批量加速**：同一批 Word 文件共用一个 Word 进程，同一批 PPT 文件共用一个 PowerPoint 进程，避免每个文件都重新冷启动 Office。
- **输入校验**：转换前先检查文件是否存在、是否加密、格式是否匹配；加密 OOXML 通过文件头魔数提前识别，无效文件不会触发 Office 启动。
- **安全落盘**：先输出到同目录下的临时文件，校验 PDF 页数 / DOCX 结构后才替换为最终文件；失败时清理临时文件，不产生半成品，也不会破坏已被占用的旧文件。
- **界面渲染**：使用标准库 `tkinter` 自绘控件实现圆角卡片与按钮，不依赖额外的 UI 框架；按系统 DPI 自动缩放，在较矮窗口下也不会出现遮挡。

## 测试

```bat
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

共 13 项自动化测试，覆盖：

- Word 批量转 PDF（共用 Office 进程、回调顺序、同名自动改名、不覆盖已有文件）
- PPT 转 PDF（页数、文本内容校验）
- PDF 转 Word（文本还原、覆盖模式、自动编号、扫描件提示）
- 异常输入：损坏 PDF / Word、加密 PDF、加密 OOXML、空文件、缺失文件、类型不匹配（校验类错误不会触发 Office 冷启动）
- 相对路径处理、临时文件清理
- 界面交互：导入去重、自动匹配、类型切换、移除 / 清空、仅剩不匹配文件时自动换类型、滚动条显示、后台 PDF 转 Word 与再次转换不覆盖

> 测试会真实启动 Word / PowerPoint 执行转换，完整运行约需 1 分钟，需要本机已安装 Microsoft Office，并已安装 `requirements-dev.txt` 中的测试依赖。测试文件均生成在系统临时目录中，不会改动项目内文件。

## 常见问题与限制

- **为什么首次转换很慢？** Word / PowerPoint 冷启动需要 10–15 秒，属于 Office 自身启动耗时；同一批文件后续转换通常不到 1 秒。
- **必须安装 Microsoft Office 吗？** Word / PPT 转 PDF 依赖本机已安装并激活的 Microsoft Word 与 PowerPoint，仅安装 WPS 时无法使用这部分功能；PDF 转 Word 不依赖 Office。
- **支持 macOS / Linux 吗？** 不支持。程序依赖 Windows 平台上的 Microsoft Office COM 自动化。
- **扫描版 PDF 能识别文字吗？** 不支持 OCR。纯图片的扫描件转 Word 后页面会以图片形式保留，文字不可编辑，程序会在完成后弹窗提示。
- **加密 / 受密码保护的文件怎么办？** 为避免后台弹出密码框，程序会直接识别并提示「请先解除密码保护后再转换」，不会尝试破解。
- **转换失败、提示文件被占用？** 若源文件被其他程序独占，或同名输出文件正在 PDF 阅读器 / Word 中打开，转换会失败并提示原因，关闭占用后重试即可。
- **PDF 转 Word 的版式会和原稿完全一致吗？** 还原效果取决于原 PDF 的版面复杂度；多栏排版、复杂公式、特殊字体会存在一定差异，这是 PDF 转可编辑文档的通用限制。
- **路径包含中文或空格可以吗？** 可以。程序内部会统一转为绝对路径并正确加引号，支持中文、空格和较长文件名。
- **界面语言可以切换吗？** 目前仅提供简体中文界面。

## 隐私说明

所有转换均在本机完成：不联网、不上传文件、不收集任何使用数据。应用唯一的网络行为仅发生在运行 `install.bat` 或 `pip install` 安装依赖时（从 PyPI 下载公开的 Python 包）。

## 贡献指南

欢迎通过 Issue 反馈问题、提出建议，也欢迎直接提交 Pull Request。提交前请：

1. 先搜索是否已有相同或相似的 Issue / PR；
2. 从主分支创建新分支，保持每次改动聚焦、范围清晰；
3. 运行 `.venv\Scripts\python.exe -m unittest discover -s tests -v`，确认全部测试通过；
4. 在 PR 中说明改动目的、复现方式（若为 Bug 修复）以及测试结果。

> 提交代码时请勿包含 `.venv/`、`__pycache__/` 或测试产物。

## 致谢

- [pdf2docx](https://github.com/ArtifexSoftware/pdf2docx) — PDF 转 Word 的版面分析引擎
- [PyMuPDF](https://github.com/pymupdf/PyMuPDF) — PDF 解析与校验（pdf2docx 依赖，也用于测试）
- [pywin32](https://github.com/mhammond/pywin32) — Microsoft Office COM 自动化
- [Pillow](https://github.com/python-pillow/Pillow) — 图标与应用内图像处理
- [python-docx](https://github.com/python-openxml/python-docx)、[python-pptx](https://github.com/scanny/python-pptx) — 测试用文档与演示文稿生成
