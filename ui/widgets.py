# -*- coding: utf-8 -*-
"""自绘界面控件：圆角按钮、转换类型卡片、圆角卡片、进度条、复选框等。"""

from __future__ import annotations

import tkinter as tk
from typing import Callable, Optional

from . import theme as T


# ---------------------------------------------------------------------------
# 基础绘图工具
# ---------------------------------------------------------------------------

def parent_bg(widget, fallback: str = T.BG) -> str:
    try:
        return widget.cget("bg")
    except Exception:
        return fallback


def round_rect(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    r: float,
    fill: str = "",
    outline: str = "",
    width: float = 1,
) -> list[int]:
    """在 Canvas 上绘制精确的圆角矩形，返回生成的图元 id 列表。"""
    r = max(0.0, min(float(r), (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    ids: list[int] = []
    if r <= 0:
        ids.append(
            canvas.create_rectangle(
                x1, y1, x2, y2, fill=fill or "", outline=outline or "",
                width=width if outline else 0,
            )
        )
        return ids

    d = 2 * r
    if fill:
        ids.append(canvas.create_rectangle(x1 + r, y1, x2 - r, y2, fill=fill, outline=fill, width=0))
        ids.append(canvas.create_rectangle(x1, y1 + r, x2, y2 - r, fill=fill, outline=fill, width=0))
        ids.append(canvas.create_arc(x1, y1, x1 + d, y1 + d, start=90, extent=90, style=tk.PIESLICE, fill=fill, outline=fill, width=1))
        ids.append(canvas.create_arc(x2 - d, y1, x2, y1 + d, start=0, extent=90, style=tk.PIESLICE, fill=fill, outline=fill, width=1))
        ids.append(canvas.create_arc(x2 - d, y2 - d, x2, y2, start=270, extent=90, style=tk.PIESLICE, fill=fill, outline=fill, width=1))
        ids.append(canvas.create_arc(x1, y2 - d, x1 + d, y2, start=180, extent=90, style=tk.PIESLICE, fill=fill, outline=fill, width=1))
    if outline and width > 0:
        ids.append(canvas.create_arc(x1, y1, x1 + d, y1 + d, start=90, extent=90, style=tk.ARC, outline=outline, width=width))
        ids.append(canvas.create_arc(x2 - d, y1, x2, y1 + d, start=0, extent=90, style=tk.ARC, outline=outline, width=width))
        ids.append(canvas.create_arc(x2 - d, y2 - d, x2, y2, start=270, extent=90, style=tk.ARC, outline=outline, width=width))
        ids.append(canvas.create_arc(x1, y2 - d, x1 + d, y2, start=180, extent=90, style=tk.ARC, outline=outline, width=width))
        ids.append(canvas.create_line(x1 + r, y1, x2 - r, y1, fill=outline, width=width))
        ids.append(canvas.create_line(x2, y1 + r, x2, y2 - r, fill=outline, width=width))
        ids.append(canvas.create_line(x2 - r, y2, x1 + r, y2, fill=outline, width=width))
        ids.append(canvas.create_line(x1, y2 - r, x1, y1 + r, fill=outline, width=width))
    return ids


def elide_text(text: str, font, max_width: float, mode: str = "middle") -> str:
    """按像素宽度截断文字；mode='middle' 保留首尾（适合文件名），'end' 保留开头。"""
    if max_width <= 0:
        return ""
    if font.measure(text) <= max_width:
        return text
    ell = "…"
    if font.measure(ell) > max_width:
        return ""
    if mode == "end":
        lo, hi = 0, len(text)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if font.measure(text[:mid] + ell) <= max_width:
                lo = mid
            else:
                hi = mid - 1
        return text[:lo].rstrip() + ell

    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        left = (mid + 1) // 2
        right = mid // 2
        cand = text[:left] + ell + (text[-right:] if right else "")
        if font.measure(cand) <= max_width:
            lo = mid
        else:
            hi = mid - 1
    left = (lo + 1) // 2
    right = lo // 2
    return text[:left] + ell + (text[-right:] if right else "")


def draw_check(canvas: tk.Canvas, cx: float, cy: float, size: float, color: str, width: float) -> None:
    """在 (cx, cy) 处画一个对勾，size 为对勾大致宽度。"""
    canvas.create_line(
        cx - size * 0.50, cy + size * 0.02,
        cx - size * 0.12, cy + size * 0.38,
        cx + size * 0.52, cy - size * 0.38,
        fill=color, width=width, capstyle=tk.ROUND, joinstyle=tk.ROUND,
    )


# ---------------------------------------------------------------------------
# 圆角按钮
# ---------------------------------------------------------------------------

class RoundedButton(tk.Canvas):
    STYLES = {
        "primary": dict(
            bg=T.PRIMARY, hover=T.PRIMARY_HOVER, active=T.PRIMARY_ACTIVE, fg=T.WHITE, border="",
            disabled_bg="#C6D4EC", disabled_fg=T.WHITE, disabled_border="",
        ),
        "secondary": dict(
            bg=T.WHITE, hover="#F6F9FF", active="#EDF3FF", fg=T.TEXT, border="#D6DFEC",
            disabled_bg="#F8FAFC", disabled_fg="#A9B6C8", disabled_border="#E8EDF5",
        ),
        "soft": dict(
            bg=T.PRIMARY_SOFT, hover=T.PRIMARY_SOFT_HOVER, active=T.PRIMARY_SOFT_ACTIVE,
            fg=T.PRIMARY, border="",
            disabled_bg="#F1F5F9", disabled_fg="#A9B6C8", disabled_border="",
        ),
        "ghost": dict(
            bg="", hover="#EAF1FF", active="#DCE8FF", fg=T.PRIMARY, border="",
            disabled_bg="", disabled_fg="#A9B6C8", disabled_border="",
        ),
        "muted": dict(
            bg="", hover="#EEF2F7", active="#E2E8F0", fg=T.TEXT_2, border="",
            disabled_bg="", disabled_fg="#B6C0CF", disabled_border="",
        ),
        "chip": dict(
            bg="#F1F5F9", hover="#E4EBF5", active="#D8E3F1", fg="#526077", border="",
            disabled_bg="#F5F7FA", disabled_fg="#B6C0CF", disabled_border="",
        ),
        "danger_soft": dict(
            bg=T.DANGER_SOFT, hover=T.DANGER_SOFT_HOVER, active="#F8CECE", fg=T.DANGER, border="",
            disabled_bg="#F8F1F1", disabled_fg="#C9A7A7", disabled_border="",
        ),
    }

    def __init__(
        self,
        master,
        text: str,
        command: Optional[Callable[[], None]] = None,
        *,
        style: str = "primary",
        width: int = 120,
        height: int = 40,
        radius: int = 10,
        icon: str = "",
        font_size: int = 10,
        bold: bool = True,
        bg: Optional[str] = None,
        icon_size: Optional[int] = None,
    ):
        self._canvas_bg = bg if bg is not None else parent_bg(master)
        self._req_w = T.sp(width)
        self._req_h = T.sp(height)
        super().__init__(
            master,
            width=self._req_w,
            height=self._req_h,
            bg=self._canvas_bg,
            highlightthickness=0,
            bd=0,
            takefocus=1,
            cursor="hand2",
        )
        self._text = text
        self._command = command
        self._style = self.STYLES.get(style, self.STYLES["primary"])
        self._radius = radius
        self._icon = icon
        self._icon_size = icon_size if icon_size is not None else font_size
        self._font_size = font_size
        self._bold = bold
        self._enabled = True
        self._hover = False
        self._pressed = False
        self._focused = False

        self.bind("<Configure>", lambda _e: self._draw())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Return>", lambda _e: self.invoke())
        self.bind("<space>", lambda _e: self.invoke())
        self.bind("<FocusIn>", self._on_focus_in)
        self.bind("<FocusOut>", self._on_focus_out)
        self._draw()

    # -- 对外方法 ---------------------------------------------------------
    def invoke(self) -> None:
        if self._enabled and self._command is not None:
            self._command()

    def set_enabled(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if self._enabled == enabled:
            return
        self._enabled = enabled
        self._hover = False
        self._pressed = False
        self.configure(cursor="hand2" if enabled else "")
        self._draw()

    def set_text(self, text: str) -> None:
        if text != self._text:
            self._text = text
            self._draw()

    # -- 事件 -------------------------------------------------------------
    def _on_enter(self, _e) -> None:
        if self._enabled:
            self._hover = True
            self._draw()

    def _on_leave(self, _e) -> None:
        self._hover = False
        self._pressed = False
        self._draw()

    def _on_press(self, _e) -> None:
        if not self._enabled:
            return
        self._pressed = True
        self._draw()

    def _on_release(self, e) -> None:
        if not self._enabled:
            return
        was_pressed = self._pressed
        self._pressed = False
        self._draw()
        if was_pressed and 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height():
            self.invoke()

    def _on_focus_in(self, _e) -> None:
        self._focused = True
        self._draw()

    def _on_focus_out(self, _e) -> None:
        self._focused = False
        self._draw()

    # -- 绘制 -------------------------------------------------------------
    def _draw(self) -> None:
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 1:
            w = self._req_w
        if h <= 1:
            h = self._req_h

        s = self._style
        if not self._enabled:
            fill = s["disabled_bg"] or self._canvas_bg
            fg = s["disabled_fg"]
            border = s["disabled_border"]
        elif self._pressed:
            fill = s["active"] or self._canvas_bg
            fg = s["fg"]
            border = s["border"]
        elif self._hover:
            fill = s["hover"] or self._canvas_bg
            fg = s["fg"]
            border = s["border"]
        else:
            fill = s["bg"] or self._canvas_bg
            fg = s["fg"]
            border = s["border"]

        inset = max(1, T.sp(1))
        round_rect(
            self, inset, inset, w - inset, h - inset, T.sp(self._radius),
            fill=fill, outline=border, width=max(1, T.sp(1)) if border else 0,
        )
        if self._focused and self._enabled:
            round_rect(
                self, inset + 1, inset + 1, w - inset - 1, h - inset - 1,
                max(2, T.sp(self._radius) - 1), fill="", outline=T.PRIMARY, width=1,
            )

        text_font = T.measure_font(self._font_size, self._bold)
        text_w = text_font.measure(self._text) if self._text else 0
        icon_font = None
        icon_w = 0
        gap = T.sp(6)
        if self._icon:
            icon_font = T.measure_font(self._icon_size, False, T.FONT_ICON)
            icon_w = icon_font.measure(self._icon)
        total_w = icon_w + (gap if icon_w and text_w else 0) + text_w
        x = (w - total_w) / 2.0
        cy = h / 2.0
        if icon_font is not None:
            self.create_text(x + icon_w / 2.0, cy + T.sp(0.5), text=self._icon, font=icon_font, fill=fg)
            x += icon_w + (gap if text_w else 0)
        if self._text:
            self.create_text(x, cy, text=self._text, font=text_font, fill=fg, anchor="w")


# ---------------------------------------------------------------------------
# 圆角卡片容器
# ---------------------------------------------------------------------------

class Card(tk.Canvas):
    """圆角卡片：Canvas 负责画圆角背景，内容放在 self.inner 里。"""

    def __init__(
        self,
        master,
        *,
        radius: int = 16,
        fill: str = T.WHITE,
        border: str = T.BORDER,
        parent: Optional[str] = None,
        **kwargs,
    ):
        self._canvas_bg = parent if parent is not None else parent_bg(master)
        super().__init__(master, highlightthickness=0, bd=0, bg=self._canvas_bg, **kwargs)
        self._radius = radius
        self._fill = fill
        self._border = border
        self._inset = int(radius * 0.38 * T.get_scale()) + 1
        self._bg_ids: list[int] = []
        self.inner = tk.Frame(self, bg=fill)
        self._win = self.create_window(self._inset, self._inset, window=self.inner, anchor="nw")
        self.bind("<Configure>", self._on_configure)

    def set_palette(self, fill: Optional[str] = None, border: Optional[str] = None) -> None:
        if fill is not None:
            self._fill = fill
            self.inner.configure(bg=fill)
        if border is not None:
            self._border = border
        self.event_generate("<Configure>")

    def _on_configure(self, event) -> None:
        w, h = event.width, event.height
        if w <= 2 or h <= 2:
            return
        for item in self._bg_ids:
            self.delete(item)
        bw = max(1, T.sp(1)) if self._border else 0
        ids = round_rect(
            self, bw / 2.0, bw / 2.0, w - bw / 2.0, h - bw / 2.0, T.sp(self._radius),
            fill=self._fill, outline=self._border, width=bw,
        )
        for item in ids:
            self.tag_lower(item)
        self._bg_ids = ids
        pad = self._inset
        self.coords(self._win, pad, pad)
        self.itemconfigure(
            self._win,
            width=max(1, w - 2 * pad),
            height=max(1, h - 2 * pad),
        )


# ---------------------------------------------------------------------------
# 转换类型选择卡片
# ---------------------------------------------------------------------------

class TypeCard(tk.Canvas):
    def __init__(
        self,
        master,
        kind,
        spec,
        command: Callable[[object], None],
        *,
        bg: Optional[str] = None,
    ):
        self._canvas_bg = bg if bg is not None else parent_bg(master)
        self._height = T.sp(104)
        super().__init__(
            master, width=1, height=self._height, bg=self._canvas_bg,
            highlightthickness=0, bd=0, cursor="hand2", takefocus=1,
        )
        self.kind = kind
        self.spec = spec
        self._command = command
        self._color, self._soft, self._badge = T.type_palette(kind)
        self._selected = False
        self._hover = False
        self._enabled = True
        self._focused = False

        self.bind("<Configure>", lambda _e: self._draw())
        self.bind("<Button-1>", self._on_click)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Return>", lambda _e: self._on_click(None))
        self.bind("<space>", lambda _e: self._on_click(None))
        self.bind("<FocusIn>", lambda _e: self._set_focus(True))
        self.bind("<FocusOut>", lambda _e: self._set_focus(False))
        self._draw()

    def _set_focus(self, value: bool) -> None:
        self._focused = value
        self._draw()

    def set_selected(self, selected: bool) -> None:
        selected = bool(selected)
        if self._selected != selected:
            self._selected = selected
            self._draw()

    def set_enabled(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if self._enabled == enabled:
            return
        self._enabled = enabled
        self._hover = False
        self.configure(cursor="hand2" if enabled else "")
        self._draw()

    def _on_click(self, _e) -> None:
        if self._enabled and self._command is not None:
            self._command(self.kind)

    def _on_enter(self, _e) -> None:
        if self._enabled:
            self._hover = True
            self._draw()

    def _on_leave(self, _e) -> None:
        self._hover = False
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 1:
            w = T.sp(320)
        if h <= 1:
            h = self._height
        selected = self._selected
        hover = self._hover and self._enabled

        if not self._enabled:
            fill = T.WHITE if not selected else "#F5F9FF"
            border = T.PRIMARY if selected else T.BORDER
        elif selected:
            fill = "#F5F9FF"
            border = T.PRIMARY
        elif hover:
            fill = "#FAFCFF"
            border = "#B9CFF6"
        else:
            fill = T.WHITE
            border = T.BORDER

        bw = T.sp(2) if selected else max(1, T.sp(1))
        round_rect(
            self, bw / 2.0, bw / 2.0, w - bw / 2.0, h - bw / 2.0, T.sp(15),
            fill=fill, outline=border, width=bw,
        )

        # 左侧类型图标块
        tile = T.sp(46)
        tx = T.sp(16)
        ty = (h - tile) / 2.0
        round_rect(self, tx, ty, tx + tile, ty + tile, T.sp(12), fill=self._soft, outline="", width=0)
        badge_font = T.measure_font(12 if len(self._badge) == 1 else 9, True, T.FONT_LATIN)
        self.create_text(tx + tile / 2.0, ty + tile / 2.0 - T.sp(0.5), text=self._badge, font=badge_font, fill=self._color)

        # 标题与说明
        text_x = tx + tile + T.sp(13)
        radio_cx = w - T.sp(25)
        avail = max(T.sp(40), radio_cx - T.sp(18) - text_x)
        title_font = T.measure_font(11, True)
        sub_font = T.measure_font(9, False)
        title = elide_text(self.spec.label, title_font, avail, "end")
        sub = elide_text(self.spec.description, sub_font, avail, "end")
        title_color = T.TEXT if self._enabled else T.TEXT_3
        sub_color = T.TEXT_3
        if not self._enabled:
            sub_color = "#AAB5C5"
        self.create_text(text_x, h / 2.0 - T.sp(10), text=title, font=title_font, fill=title_color, anchor="w")
        self.create_text(text_x, h / 2.0 + T.sp(12), text=sub, font=sub_font, fill=sub_color, anchor="w")

        # 右上角单选圆点
        cy = T.sp(26)
        r = T.sp(10)
        if selected:
            self.create_oval(radio_cx - r, cy - r, radio_cx + r, cy + r, fill=T.PRIMARY, outline=T.PRIMARY, width=0)
            draw_check(self, radio_cx, cy, T.sp(9), T.WHITE, max(1, T.sp(2)))
        else:
            outline = "#B7C5D8" if self._enabled else "#D5DDE8"
            self.create_oval(radio_cx - r, cy - r, radio_cx + r, cy + r, fill=T.WHITE, outline=outline, width=max(1, T.sp(1.5)))

        if self._focused and self._enabled:
            round_rect(self, T.sp(5), T.sp(5), w - T.sp(5), h - T.sp(5), T.sp(11), fill="", outline="#93B4F5", width=1)


# ---------------------------------------------------------------------------
# 进度条
# ---------------------------------------------------------------------------

class ProgressBar(tk.Canvas):
    def __init__(self, master, *, height: int = 8, bg: Optional[str] = None):
        self._canvas_bg = bg if bg is not None else parent_bg(master)
        self._bar_h = T.sp(height)
        super().__init__(
            master, height=self._bar_h, bg=self._canvas_bg, highlightthickness=0, bd=0,
        )
        self._value = 0.0
        self._color = T.PRIMARY
        self.bind("<Configure>", lambda _e: self._draw())

    def set(self, value: float, color: Optional[str] = None) -> None:
        self._value = max(0.0, min(1.0, float(value)))
        if color is not None:
            self._color = color
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 1:
            return
        if h <= 1:
            h = self._bar_h
        r = h / 2.0
        round_rect(self, 0, 0, w, h, r, fill="#E6ECF6", outline="", width=0)
        if self._value <= 0:
            return
        fill_w = max(r * 2, (w - 2) * self._value)
        if self._value >= 0.999:
            fill_w = w
        round_rect(self, 0, 0, fill_w, h, r, fill=self._color, outline="", width=0)

    def set_color(self, color: str) -> None:
        self._color = color
        self._draw()


# ---------------------------------------------------------------------------
# 复选框
# ---------------------------------------------------------------------------

class CheckBox(tk.Frame):
    def __init__(
        self,
        master,
        text: str,
        variable: tk.BooleanVar,
        command: Optional[Callable[[], None]] = None,
        *,
        font_size: int = 9,
        bg: Optional[str] = None,
    ):
        self._bg = bg if bg is not None else parent_bg(master)
        super().__init__(master, bg=self._bg, cursor="hand2", takefocus=1)
        self.variable = variable
        self._command = command
        self._text = text
        self._font_size = font_size
        self._enabled = True
        self._hover = False
        self._focused = False

        self.box = tk.Canvas(self, width=T.sp(18), height=T.sp(18), bg=self._bg, highlightthickness=0, bd=0, cursor="hand2")
        self.box.pack(side=tk.LEFT)
        self.label = tk.Label(
            self, text=text, bg=self._bg, fg=T.TEXT_2,
            font=T.ui_font(font_size), cursor="hand2", padx=T.sp(7),
        )
        self.label.pack(side=tk.LEFT)

        for widget in (self, self.box, self.label):
            widget.bind("<Button-1>", self._toggle)
            widget.bind("<Enter>", self._on_enter)
            widget.bind("<Leave>", self._on_leave)
        self.bind("<Return>", self._toggle)
        self.bind("<space>", self._toggle)
        self.bind("<FocusIn>", lambda _e: self._set_focus(True))
        self.bind("<FocusOut>", lambda _e: self._set_focus(False))
        self._trace = self.variable.trace_add("write", lambda *_: self._draw())
        self._draw()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)
        self.configure(cursor="hand2" if self._enabled else "")
        self.box.configure(cursor="hand2" if self._enabled else "")
        self.label.configure(
            cursor="hand2" if self._enabled else "",
            fg=T.TEXT_2 if self._enabled else "#A9B6C8",
        )
        self._draw()

    def _set_focus(self, value: bool) -> None:
        self._focused = value
        self._draw()

    def _toggle(self, _e=None) -> None:
        if not self._enabled:
            return
        self.variable.set(not self.variable.get())
        if self._command is not None:
            self._command()

    def _on_enter(self, _e) -> None:
        if self._enabled:
            self._hover = True
            self._draw()

    def _on_leave(self, _e) -> None:
        self._hover = False
        self._draw()

    def _draw(self) -> None:
        self.box.delete("all")
        size = T.sp(18)
        checked = bool(self.variable.get())
        inset = max(1, T.sp(1))
        if checked:
            fill = T.PRIMARY if self._enabled else "#A9C1EE"
            outline = fill
        else:
            fill = "#F8FAFF" if (self._hover and self._enabled) else T.WHITE
            outline = "#9DB9EE" if (self._hover and self._enabled) else ("#C7D2E2" if self._enabled else "#DCE3EC")
        round_rect(self.box, inset, inset, size - inset, size - inset, T.sp(5), fill=fill, outline=outline, width=max(1, T.sp(1.2)))
        if checked:
            draw_check(self.box, size / 2.0, size / 2.0, T.sp(10), T.WHITE, max(1, T.sp(2)))
        if self._focused and self._enabled:
            round_rect(self.box, 0, 0, size, size, T.sp(6), fill="", outline="#93B4F5", width=1)


# ---------------------------------------------------------------------------
# 空状态插画
# ---------------------------------------------------------------------------

class EmptyState(tk.Canvas):
    def __init__(self, master, *, bg: str = T.WHITE, width: int = 560, height: int = 166):
        super().__init__(
            master, width=T.sp(width), height=T.sp(height), bg=bg,
            highlightthickness=0, bd=0,
        )
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        w = T.sp(560)
        cx = w / 2.0
        # 中央圆形底 + 三张文档小卡片
        cy = T.sp(46)
        self.create_oval(cx - T.sp(42), cy - T.sp(42), cx + T.sp(42), cy + T.sp(42), fill="#F0F6FF", outline="#DFEBFF", width=max(1, T.sp(1)))

        def doc(x, y, color, soft, label, label_size):
            size = T.sp(40)
            # 以中心为原点旋转的圆角纸片
            self.create_polygon(
                x - size / 2 + T.sp(4), y - size / 2 + T.sp(4),
                x + size / 2 + T.sp(4), y - size / 2 + T.sp(4),
                x + size / 2 + T.sp(4), y + size / 2 + T.sp(4),
                x - size / 2 + T.sp(4), y + size / 2 + T.sp(4),
                fill="#DCE7F8", outline="",
            )
            round_rect(self, x - size / 2, y - size / 2, x + size / 2, y + size / 2, T.sp(9), fill="#FFFFFF", outline="#E1E9F4", width=max(1, T.sp(1)))
            round_rect(self, x - size / 2 + T.sp(5), y - size / 2 + T.sp(5), x + size / 2 - T.sp(5), y + size / 2 - T.sp(5), T.sp(6), fill=soft, outline="", width=0)
            self.create_text(x, y - T.sp(0.5), text=label, font=T.measure_font(label_size, True, T.FONT_LATIN), fill=color)

        doc(cx - T.sp(44), cy + T.sp(4), T.TYPE_WORD[0], T.TYPE_WORD[1], "W", 11)
        doc(cx + T.sp(44), cy + T.sp(4), T.TYPE_PPT[0], T.TYPE_PPT[1], "P", 11)
        doc(cx, cy - T.sp(3), T.TYPE_PDF[0], T.TYPE_PDF[1], "PDF", 9)

        # 小箭头点缀
        self.create_line(cx - T.sp(21), cy + T.sp(21), cx - T.sp(6), cy + T.sp(27), fill="#B8CDF4", width=max(1, T.sp(2)), arrow=tk.LAST, arrowshape=(T.sp(6), T.sp(6), T.sp(3)))
        self.create_line(cx + T.sp(21), cy + T.sp(21), cx + T.sp(6), cy + T.sp(27), fill="#B8CDF4", width=max(1, T.sp(2)), arrow=tk.LAST, arrowshape=(T.sp(6), T.sp(6), T.sp(3)))

        self.create_text(cx, T.sp(110), text="还没有待转换的文件", font=T.measure_font(11, True), fill=T.TEXT)
        self.create_text(
            cx, T.sp(136),
            text="点击右上角「导入文件」，可一次选择多个 Word、PPT 或 PDF 文档",
            font=T.measure_font(9, False), fill=T.TEXT_3,
        )
