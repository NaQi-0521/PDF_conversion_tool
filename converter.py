# -*- coding: utf-8 -*-
"""PDF 转化神器 —— 转换核心。

对外接口：
    infer_kind(path)               根据扩展名判断转换类型
    resolve_output_path(src, ext)  计算输出路径（默认不覆盖，自动重命名）
    convert_file(src, kind)        转换单个文件，返回 ConversionResult
    convert_many(sources, kind)    批量转换（同一批共用一次 Office 进程，速度更快）

依赖：
    - Word / PPT -> PDF：本机安装的 Microsoft Office（通过 COM 自动化调用）
    - PDF -> Word：pdf2docx（离线排版还原引擎）
"""

from __future__ import annotations

import gc
import logging
import os
import tempfile
import time
import warnings
import zipfile
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Callable, Iterable, Optional


# ---------------------------------------------------------------------------
# 转换类型定义
# ---------------------------------------------------------------------------

class ConversionType(str, Enum):
    WORD_TO_PDF = "word2pdf"
    PPT_TO_PDF = "ppt2pdf"
    PDF_TO_WORD = "pdf2word"


@dataclass(frozen=True)
class KindSpec:
    kind: ConversionType
    label: str            # 界面与提示中使用的中文名称
    description: str
    exts: tuple[str, ...]
    target_ext: str


KIND_SPECS: dict[ConversionType, KindSpec] = {
    ConversionType.WORD_TO_PDF: KindSpec(
        kind=ConversionType.WORD_TO_PDF,
        label="Word → PDF",
        description="DOCX / DOC 文档转为 PDF",
        exts=(".docx", ".doc", ".docm", ".rtf"),
        target_ext=".pdf",
    ),
    ConversionType.PPT_TO_PDF: KindSpec(
        kind=ConversionType.PPT_TO_PDF,
        label="PPT → PDF",
        description="PPTX / PPT 演示文稿转 PDF",
        exts=(".pptx", ".ppt", ".pptm", ".ppsx", ".pps"),
        target_ext=".pdf",
    ),
    ConversionType.PDF_TO_WORD: KindSpec(
        kind=ConversionType.PDF_TO_WORD,
        label="PDF → Word",
        description="PDF 还原为可编辑 DOCX",
        exts=(".pdf",),
        target_ext=".docx",
    ),
}

ALL_SUPPORTED_EXTS: tuple[str, ...] = tuple(
    ext for spec in KIND_SPECS.values() for ext in spec.exts
)


def all_supported_pattern() -> str:
    """文件选择对话框使用的通配符（tkinter 用空格分隔多个模式）。"""
    return " ".join(f"*{ext}" for ext in ALL_SUPPORTED_EXTS)


_EXT_TO_KIND: dict[str, ConversionType] = {
    ext: spec.kind for spec in KIND_SPECS.values() for ext in spec.exts
}

_OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
# 这些扩展名本质上是 ZIP 容器；如果文件头是 OLE，说明被加密或扩展名与实际格式不符
_OOXML_EXTS = {".docx", ".docm", ".pptx", ".pptm", ".ppsx"}


def infer_kind(path: os.PathLike | str) -> Optional[ConversionType]:
    """根据扩展名判断应该使用哪种转换；不支持的格式返回 None。"""
    return _EXT_TO_KIND.get(Path(path).suffix.lower())


def kind_spec(kind: ConversionType) -> KindSpec:
    return KIND_SPECS[kind]


# ---------------------------------------------------------------------------
# 结果与异常
# ---------------------------------------------------------------------------

class ConversionError(Exception):
    """带用户可读中文说明的转换失败。detail 保存技术细节，便于排查。"""

    def __init__(self, message: str, detail: str = ""):
        super().__init__(message)
        self.message = message
        self.detail = detail


@dataclass
class ConversionResult:
    source: Path
    output: Optional[Path] = None
    ok: bool = False
    message: str = ""
    warning: str = ""
    pages: Optional[int] = None
    duration: float = 0.0
    detail: str = ""


# ---------------------------------------------------------------------------
# 输出路径与临时文件
# ---------------------------------------------------------------------------

def resolve_output_path(source: os.PathLike | str, target_ext: str, overwrite: bool = False) -> Path:
    """计算输出路径：与源文件同目录、同主文件名、新扩展名。

    默认不覆盖已有文件：若 ``报告.pdf`` 已存在，则依次尝试 ``报告 (1).pdf``、
    ``报告 (2).pdf`` ……
    """
    source = Path(source)
    if not target_ext.startswith("."):
        target_ext = "." + target_ext
    folder = source.parent
    stem = source.stem

    candidate = folder / f"{stem}{target_ext}"
    if overwrite:
        return candidate

    index = 1
    while candidate.exists():
        candidate = folder / f"{stem} ({index}){target_ext}"
        index += 1
    return candidate


def _reserve_temp_path(folder: Path, suffix: str) -> Path:
    """在目标目录内申请一个尚不存在的临时文件名（靠近最终输出，便于原子替换）。"""
    fd, name = tempfile.mkstemp(prefix=".pdfconv_", suffix=suffix, dir=str(folder))
    os.close(fd)
    os.unlink(name)
    return Path(name)


# ---------------------------------------------------------------------------
# 文件校验
# ---------------------------------------------------------------------------

def _validate_source(source: Path, kind: ConversionType) -> None:
    if not source.exists():
        raise ConversionError("找不到源文件，它可能已被移动或删除。")
    if not source.is_file():
        raise ConversionError("所选路径不是文件。")
    try:
        if source.stat().st_size == 0:
            raise ConversionError("文件内容为空（0 字节），无法转换。")
    except OSError as exc:
        raise ConversionError("无法读取源文件，请检查文件权限。", str(exc)) from exc

    spec = KIND_SPECS[kind]
    if source.suffix.lower() not in spec.exts:
        supported = " / ".join(ext.upper().lstrip(".") for ext in spec.exts)
        raise ConversionError(
            f"文件类型与当前转换方式不匹配（{spec.label} 仅支持 {supported}）。"
        )


def _reject_encrypted_ooxml(source: Path) -> None:
    """加密的 OOXML 文件实际是 OLE 复合文档，提前拦截可避免 Office 弹出密码框。"""
    if source.suffix.lower() not in _OOXML_EXTS:
        return
    try:
        with open(source, "rb") as fh:
            head = fh.read(8)
    except OSError:
        return
    if head == _OLE_MAGIC:
        raise ConversionError("该文件已加密或受密码保护，请先解除密码保护后再转换。")


def _inspect_pdf(source: Path) -> tuple[int, int]:
    """返回 (页数, 可提取文字字符数)；加密或损坏的 PDF 抛出 ConversionError。"""
    try:
        import pymupdf
    except ImportError as exc:  # pragma: no cover
        raise ConversionError("缺少 PDF 解析组件，请重新安装程序依赖。", str(exc)) from exc

    try:
        doc = pymupdf.open(str(source))
    except Exception as exc:
        raise ConversionError(
            "无法打开 PDF 文件：文件可能已损坏，或并不是有效的 PDF 文档。",
            str(exc),
        ) from exc

    try:
        if getattr(doc, "needs_pass", False):
            raise ConversionError("该 PDF 已加密，请先解除密码保护后再转换。")
        pages = doc.page_count
        if pages <= 0:
            raise ConversionError("PDF 文件没有任何页面，无法转换。")
        chars = 0
        for page in doc:
            try:
                chars += len((page.get_text("text") or "").strip())
            except Exception:
                continue
        return pages, chars
    finally:
        doc.close()


def _validate_pdf_output(path: Path) -> int:
    try:
        import pymupdf
    except ImportError as exc:  # pragma: no cover
        raise ConversionError("缺少 PDF 解析组件，无法校验转换结果。", str(exc)) from exc

    if not path.exists() or path.stat().st_size == 0:
        raise ConversionError("转换引擎没有生成有效的 PDF 文件。")
    with open(path, "rb") as fh:
        if fh.read(5) != b"%PDF-":
            raise ConversionError("转换引擎输出的文件不是有效的 PDF。")
    try:
        with pymupdf.open(str(path)) as doc:
            pages = doc.page_count
    except Exception as exc:
        raise ConversionError("生成的 PDF 无法打开，转换未成功。", str(exc)) from exc
    if pages <= 0:
        raise ConversionError("生成的 PDF 没有任何页面，转换未成功。")
    return pages


def _validate_docx_output(path: Path) -> None:
    if not path.exists() or path.stat().st_size == 0:
        raise ConversionError("转换引擎没有生成有效的 Word 文件。")
    try:
        with zipfile.ZipFile(path) as zf:
            if "word/document.xml" not in zf.namelist():
                raise ConversionError("生成的 Word 文件结构不完整，转换未成功。")
    except zipfile.BadZipFile as exc:
        raise ConversionError("生成的 Word 文件无法打开，转换未成功。", str(exc)) from exc


# ---------------------------------------------------------------------------
# Office COM 引擎（一批文件共用同一个 Word / PowerPoint 进程）
# ---------------------------------------------------------------------------

def _com_detail(exc: BaseException) -> str:
    """把 pywin32 的 COM 异常整理成尽量有用的一行技术细节。"""
    detail = str(exc)
    excepinfo = getattr(exc, "excepinfo", None)
    if excepinfo and len(excepinfo) >= 3 and excepinfo[2]:
        detail = f"{detail} | {excepinfo[2]}"
    return detail[:600]


def _export_word_document(word, source: Path, target: Path) -> None:
    doc = None
    try:
        try:
            doc = word.Documents.Open(
                FileName=str(source),
                ConfirmConversions=False,
                ReadOnly=True,
                AddToRecentFiles=False,
                PasswordDocument="",
                PasswordTemplate="",
                Revert=False,
                WritePasswordDocument="",
                WritePasswordTemplate="",
                Format=0,
                Encoding=0,
                Visible=False,
                OpenAndRepair=False,
                DocumentDirection=0,
                NoEncodingDialog=True,
            )
        except Exception as exc:
            raise ConversionError(
                "Word 无法打开该文件：文件可能已损坏、受密码保护，或正在被其他程序独占。",
                _com_detail(exc),
            ) from exc

        try:
            doc.ExportAsFixedFormat(
                OutputFileName=str(target),
                ExportFormat=17,            # wdExportFormatPDF
                OpenAfterExport=False,
                OptimizeFor=0,              # wdExportOptimizeForPrint：打印级清晰度
                Range=0,                    # wdExportAllDocument
                From=1,
                To=1,
                Item=0,                     # wdExportDocumentContent
                IncludeDocProps=True,
                KeepIRM=True,
                CreateBookmarks=1,          # wdExportCreateHeadingBookmarks
                DocStructureTags=True,
                BitmapMissingFonts=True,
                UseISO19005_1=False,
            )
        except Exception as exc:
            raise ConversionError(
                "Word 导出 PDF 失败：文档可能包含无法渲染的内容，或输出目录不可写。",
                _com_detail(exc),
            ) from exc
    finally:
        if doc is not None:
            try:
                doc.Close(SaveChanges=0)
            except Exception:
                pass


def _export_ppt_presentation(ppt, source: Path, target: Path) -> None:
    pres = None
    try:
        try:
            # WithWindow=0 表示在后台打开，不打扰用户
            pres = ppt.Presentations.Open(
                str(source), ReadOnly=-1, Untitled=0, WithWindow=0
            )
        except Exception as exc:
            raise ConversionError(
                "PowerPoint 无法打开该文件：文件可能已损坏、受密码保护，或正在被其他程序独占。",
                _com_detail(exc),
            ) from exc

        try:
            # ppSaveAsPDF = 32；导出到临时路径，成功后再改名为最终文件
            pres.SaveAs(str(target), 32)
        except Exception as exc:
            raise ConversionError(
                "PowerPoint 导出 PDF 失败：演示文稿可能包含无法渲染的内容，或输出目录不可写。",
                _com_detail(exc),
            ) from exc
    finally:
        if pres is not None:
            try:
                pres.Close()
            except Exception:
                pass


class _OfficeEngine:
    """延迟启动的 Word / PowerPoint 自动化会话。

    同一批文件的转换共用一个 Office 进程：Office 冷启动需要十余秒，
    但打开进程后每个文件的转换通常不到 1 秒，批量转换因此快很多。
    """

    def __init__(self, kind: ConversionType):
        self.kind = kind
        self.app = None
        self._pythoncom = None
        self._com_initialized = False

    def start(self) -> None:
        try:
            import pythoncom
            import win32com.client
        except ImportError as exc:
            raise ConversionError(
                "缺少 Office 自动化组件（pywin32），请重新安装程序依赖。", str(exc)
            ) from exc

        try:
            pythoncom.CoInitialize()
            self._pythoncom = pythoncom
            self._com_initialized = True

            if self.kind is ConversionType.WORD_TO_PDF:
                app = win32com.client.DispatchEx("Word.Application")
                self.app = app
                try:
                    app.Visible = False
                    app.DisplayAlerts = 0      # wdAlertsNone：不弹任何提示框
                    app.ScreenUpdating = False
                    app.AutomationSecurity = 3  # 禁用宏
                except Exception:
                    pass
            else:
                app = win32com.client.DispatchEx("PowerPoint.Application")
                self.app = app
                try:
                    app.DisplayAlerts = 1      # ppAlertsNone：不弹提示框
                    app.AutomationSecurity = 3  # 禁用宏
                except Exception:
                    pass
        except ConversionError:
            self.close()
            raise
        except Exception as exc:
            self.close()
            program = "Microsoft Word" if self.kind is ConversionType.WORD_TO_PDF else "Microsoft PowerPoint"
            raise ConversionError(
                f"无法启动 {program}，请确认本机已安装并激活 Microsoft Office。",
                _com_detail(exc),
            ) from exc

    def convert(self, source: Path, target: Path) -> None:
        if self.app is None:
            raise ConversionError("Office 转换引擎未能启动。")
        if self.kind is ConversionType.WORD_TO_PDF:
            _export_word_document(self.app, source, target)
        else:
            _export_ppt_presentation(self.app, source, target)

    def close(self) -> None:
        app, self.app = self.app, None
        if app is not None:
            try:
                if self.kind is ConversionType.WORD_TO_PDF:
                    app.Quit(SaveChanges=0)
                else:
                    app.Quit()
            except Exception:
                pass
            del app
            gc.collect()
        if self._com_initialized and self._pythoncom is not None:
            try:
                self._pythoncom.CoUninitialize()
            except Exception:
                pass
        self._com_initialized = False


# ---------------------------------------------------------------------------
# PDF -> Word
# ---------------------------------------------------------------------------

def _convert_pdf_to_word(source: Path, target: Path, pages: int, text_chars: int) -> str:
    """使用 pdf2docx 还原版面，返回可能的提示信息（无提示时为空字符串）。"""
    try:
        with warnings.catch_warnings():
            # pdf2docx 内部仍在使用旧的 fitz 导入名，PyMuPDF 会发出 FutureWarning
            warnings.simplefilter("ignore", FutureWarning)
            from pdf2docx import Converter
    except ImportError as exc:  # pragma: no cover
        raise ConversionError(
            "缺少 PDF 转 Word 组件（pdf2docx），请重新安装程序依赖。", str(exc)
        ) from exc

    root_logger = logging.getLogger()
    old_level = root_logger.level
    # pdf2docx 会输出大量进度 INFO 与扫描件 WARNING；扫描件的提示由本模块统一给出
    if old_level == logging.NOTSET or old_level < logging.ERROR:
        root_logger.setLevel(logging.ERROR)

    cv = None
    try:
        cv = Converter(str(source))
        cv.convert(str(target))
    except ConversionError:
        raise
    except Exception as exc:
        raise ConversionError(
            "PDF 转 Word 失败：PDF 可能已损坏、受密码保护，或包含无法解析的版面。",
            str(exc)[:600],
        ) from exc
    finally:
        if cv is not None:
            try:
                cv.close()
            except Exception:
                pass
        root_logger.setLevel(old_level)

    if text_chars < pages * 10:
        return (
            "该 PDF 几乎没有可提取的文字，可能是扫描件或图片型 PDF；"
            "生成的 Word 以图片还原页面，文字无法编辑。"
        )
    return ""


# ---------------------------------------------------------------------------
# 单文件转换实现
# ---------------------------------------------------------------------------

def _convert_one(
    source: Path,
    kind: ConversionType,
    overwrite: bool,
    engine: Optional[_OfficeEngine] = None,
) -> ConversionResult:
    started = time.perf_counter()
    result = ConversionResult(source=source)

    def fail(message: str, detail: str = "") -> ConversionResult:
        result.ok = False
        result.message = message
        result.detail = detail
        result.duration = time.perf_counter() - started
        return result

    try:
        _validate_source(source, kind)
    except ConversionError as exc:
        return fail(exc.message, exc.detail)

    spec = KIND_SPECS[kind]
    target = resolve_output_path(source, spec.target_ext, overwrite=overwrite)

    try:
        tmp = _reserve_temp_path(target.parent, spec.target_ext)
    except OSError as exc:
        return fail(
            "无法在源文件所在文件夹写入输出文件：目录可能为只读，或当前账户没有写入权限。",
            str(exc),
        )

    try:
        if kind is ConversionType.PDF_TO_WORD:
            pages, text_chars = _inspect_pdf(source)
            result.pages = pages
            result.warning = _convert_pdf_to_word(source, tmp, pages, text_chars)
            _validate_docx_output(tmp)
        else:
            _reject_encrypted_ooxml(source)
            if engine is None:
                raise ConversionError("Office 转换引擎未能启动。")
            engine.convert(source, tmp)
            result.pages = _validate_pdf_output(tmp)

        # 非覆盖模式下，若转换期间恰好出现了同名文件，重新挑选一个不冲突的名字
        if not overwrite and target.exists():
            target = resolve_output_path(source, spec.target_ext, overwrite=False)
        try:
            os.replace(tmp, target)
        except PermissionError as exc:
            return fail(
                f"无法写入「{target.name}」：文件可能正被其他程序打开，或没有写入权限。",
                str(exc),
            )
        except OSError as exc:
            return fail(f"保存输出文件失败：{exc}", str(exc))

        result.ok = True
        result.output = target
        result.message = "转换成功"
        result.duration = time.perf_counter() - started
        return result
    except ConversionError as exc:
        return fail(exc.message, exc.detail)
    except Exception as exc:  # 最后一层保护：任何意外都不应让界面崩溃
        return fail(
            "转换过程中发生意外错误，请重试或换一个文件测试。",
            f"{type(exc).__name__}: {exc}"[:600],
        )
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


# ---------------------------------------------------------------------------
# 对外主接口
# ---------------------------------------------------------------------------

def convert_many(
    sources: Iterable[os.PathLike | str],
    kind: ConversionType,
    overwrite: bool = False,
    on_start: Optional[Callable[[int, Path], None]] = None,
    on_done: Optional[Callable[[int, ConversionResult], None]] = None,
) -> list[ConversionResult]:
    """批量转换若干个文件（同一转换类型）。

    ``on_start(index, source)`` 在每个文件开始转换前触发；
    ``on_done(index, result)`` 在每个文件结束后触发（成功或失败都会触发）。
    回调在工作线程中执行，GUI 调用方应只向线程安全队列投递消息。
    """
    if not isinstance(kind, ConversionType):
        kind = ConversionType(kind)
    # Office 的 Open 会用 Office 自己的工作目录解析相对路径，这里统一转成绝对路径
    paths = [Path(s).expanduser().resolve() for s in sources]
    results: list[ConversionResult] = []
    if not paths:
        return results

    engine: Optional[_OfficeEngine] = None
    engine_attempted = False
    engine_error: Optional[ConversionError] = None
    needs_office = kind is not ConversionType.PDF_TO_WORD

    try:
        for index, source in enumerate(paths):
            if on_start is not None:
                on_start(index, source)

            # 先做轻量校验：缺失、空文件、类型不匹配、加密的 OOXML 直接判失败，
            # 避免为了一个注定失败的文件去冷启动 Office（需要十余秒）。
            try:
                _validate_source(source, kind)
                if needs_office:
                    _reject_encrypted_ooxml(source)
                precheck_error = None
            except ConversionError as exc:
                precheck_error = exc

            if precheck_error is not None:
                res = ConversionResult(
                    source=source,
                    ok=False,
                    message=precheck_error.message,
                    detail=precheck_error.detail,
                )
            else:
                if needs_office and not engine_attempted:
                    engine_attempted = True
                    candidate = _OfficeEngine(kind)
                    try:
                        candidate.start()
                        engine = candidate
                    except ConversionError as exc:
                        engine_error = exc

                if engine_error is not None:
                    res = ConversionResult(
                        source=source,
                        ok=False,
                        message=engine_error.message,
                        detail=engine_error.detail,
                    )
                else:
                    res = _convert_one(source, kind, overwrite, engine)

            results.append(res)
            if on_done is not None:
                on_done(index, res)
    finally:
        if engine is not None:
            engine.close()
    return results


def convert_file(
    source: os.PathLike | str,
    kind: ConversionType,
    overwrite: bool = False,
) -> ConversionResult:
    """转换单个文件。

    无论成功还是失败都会返回 ``ConversionResult``，不向调用方抛业务异常；
    输出的临时文件只有在完整生成并通过校验后才会替换为最终文件，
    因此失败时不会留下半成品，也不会破坏已有的同名文件。
    """
    return convert_many([source], kind, overwrite=overwrite)[0]
