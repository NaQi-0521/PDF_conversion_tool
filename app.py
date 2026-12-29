# -*- coding: utf-8 -*-
"""PDF 转化神器 —— 程序入口（桌面图形界面）。

启动方式：
    双击「启动.bat」，或在项目目录执行：
        .venv\\Scripts\\python.exe app.py
"""

from __future__ import annotations

import os
import sys


def _ensure_std_streams() -> None:
    """用 pythonw.exe 启动时 stdout/stderr 为 None，先重定向到空设备，避免第三方库写日志报错。"""
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            try:
                setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
            except OSError:
                pass


_ensure_std_streams()

import ctypes  # noqa: E402
import logging  # noqa: E402
import tkinter as tk  # noqa: E402
from pathlib import Path  # noqa: E402


def _enable_dpi_awareness() -> None:
    """让界面在高分屏上保持清晰（必须在创建 Tk 根窗口之前调用）。"""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # PROCESS_SYSTEM_DPI_AWARE
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def main() -> int:
    _enable_dpi_awareness()

    root = tk.Tk()
    root.withdraw()

    from ui import theme as T
    from ui.main_window import MainWindow

    try:
        dpi = root.winfo_fpixels("1i")
    except tk.TclError:
        dpi = 96.0
    T.set_scale(max(1.0, float(dpi) / 96.0))

    assets = Path(__file__).resolve().parent / "assets"
    ico = assets / "app.ico"
    if ico.exists():
        try:
            root.iconbitmap(default=str(ico))
        except tk.TclError:
            pass

    # 第三方 PDF 解析库的 INFO 日志较多，只保留警告及以上
    logging.getLogger().setLevel(logging.WARNING)

    MainWindow(root)

    # 按屏幕可用空间自适应尺寸，并居中显示
    screen_w = root.winfo_screenwidth()
    screen_h = root.winfo_screenheight()
    width = min(T.sp(1120), max(T.sp(880), screen_w - T.sp(40)))
    height = min(T.sp(820), max(T.sp(620), screen_h - T.sp(56)))
    x = max(0, (screen_w - width) // 2)
    y = max(0, (screen_h - height) // 2 - T.sp(8))
    root.geometry(f"{width}x{height}+{x}+{y}")
    root.minsize(min(T.sp(1000), width), min(T.sp(680), height))
    root.deiconify()
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
