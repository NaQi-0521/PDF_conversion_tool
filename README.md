# PDF 转化神器

一款本地运行的 Windows 桌面工具：**Word / PPT 转 PDF，PDF 转 Word**。导入文件 → 选择转换类型 → 点击「开始转化」，转换结果直接保存在**原文件所在文件夹**，无需上传网络。

![界面预览](docs/screenshot.png)

## 功能特点

- **三种转换模式**
  - `Word → PDF`：支持 `.docx` / `.doc` / `.docm` / `.rtf`
  - `PPT → PDF`：支持 `.pptx` / `.ppt` / `.pptm` / `.ppsx` / `.pps`
  - `PDF → Word`：生成可编辑的 `.docx`（`.docx` 中的文字、表格、图片按版面还原）
- **批量处理**：一次可导入多个文件；导入后按文件类型自动匹配转换方式，也可随时点击卡片切换。
- **同目录输出、不覆盖原文件**：`报告.docx` → 同文件夹下的 `报告.pdf`；若目标已存在，默认自动改名为 `报告 (1).pdf`，也可勾选「覆盖已存在的同名文件」。
- **进度与结果清晰**：每个文件单独显示「等待转换 / 转换中 / 已完成（页数）/ 失败」；失败文件可点「查看原因」，转换完成后可一键打开输出文件夹。
- **本地处理**：文件不会上传到任何服务器；Word / PPT 转换由本机 Microsoft Office 完成，PDF 转 Word 使用离线排版引擎 [pdf2docx](https://github.com/ArtifexSoftware/pdf2docx)。
- **细节打磨**：后台线程转换不卡界面；高分屏自适应；同名输出、临时文件原子替换，失败不会留下半成品；自动跳过类型不匹配的文件并给出提示。

## 快速开始

### 方式一：直接启动（推荐）

双击项目目录下的 **`启动.bat`** 即可。项目已带好 `.venv` 虚拟环境和全部依赖，无需额外安装。

> 启动脚本使用 `pythonw.exe`，不会弹出黑色命令行窗口。首次冷启动 Word / PowerPoint 约需 10–15 秒（Office 进程启动时间），之后同一批文件每个通常不到 1 秒。

### 方式二：手动运行

```bat
cd /d D:\代码编辑目录\PDF转化神器
.venv\Scripts\python.exe app.py
```

### 更换电脑或重新安装依赖

需要 Windows 10/11 64 位、已安装并激活 **Microsoft Office（Word 与 PowerPoint）**、Python 3.10+（64 位，含 tkinter）。

```bat
install.bat
```

或手动执行：

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe app.py
```

> 只运行程序不跑测试时，安装 `requirements.txt` 即可；`requirements-dev.txt` 额外包含测试用的 python-docx、python-pptx、PyMuPDF。

## 使用步骤

1. **导入文件**：点击右上角「导入文件」（或按 `Ctrl+O`），可按住 `Ctrl` / `Shift` 多选，也可直接把一批文件全部选中。不支持的格式（如 `.txt`、`.jpg`）会被忽略并提示。
2. **选择转换类型**：程序会按导入的文件自动选中对应类型；如需转换其他类型，点击对应的卡片即可。
   - 列表里与当前类型不匹配的文件会以橙色「类型不匹配」标出，并在转换时自动跳过，不影响其余文件。
   - 仅想转换其中一部分时，可点该行右侧「移除」，或用「清空列表」重新导入。
3. **点击「开始转化」**：按钮在左下角。转换过程中会显示逐文件状态和整体进度条，此期间导入、类型切换等按钮会暂时锁定，避免冲突。
4. **查看结果**：完成后每个成功文件右侧出现「打开目录」，底部「打开输出文件夹」会打开最近一次输出所在目录。失败文件可点「查看原因」。

### 输出命名规则

| 源文件 | 输出文件 | 说明 |
| --- | --- | --- |
| `报告.docx` | `报告.pdf` | 同目录、同主文件名，仅换扩展名 |
| `汇报.pptx` | `汇报.pdf` | 多页幻灯片逐页导出为 PDF 页面 |
| `论文.pdf` | `论文.docx` | 保留页面尺寸与版面 |
| `报告.docx`（`报告.pdf` 已存在） | `报告 (1).pdf` | 默认不覆盖，自动编号 |
| `报告.docx`（勾选覆盖） | `报告.pdf` | 覆盖已有输出；不会改动源文件 |

多个源文件主文件名相同（如 `报告.doc` 与 `报告.docx` 同目录）时，后转换的那个也会自动加 `(1)`，不会互相覆盖。

## 命令行用法

除图形界面外，还提供 `cli.py`，方便批处理、脚本集成或排查问题：

```bat
:: 按扩展名自动判断转换类型（可混合传入 Word / PPT / PDF）
.venv\Scripts\python.exe cli.py "D:\文档\报告.docx" "D:\文档\汇报.pptx" "D:\文档\论文.pdf"

:: 指定转换类型；--overwrite / -f 覆盖同名输出
.venv\Scripts\python.exe cli.py --type pdf2word --overwrite "D:\文档\论文.pdf"
.venv\Scripts\python.exe cli.py -t word2pdf "D:\文档\*.docx"

:: 查看帮助
.venv\Scripts\python.exe cli.py -h
```

全部成功时退出码为 `0`，有文件失败时为 `1`。输出文件同样保存在各源文件所在文件夹。

## 项目结构

```text
PDF转化神器/
├── app.py                  # 图形界面入口（DPI 适配、窗口尺寸、启动）
├── converter.py            # 转换核心（无界面依赖，可单独导入或测试）
├── cli.py                  # 命令行入口
├── ui/
│   ├── theme.py            # 颜色、字体与高 DPI 缩放工具
│   ├── widgets.py          # 自绘圆角按钮、类型卡片、进度条、复选框等
│   └── main_window.py      # 主界面与状态管理、后台线程通信
├── assets/                 # 应用图标 app.ico / app.png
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

## 测试

```bat
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

共 13 项测试，覆盖：

- Word 批量转 PDF（共用 Office 进程、回调顺序、同名自动改名、不覆盖已有文件）
- PPT 转 PDF（页数、文本内容校验）
- PDF 转 Word（文本还原、覆盖模式、自动编号、扫描件提示）
- 异常输入：损坏 PDF / Word、加密 PDF、加密 OOXML、空文件、缺失文件、类型不匹配（校验类错误不会触发 Office 冷启动）
- 相对路径处理、临时文件清理
- 界面交互：导入去重、自动匹配、类型切换、移除/清空、仅剩不匹配文件时自动换类型、滚动条显示、后台 PDF 转 Word 与再次转换不覆盖

> 测试会真实启动 Word / PowerPoint 做转换，完整跑完约 1 分钟；需要本机安装 Microsoft Office。测试文件都生成在系统临时目录中，不会改动项目内文件。

## 实现说明

- **Word → PDF**：通过 `pywin32` 调用 `Word.Application`，`Documents.Open` 只读打开后 `ExportAsFixedFormat` 导出，保留书签、结构标签与打印级清晰度；转换时禁用宏、关闭提示框，结束后统一 `Quit`，不残留 `WINWORD.EXE`。
- **PPT → PDF**：调用 `PowerPoint.Application`，`Presentations.Open(..., WithWindow=0)` 后台打开，`SaveAs(..., 32)` 导出 PDF，同样禁用宏与提示框，结束后退出进程。
- **PDF → Word**：使用 `pdf2docx` 还原版面，输出 `.docx`；几乎无可提取文字（扫描件 / 纯图片 PDF）时仍会生成文档，但会明确提示「文字可能无法编辑」。
- **批量加速**：同一批 Word 文件共用一个 Word 进程、同一批 PPT 文件共用一个 PowerPoint 进程，避免每个文件都冷启动 Office。
- **安全落盘**：先输出到同目录下的临时文件，校验 PDF 页数 / DOCX 结构后才替换为最终文件；失败时清理临时文件，不会产生半成品，也不会破坏已被占用的旧文件。
- **界面渲染**：使用标准库 `tkinter` 自绘控件实现圆角卡片与按钮，不依赖额外的 UI 框架；按系统 DPI 自动缩放，窗口最小高度下也不会出现遮挡。

## 限制与常见问题

- **必须安装 Microsoft Office**：Word / PPT 转 PDF 依赖本机已安装并激活的 Microsoft Word 与 PowerPoint；仅安装 WPS 时无法通过本程序转换（PDF 转 Word 不依赖 Office，仍可使用）。
- **扫描版 PDF 不支持 OCR**：纯图片的扫描件转 Word 后页面会以图片形式保留，文字不能编辑，程序会在完成后弹窗提示。
- **加密 / 受密码保护的文件**：为避免后台弹出密码框，程序会直接识别并提示「请先解除密码保护后再转换」，不会尝试破解。
- **首次转换较慢**：Word / PowerPoint 冷启动需要 10–15 秒，属于 Office 自身启动耗时；同一批文件后续转换会明显加快。
- **文件被占用**：若源文件被其他程序独占，或同名输出文件正在 PDF 阅读器 / Word 中打开，转换会失败并提示原因，关闭占用后重试即可。
- **版式差异**：PDF 转 Word 的还原效果取决于原 PDF 的版面复杂度；多栏排版、复杂公式、特殊字体会与原稿存在一定差异，这是 PDF 转可编辑文档的通用限制。
- **路径包含中文或空格**：程序内部会统一转为绝对路径并正确加引号，支持中文、空格和较长文件名。
- **界面语言**：仅提供简体中文界面。

## 隐私说明

所有转换均在本机完成：不联网、不上传文件、不收集任何使用数据。应用唯一的网络行为仅发生在你手动运行 `install.bat` 安装依赖时（通过 pip 下载公开的 Python 包）。
