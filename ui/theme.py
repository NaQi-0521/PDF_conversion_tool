# -*- coding: utf-8 -*-
"""界面主题：颜色、字体与高 DPI 缩放工具。"""

from __future__ import annotations

import tkinter.font as tkfont

# 字体
FONT_UI = "Microsoft YaHei UI"
FONT_LATIN = "Segoe UI"
FONT_ICON = "Segoe MDL2 Assets"
FONT_SYMBOL = "Segoe UI Symbol"

# 基础色板
BG = "#F3F6FB"
WHITE = "#FFFFFF"
BORDER = "#E2E8F2"
BORDER_SOFT = "#EEF2F7"
TEXT = "#0F172A"
TEXT_2 = "#475569"
TEXT_3 = "#8794A7"

PRIMARY = "#2563EB"
PRIMARY_HOVER = "#1D4ED8"
PRIMARY_ACTIVE = "#1E40AF"
PRIMARY_SOFT = "#EAF2FF"
PRIMARY_SOFT_HOVER = "#DCE9FF"
PRIMARY_SOFT_ACTIVE = "#CFE0FF"

SUCCESS = "#15803D"
SUCCESS_SOFT = "#E8F7EE"
DANGER = "#DC2626"
DANGER_SOFT = "#FDECEC"
DANGER_SOFT_HOVER = "#FBDDDD"
WARN = "#C2740C"
WARN_SOFT = "#FFF4E3"

# 文件类型配色：(主色, 浅底色, 角标文字)
TYPE_WORD = ("#2563EB", "#E8F0FF", "W")
TYPE_PPT = ("#EA580C", "#FFF0E4", "P")
TYPE_PDF = ("#DC2626", "#FDECEC", "PDF")
TYPE_UNKNOWN = ("#64748B", "#EEF2F7", "?")

_SCALE = 1.0


def set_scale(value: float) -> None:
    """由 app.py 在创建 Tk 根窗口后调用（物理 DPI / 96）。"""
    global _SCALE
    _SCALE = max(1.0, float(value))


def get_scale() -> float:
    return _SCALE


def sp(value: float) -> int:
    """把按 96 DPI 设计的像素尺寸换算为当前 DPI 下的实际像素。"""
    return int(round(value * _SCALE))


def ui_font(size: int = 10, bold: bool = False, family: str = FONT_UI) -> tuple:
    return (family, size, "bold") if bold else (family, size)


_FONT_CACHE: dict[tuple, tkfont.Font] = {}


def measure_font(size: int = 10, bold: bool = False, family: str = FONT_UI) -> tkfont.Font:
    """返回可复用的 tkfont.Font，用于精确测量文字像素宽度。"""
    key = (family, size, bold)
    font = _FONT_CACHE.get(key)
    if font is None:
        font = tkfont.Font(family=family, size=size, weight="bold" if bold else "normal")
        _FONT_CACHE[key] = font
    return font


def format_size(num_bytes: int) -> str:
    value = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.1f} {unit}"
        value /= 1024.0
    return f"{value:.1f} GB"


def type_palette(kind) -> tuple[str, str, str]:
    """根据转换类型返回 (主色, 浅底色, 角标文字)。"""
    from converter import ConversionType

    if kind is ConversionType.WORD_TO_PDF:
        return TYPE_WORD
    if kind is ConversionType.PPT_TO_PDF:
        return TYPE_PPT
    if kind is ConversionType.PDF_TO_WORD:
        return TYPE_PDF
    return TYPE_UNKNOWN
