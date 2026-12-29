# -*- coding: utf-8 -*-
"""PDF 转化神器 —— 主界面。"""

from __future__ import annotations

import os
import queue
import threading
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from converter import (
    KIND_SPECS,
    ConversionResult,
    ConversionType,
    all_supported_pattern,
    convert_many,
    infer_kind,
)

from . import theme as T
from .widgets import (
    Card,
    CheckBox,
    EmptyState,
    ProgressBar,
    RoundedButton,
    TypeCard,
    elide_text,
    round_rect,
)

TYPE_ORDER = (
    ConversionType.WORD_TO_PDF,
    ConversionType.PPT_TO_PDF,
    ConversionType.PDF_TO_WORD,
)


# ---------------------------------------------------------------------------
# 数据模型
# ---------------------------------------------------------------------------

@dataclass
class FileItem:
    uid: int
    path: Path
    kind: Optional[ConversionType]
    state: str = "idle"          # idle / pending / incompatible / queued / running / done / failed
    message: str = ""
    detail: str = ""
    warning: str = ""
    output: Optional[Path] = None
    pages: Optional[int] = None
    row: Optional["FileRow"] = None


# ---------------------------------------------------------------------------
# 文件行
# ---------------------------------------------------------------------------

class FileRow(tk.Frame):
    """文件列表中的一行：类型角标 + 文件名/路径 + 状态 + 操作按钮。"""

    def __init__(self, master, item: FileItem, on_action):
        super().__init__(master, bg=T.WHITE, height=T.sp(63), width=1)
        self.pack_propagate(False)
        self.item = item
        self._on_action = on_action
        self._action_btn: Optional[RoundedButton] = None

        self._body = tk.Frame(self, bg=T.WHITE)
        self._body.pack(fill=tk.BOTH, expand=True)
        self._sep = tk.Frame(self, bg=T.BORDER_SOFT, height=1)
        self._sep.pack(fill=tk.X, padx=(T.sp(66), T.sp(14)))

        self._body.grid_rowconfigure(0, weight=1)
        self._body.grid_columnconfigure(1, weight=1)

        # 左侧类型角标
        color, soft, badge = T.type_palette(item.kind)
        self.tile = tk.Canvas(
            self._body, width=T.sp(40), height=T.sp(40), bg=T.WHITE,
            highlightthickness=0, bd=0,
        )
        self.tile.grid(row=0, column=0, padx=(T.sp(12), T.sp(10)), pady=T.sp(10))
        round_rect(self.tile, 0, 0, T.sp(40), T.sp(40), T.sp(10), fill=soft, outline="", width=0)
        badge_font = T.measure_font(13 if len(badge) == 1 else 9, True, T.FONT_LATIN)
        self.tile.create_text(T.sp(20), T.sp(19.5), text=badge, font=badge_font, fill=color)

        # 中间文件名与路径
        self._text_frame = tk.Frame(self._body, bg=T.WHITE)
        self._text_frame.grid(row=0, column=1, sticky="ew")
        self._name_font = T.measure_font(10, False)
        self._path_font = T.measure_font(9, False)
        self.name_label = tk.Label(
            self._text_frame, text="", bg=T.WHITE, fg=T.TEXT,
            font=self._name_font, anchor="w", justify="left",
        )
        self.name_label.pack(anchor="w", pady=(T.sp(10), 0))
        try:
            size_text = T.format_size(item.path.stat().st_size)
        except OSError:
            size_text = "大小未知"
        self._full_path_text = f"{item.path.parent}  ·  {size_text}"
        self.path_label = tk.Label(
            self._text_frame, text="", bg=T.WHITE, fg=T.TEXT_3,
            font=self._path_font, anchor="w", justify="left",
        )
        self.path_label.pack(anchor="w", pady=(T.sp(2), 0))

        # 状态文字
        self.status_label = tk.Label(
            self._body, text="", bg=T.WHITE, fg=T.TEXT_3,
            font=T.ui_font(9, False), anchor="e",
        )
        self.status_label.grid(row=0, column=2, sticky="e", padx=(T.sp(8), T.sp(4)))

        # 操作按钮容器（固定宽度，保证各行状态对齐）
        self._action_holder = tk.Frame(self._body, bg=T.WHITE, width=T.sp(84), height=T.sp(30))
        self._action_holder.grid(row=0, column=3, padx=(T.sp(4), T.sp(14)))
        self._action_holder.grid_propagate(False)
        self._action_holder.pack_propagate(False)

        self._body.bind("<Configure>", self._on_body_configure)

    def _on_body_configure(self, _e=None) -> None:
        self._update_elide()

    def _update_elide(self) -> None:
        try:
            w = self._body.winfo_width()
        except tk.TclError:
            return
        if w <= 1:
            return
        try:
            status_w = self.status_label.winfo_reqwidth()
        except tk.TclError:
            status_w = 0
        holder_w = T.sp(84)
        used = (
            T.sp(12) + T.sp(40) + T.sp(10)      # 角标及其左右间距
            + T.sp(8) + status_w + T.sp(4)      # 状态
            + T.sp(4) + holder_w + T.sp(14)     # 操作区
        )
        avail = max(T.sp(70), w - used)
        self.name_label.configure(text=elide_text(self.item.path.name, self._name_font, avail, "middle"))
        self.path_label.configure(text=elide_text(self._full_path_text, self._path_font, avail, "middle"))

    def set_status(
        self,
        text: str,
        color: str,
        action_text: Optional[str] = None,
        action_kind: Optional[str] = None,
    ) -> None:
        self.status_label.configure(text=text, fg=color)

        if self._action_btn is not None:
            try:
                self._action_btn.destroy()
            except tk.TclError:
                pass
            self._action_btn = None

        if action_text and action_kind:
            style_map = {"open": "soft", "error": "danger_soft", "remove": "chip"}
            width = 78 if len(action_text) >= 4 else 56
            btn = RoundedButton(
                self._action_holder,
                action_text,
                command=lambda k=action_kind: self._on_action(self.item, k),
                style=style_map.get(action_kind, "muted"),
                width=width,
                height=28,
                radius=8,
                font_size=9,
                bold=False,
                bg=T.WHITE,
            )
            btn.pack(expand=True)
            self._action_btn = btn

        # 状态文字变化后列宽可能变化，下一帧重新计算省略宽度
        self.after_idle(self._update_elide)


# ---------------------------------------------------------------------------
# 顶部渐变标题栏
# ---------------------------------------------------------------------------

class Header(tk.Canvas):
    def __init__(self, master, logo_img=None):
        self._h = T.sp(120)
        super().__init__(master, height=self._h, bg="#0B1B42", highlightthickness=0, bd=0)
        self._logo = logo_img
        self.bind("<Configure>", lambda e: self._draw(e.width, e.height))

    def _draw(self, w: int, h: int) -> None:
        if w <= 10 or h <= 10:
            return
        self.delete("all")

        # 横向三段渐变：深海军蓝 -> 宝蓝 -> 亮蓝
        c1, c2, c3 = (9, 23, 56), (24, 60, 164), (37, 99, 235)
        for x in range(w):
            t = x / max(1, w - 1)
            if t < 0.55:
                k = t / 0.55
                col = tuple(int(c1[i] + (c2[i] - c1[i]) * k) for i in range(3))
            else:
                k = (t - 0.55) / 0.45
                col = tuple(int(c2[i] + (c3[i] - c2[i]) * k) for i in range(3))
            self.create_line(x, 0, x, h, fill="#%02X%02X%02X" % col)

        # 右侧装饰圆环
        cx, cy = w - T.sp(70), T.sp(2)
        for radius, color in ((114, "#3460C6"), (166, "#3A68D2"), (218, "#4273DE")):
            rr = T.sp(radius)
            self.create_oval(cx - rr, cy - rr, cx + rr, cy + rr, outline=color, width=max(1, T.sp(1)))
        cx2, cy2, rr = T.sp(10), h + T.sp(30), T.sp(92)
        self.create_oval(cx2 - rr, cy2 - rr, cx2 + rr, cy2 + rr, outline="#2C50AE", width=max(1, T.sp(1)))

        # 左侧 Logo 白色描边底座
        tile = T.sp(62)
        x0 = T.sp(34)
        y0 = (h - tile) / 2.0
        round_rect(self, x0, y0, x0 + tile, y0 + tile, T.sp(17), fill="#FFFFFF", outline="", width=0)
        if self._logo is not None:
            self.create_image(x0 + tile / 2.0, y0 + tile / 2.0, image=self._logo)
        else:
            self.create_text(
                x0 + tile / 2.0, y0 + tile / 2.0, text="PDF",
                font=T.measure_font(13, True, T.FONT_LATIN), fill="#1D4ED8",
            )

        # 标题与副标题
        title_x = x0 + tile + T.sp(18)
        self.create_text(
            title_x, h / 2.0 - T.sp(18), text="PDF 转化神器",
            font=T.measure_font(23, True), fill="#FFFFFF", anchor="w",
        )
        self.create_text(
            title_x + T.sp(1), h / 2.0 + T.sp(21),
            text="Word、PPT 与 PDF 一键互转，输出到源文件所在文件夹",
            font=T.measure_font(10, False), fill="#C9D8FB", anchor="w",
        )

        # 右侧胶囊标签
        pill_font = T.measure_font(9, True)
        pill_text = "本地处理 · 文件不上传"
        tw = pill_font.measure(pill_text)
        ph = T.sp(34)
        pw = tw + T.sp(44)
        px2 = w - T.sp(32)
        px1 = px2 - pw
        py1 = (h - ph) / 2.0
        round_rect(self, px1, py1, px2, py1 + ph, ph / 2.0, fill="#FFFFFF", outline="", width=0)
        dot = T.sp(4)
        self.create_oval(
            px1 + T.sp(15), py1 + ph / 2.0 - dot, px1 + T.sp(15) + 2 * dot, py1 + ph / 2.0 + dot,
            fill="#22C55E", outline="",
        )
        self.create_text(
            px1 + T.sp(29), py1 + ph / 2.0 + T.sp(0.5), text=pill_text,
            font=pill_font, fill="#1D4ED8", anchor="w",
        )


# ---------------------------------------------------------------------------
# 主窗口
# ---------------------------------------------------------------------------

class MainWindow:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("PDF 转化神器")
        self.root.configure(bg=T.BG)

        self.items: list[FileItem] = []
        self._next_uid = 1
        self.selected_type: Optional[ConversionType] = None
        self.overwrite_var = tk.BooleanVar(value=False)
        self.running = False
        self.running_kind: Optional[ConversionType] = None
        self.last_output: Optional[Path] = None
        self.outputs: list[Path] = []

        default_dir = Path.home() / "Documents"
        self._last_dir = default_dir if default_dir.exists() else Path.home()

        self._queue: Optional[queue.Queue] = None
        self._worker_error = ""
        self._run_total = 0
        self._run_processed = 0
        self._run_failed: list[tuple[Path, str, str]] = []
        self._run_warnings: list[tuple[Path, str]] = []
        self._closing = False

        self._logo_img = self._load_logo(T.sp(48))

        self._build_ui()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.bind("<Control-o>", lambda _e: self._import_files())
        self.root.bind("<Control-O>", lambda _e: self._import_files())
        self.root.bind("<MouseWheel>", self._on_mousewheel)

        self._update_type_cards()
        self._update_type_hint()
        self._update_controls()
        self._refresh_idle_hint()

    # ------------------------------------------------------------------
    # 资源
    # ------------------------------------------------------------------
    def _load_logo(self, size: int):
        path = Path(__file__).resolve().parent.parent / "assets" / "app.png"
        if not path.exists():
            return None
        try:
            from PIL import Image, ImageTk

            img = Image.open(path).convert("RGBA").resize((size, size), Image.LANCZOS)
            return ImageTk.PhotoImage(img)
        except Exception:
            return None

    # ------------------------------------------------------------------
    # 界面构建
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        self.header = Header(self.root, self._logo_img)
        self.header.pack(fill=tk.X)

        self.body = tk.Frame(self.root, bg=T.BG)
        self.body.pack(fill=tk.BOTH, expand=True, padx=T.sp(32), pady=(T.sp(12), T.sp(8)))

        # 底部说明（最先 pack 到底部）
        tk.Label(
            self.body,
            text="需要本机已安装 Microsoft Office（Word / PowerPoint） · 所有转换均在本机完成，文件不会上传",
            bg=T.BG, fg=T.TEXT_3, font=T.ui_font(9),
        ).pack(side=tk.BOTTOM, pady=(T.sp(8), 0))

        # 操作栏
        self.action_card = Card(
            self.body, height=T.sp(84), radius=16, fill=T.WHITE, border=T.BORDER, parent=T.BG,
        )
        self.action_card.pack(side=tk.BOTTOM, fill=tk.X, pady=(T.sp(10), 0))
        self._build_action_bar(self.action_card.inner)

        # 主内容区
        self.main = tk.Frame(self.body, bg=T.BG)
        self.main.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self._build_step1()
        self._build_step2()

    def _section_header(self, parent, number: int, title: str) -> tk.Frame:
        head = tk.Frame(parent, bg=T.BG)
        circle = tk.Canvas(
            head, width=T.sp(24), height=T.sp(24), bg=T.BG, highlightthickness=0, bd=0,
        )
        circle.pack(side=tk.LEFT)
        circle.create_oval(0, 0, T.sp(24), T.sp(24), fill="#E3EDFF", outline="")
        circle.create_text(
            T.sp(12), T.sp(11.5), text=str(number),
            font=T.measure_font(9, True, T.FONT_LATIN), fill=T.PRIMARY,
        )
        tk.Label(
            head, text=title, bg=T.BG, fg=T.TEXT, font=T.ui_font(11, True),
        ).pack(side=tk.LEFT, padx=(T.sp(9), 0))
        return head

    def _build_step1(self) -> None:
        head = self._section_header(self.main, 1, "导入待转换文件")
        head.pack(fill=tk.X)
        self.count_label = tk.Label(
            head, text="0 个文件", bg="#E8F1FF", fg=T.PRIMARY,
            font=T.ui_font(9), padx=T.sp(8), pady=T.sp(2),
        )
        self.count_label.pack(side=tk.LEFT, padx=(T.sp(10), 0))

        right = tk.Frame(head, bg=T.BG)
        right.pack(side=tk.RIGHT)
        self.import_btn = RoundedButton(
            right, "导入文件", command=self._import_files, style="primary",
            width=112, height=34, radius=9, icon="\uE710", font_size=9, bg=T.BG,
        )
        self.import_btn.pack(side=tk.RIGHT)
        self.clear_btn = RoundedButton(
            right, "清空列表", command=self._clear_all, style="muted",
            width=98, height=34, radius=9, icon="\uE74D", font_size=9, bg=T.BG,
        )
        self.clear_btn.pack(side=tk.RIGHT, padx=(0, T.sp(6)))

        # 文件列表卡片
        self.file_card = Card(
            self.main, height=T.sp(140), radius=16, fill=T.WHITE, border=T.BORDER, parent=T.BG,
        )
        self.file_card.pack(fill=tk.BOTH, expand=True, pady=(T.sp(8), 0))

        self.list_wrap = tk.Frame(self.file_card.inner, bg=T.WHITE)
        self.list_wrap.pack(fill=tk.BOTH, expand=True)
        self.list_wrap.grid_rowconfigure(0, weight=1)
        self.list_wrap.grid_columnconfigure(0, weight=1)

        self.list_canvas = tk.Canvas(
            self.list_wrap, bg=T.WHITE, highlightthickness=0, bd=0, yscrollincrement=T.sp(20),
        )
        self.list_canvas.grid(row=0, column=0, sticky="nsew")

        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        try:
            style.configure(
                "Thin.Vertical.TScrollbar",
                gripcount=0,
                background="#CBD5E1",
                darkcolor="#CBD5E1",
                lightcolor="#CBD5E1",
                troughcolor="#FFFFFF",
                bordercolor="#FFFFFF",
                relief="flat",
                arrowsize=T.sp(9),
                width=T.sp(8),
            )
            style.map(
                "Thin.Vertical.TScrollbar",
                background=[("active", "#94A3B8"), ("pressed", "#94A3B8")],
            )
            # 去掉两端箭头，只保留细长的滑块
            style.layout(
                "Thin.Vertical.TScrollbar",
                [
                    (
                        "Vertical.Scrollbar.trough",
                        {
                            "sticky": "ns",
                            "children": [
                                ("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"}),
                            ],
                        },
                    )
                ],
            )
        except tk.TclError:
            pass
        self.scrollbar = ttk.Scrollbar(
            self.list_wrap, orient=tk.VERTICAL, command=self.list_canvas.yview,
            style="Thin.Vertical.TScrollbar",
        )
        self.scrollbar.grid(row=0, column=1, sticky="ns")
        self.scrollbar.grid_remove()

        self.rows_frame = tk.Frame(self.list_canvas, bg=T.WHITE)
        self.rows_window = self.list_canvas.create_window(0, 0, window=self.rows_frame, anchor="nw")
        self.list_canvas.configure(yscrollcommand=self.scrollbar.set)
        self.rows_frame.bind("<Configure>", self._on_rows_configure)
        self.list_canvas.bind("<Configure>", self._on_list_configure)

        self.empty_state = EmptyState(self.list_wrap, bg=T.WHITE)
        self.empty_state.place(relx=0.5, rely=0.5, anchor="center")
        tk.Misc.lift(self.empty_state)

    def _build_step2(self) -> None:
        head = self._section_header(self.main, 2, "选择转换类型")
        head.pack(fill=tk.X, pady=(T.sp(12), 0))
        self.type_hint = tk.Label(
            head, text="", bg=T.BG, fg=T.TEXT_3, font=T.ui_font(9),
        )
        self.type_hint.pack(side=tk.RIGHT)

        self.type_row = tk.Frame(self.main, bg=T.BG)
        self.type_row.pack(fill=tk.X, pady=(T.sp(8), 0))
        self.type_cards: dict[ConversionType, TypeCard] = {}
        for col, kind in enumerate(TYPE_ORDER):
            self.type_row.grid_columnconfigure(col, weight=1, uniform="type")
            card = TypeCard(
                self.type_row, kind, KIND_SPECS[kind], self._on_type_card, bg=T.BG,
            )
            card.grid(
                row=0, column=col, sticky="ew",
                padx=(0 if col == 0 else T.sp(7), 0 if col == len(TYPE_ORDER) - 1 else T.sp(7)),
            )
            self.type_cards[kind] = card

        opt_row = tk.Frame(self.main, bg=T.BG)
        opt_row.pack(fill=tk.X, pady=(T.sp(6), 0))
        self.overwrite_cb = CheckBox(
            opt_row, "覆盖已存在的同名文件", self.overwrite_var, bg=T.BG, font_size=9,
        )
        self.overwrite_cb.pack(side=tk.LEFT)
        tk.Label(
            opt_row,
            text="默认不覆盖：若目标文件已存在，自动命名为「文件名 (1).pdf」",
            bg=T.BG, fg=T.TEXT_3, font=T.ui_font(9),
        ).pack(side=tk.RIGHT)

    def _build_action_bar(self, inner: tk.Frame) -> None:
        self.start_btn = RoundedButton(
            inner, "开始转化", command=self._start_conversion, style="primary",
            width=168, height=48, radius=12, icon="\uE768", font_size=11, bold=True, bg=T.WHITE,
        )
        self.start_btn.pack(side=tk.LEFT, padx=(T.sp(12), T.sp(10)))

        self.open_btn = RoundedButton(
            inner, "打开输出文件夹", command=self._open_last_folder, style="secondary",
            width=162, height=42, radius=11, icon="\uE838", font_size=10, bold=False, bg=T.WHITE,
        )
        self.open_btn.pack(side=tk.RIGHT, padx=(T.sp(8), T.sp(12)))

        self.progress_area = tk.Frame(inner, bg=T.WHITE)
        self.progress_area.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=T.sp(6))
        self.status_label = tk.Label(
            self.progress_area, text="", bg=T.WHITE, fg=T.TEXT_2,
            font=T.ui_font(10), anchor="w",
        )
        self.status_label.pack(anchor="w", pady=(T.sp(19), 0))
        self.progress_bar = ProgressBar(self.progress_area, height=8, bg=T.WHITE)
        self.progress_bar.pack(fill=tk.X, pady=(T.sp(8), 0))

    # ------------------------------------------------------------------
    # 列表滚动
    # ------------------------------------------------------------------
    def _on_rows_configure(self, _e=None) -> None:
        self.list_canvas.configure(scrollregion=self.list_canvas.bbox("all"))
        self._update_scrollbar()

    def _on_list_configure(self, event) -> None:
        self.list_canvas.itemconfigure(self.rows_window, width=max(1, event.width))
        self._update_scrollbar()

    def _update_scrollbar(self) -> None:
        try:
            bbox = self.list_canvas.bbox("all")
            view_h = self.list_canvas.winfo_height()
        except tk.TclError:
            return
        if not bbox or view_h <= 1:
            return
        content_h = bbox[3] - bbox[1]
        if self.items and content_h > view_h + 1:
            self.scrollbar.grid()
        else:
            self.scrollbar.grid_remove()

    def _on_mousewheel(self, event) -> None:
        if not self.items:
            return
        try:
            lx = self.list_wrap.winfo_rootx()
            ly = self.list_wrap.winfo_rooty()
            lw = self.list_wrap.winfo_width()
            lh = self.list_wrap.winfo_height()
        except tk.TclError:
            return
        if not (lx <= event.x_root <= lx + lw and ly <= event.y_root <= ly + lh):
            return
        bbox = self.list_canvas.bbox("all")
        if not bbox or bbox[3] - bbox[1] <= lh:
            return
        steps = int(-event.delta / 120) * 3
        if steps:
            self.list_canvas.yview_scroll(steps, "units")

    def _scroll_to_bottom(self) -> None:
        try:
            self.list_canvas.update_idletasks()
            self.list_canvas.yview_moveto(1.0)
        except tk.TclError:
            pass

    # ------------------------------------------------------------------
    # 条目状态
    # ------------------------------------------------------------------
    def _find_item(self, uid: int) -> Optional[FileItem]:
        for item in self.items:
            if item.uid == uid:
                return item
        return None

    def _compatible_items(self) -> list[FileItem]:
        if self.selected_type is None:
            return []
        return [it for it in self.items if it.kind is self.selected_type]

    def _reset_item(self, item: FileItem) -> None:
        item.message = ""
        item.detail = ""
        item.warning = ""
        item.output = None
        item.pages = None
        if item.kind is None:
            item.state = "incompatible"
            item.message = "不支持的格式"
        elif self.selected_type is None:
            item.state = "idle"
        elif item.kind is not self.selected_type:
            item.state = "incompatible"
            item.message = "类型不匹配"
        else:
            item.state = "pending"

    def _reset_all_states(self) -> None:
        for item in self.items:
            self._reset_item(item)
            self._apply_item_view(item)

    def _present(self, item: FileItem) -> tuple[str, str, Optional[str], Optional[str]]:
        if item.state == "running":
            return "转换中…", T.PRIMARY, None, None
        if item.state == "queued":
            return "排队中", T.TEXT_3, None, None
        if item.state == "done":
            text = "✓ 已完成" + (f" · {item.pages} 页" if item.pages else "")
            return text, T.SUCCESS, "打开目录", "open"
        if item.state == "failed":
            return "✕ 失败", T.DANGER, "查看原因", "error"
        if item.state == "incompatible":
            return item.message or "类型不匹配", T.WARN, "移除", "remove"
        if item.state == "pending":
            return "等待转换", T.TEXT_3, "移除", "remove"
        return "等待选择类型", T.TEXT_3, "移除", "remove"

    def _apply_item_view(self, item: FileItem) -> None:
        if item.row is None:
            return
        text, color, action_text, action_kind = self._present(item)
        item.row.set_status(text, color, action_text, action_kind)

    # ------------------------------------------------------------------
    # 界面状态同步
    # ------------------------------------------------------------------
    def _update_count(self) -> None:
        self.count_label.configure(text=f"{len(self.items)} 个文件")

    def _update_type_cards(self) -> None:
        for kind, card in self.type_cards.items():
            card.set_selected(kind is self.selected_type)

    def _update_type_hint(self) -> None:
        if self.running:
            self.type_hint.configure(text="正在转换中，请稍候…", fg=T.TEXT_3)
        elif self.selected_type is not None:
            self.type_hint.configure(
                text=f"当前已选：{KIND_SPECS[self.selected_type].label}", fg=T.TEXT_3,
            )
        else:
            self.type_hint.configure(text="导入文件后将自动匹配，也可手动选择", fg=T.TEXT_3)

    def _update_controls(self) -> None:
        idle = not self.running
        compat = self._compatible_items()
        self.import_btn.set_enabled(idle)
        self.clear_btn.set_enabled(idle and bool(self.items))
        self.start_btn.set_enabled(idle and self.selected_type is not None and bool(compat))
        self.open_btn.set_enabled(idle and self.last_output is not None)
        for card in self.type_cards.values():
            card.set_enabled(idle)
        self.overwrite_cb.set_enabled(idle)

    def _set_status(
        self,
        text: str,
        color: Optional[str] = None,
        progress: Optional[float] = None,
        bar_color: Optional[str] = None,
    ) -> None:
        self.status_label.configure(text=text, fg=color or T.TEXT_2)
        if progress is not None:
            self.progress_bar.set(progress, color=bar_color)
        elif bar_color is not None:
            self.progress_bar.set_color(bar_color)

    def _refresh_idle_hint(self) -> None:
        if self.running:
            return
        if not self.items:
            self._set_status("准备就绪 · 先导入需要转换的文件（支持 Word、PPT、PDF）", T.TEXT_2, 0.0, T.PRIMARY)
            return
        if self.selected_type is None:
            self._set_status(f"已导入 {len(self.items)} 个文件 · 请在下方选择转换类型", T.TEXT_2, 0.0, T.PRIMARY)
            return

        compat = self._compatible_items()
        label = KIND_SPECS[self.selected_type].label
        if not compat:
            self._set_status(f"当前类型「{label}」与列表中的文件不匹配，请切换转换类型", T.WARN, 0.0, T.PRIMARY)
            return

        pending = [it for it in compat if it.state in ("pending", "idle")]
        done = [it for it in compat if it.state == "done"]
        incompat = len(self.items) - len(compat)
        if pending:
            extra = f"，另有 {incompat} 个文件将被跳过" if incompat else ""
            self._set_status(f"已选择 {len(pending)} 个文件{extra} · 点击「开始转化」", T.TEXT_2, 0.0, T.PRIMARY)
        elif done:
            extra = f"，跳过 {incompat} 个不匹配文件" if incompat else ""
            self._set_status(f"已完成 {len(done)} 个文件{extra} · 可再次点击「开始转化」", T.SUCCESS, 1.0, T.SUCCESS)
        else:
            extra = f"，另有 {incompat} 个文件将被跳过" if incompat else ""
            self._set_status(f"已选择 {len(compat)} 个文件{extra} · 点击「开始转化」", T.TEXT_2, 0.0, T.PRIMARY)

    # ------------------------------------------------------------------
    # 用户操作：导入 / 移除 / 清空 / 切换类型
    # ------------------------------------------------------------------
    def _import_files(self) -> None:
        if self.running:
            return
        initial = self._last_dir if self._last_dir.exists() else Path.home()
        try:
            paths = filedialog.askopenfilenames(
                parent=self.root,
                title="选择要转换的文件（可按住 Ctrl 或 Shift 多选）",
                initialdir=str(initial),
                filetypes=[
                    ("支持的文件（Word / PPT / PDF）", all_supported_pattern()),
                    ("Word 文档", "*.docx *.doc *.docm *.rtf"),
                    ("PPT 演示文稿", "*.pptx *.ppt *.pptm *.ppsx *.pps"),
                    ("PDF 文档", "*.pdf"),
                    ("所有文件", "*.*"),
                ],
            )
        except tk.TclError:
            return
        if paths:
            self._add_files([Path(p) for p in paths])

    def _add_files(self, paths: list[Path]) -> None:
        if self.running:
            return
        existing_keys = {os.path.normcase(str(it.path)) for it in self.items}
        new_items: list[FileItem] = []
        ignored: list[str] = []
        duplicates = 0

        for raw in paths:
            try:
                path = raw.expanduser().resolve()
            except OSError:
                ignored.append(raw.name)
                continue
            key = os.path.normcase(str(path))
            if key in existing_keys:
                duplicates += 1
                continue
            if not path.is_file():
                ignored.append(path.name)
                continue
            kind = infer_kind(path)
            if kind is None:
                ignored.append(path.name)
                continue
            existing_keys.add(key)
            item = FileItem(uid=self._next_uid, path=path, kind=kind)
            self._next_uid += 1
            new_items.append(item)

        if not new_items:
            if ignored:
                names = "、".join(ignored[:6]) + (" 等" if len(ignored) > 6 else "")
                messagebox.showinfo(
                    "没有可导入的文件",
                    "所选文件中没有受支持的 Word、PPT 或 PDF 文档：\n\n"
                    f"{names}\n\n"
                    "支持格式：.docx / .doc / .docm / .rtf、.pptx / .ppt / .pptm / .ppsx / .pps、.pdf",
                    parent=self.root,
                )
            elif duplicates:
                messagebox.showinfo(
                    "没有新增文件",
                    "所选文件已经全部在列表中，无需重复导入。",
                    parent=self.root,
                )
            return

        old_type = self.selected_type
        for item in new_items:
            self.items.append(item)
            row = FileRow(self.rows_frame, item, self._on_row_action)
            row.pack(fill=tk.X)
            item.row = row

        self.empty_state.place_forget()
        self._last_dir = new_items[-1].path.parent

        # 自动匹配转换类型：尚未选择时按首个文件类型选择；当前类型已无匹配文件时切换
        if self.selected_type is None:
            self.selected_type = new_items[0].kind
        elif not any(it.kind is self.selected_type for it in self.items):
            self.selected_type = next((it.kind for it in self.items if it.kind is not None), None)

        if self.selected_type is not old_type:
            self._reset_all_states()
        else:
            for item in new_items:
                self._reset_item(item)
                self._apply_item_view(item)

        self._update_count()
        self._update_type_cards()
        self._update_type_hint()
        self._update_controls()
        self._refresh_idle_hint()
        self.root.after_idle(self._on_rows_configure)
        self.root.after_idle(self._scroll_to_bottom)

        if ignored:
            names = "、".join(ignored[:6]) + (" 等" if len(ignored) > 6 else "")
            messagebox.showinfo(
                "已跳过部分文件",
                f"以下 {len(ignored)} 个文件格式不受支持，未加入列表：\n\n{names}",
                parent=self.root,
            )

    def _remove_item(self, item: FileItem) -> None:
        if self.running:
            return
        if item.row is not None:
            try:
                item.row.destroy()
            except tk.TclError:
                pass
            item.row = None
        try:
            self.items.remove(item)
        except ValueError:
            return

        if not self.items:
            self.selected_type = None
            try:
                self.list_canvas.yview_moveto(0.0)
            except tk.TclError:
                pass
            self.empty_state.place(relx=0.5, rely=0.5, anchor="center")
            tk.Misc.lift(self.empty_state)
        else:
            if self.selected_type is None or not any(it.kind is self.selected_type for it in self.items):
                self.selected_type = next((it.kind for it in self.items if it.kind is not None), None)
                self._reset_all_states()

        self._update_count()
        self._update_type_cards()
        self._update_type_hint()
        self._update_controls()
        self._refresh_idle_hint()
        self.root.after_idle(self._on_rows_configure)

    def _clear_all(self) -> None:
        if self.running:
            return
        for item in self.items:
            if item.row is not None:
                try:
                    item.row.destroy()
                except tk.TclError:
                    pass
                item.row = None
        self.items.clear()
        self.selected_type = None
        try:
            self.list_canvas.yview_moveto(0.0)
        except tk.TclError:
            pass
        self.empty_state.place(relx=0.5, rely=0.5, anchor="center")
        tk.Misc.lift(self.empty_state)
        self._update_count()
        self._update_type_cards()
        self._update_type_hint()
        self._update_controls()
        self._refresh_idle_hint()
        self.root.after_idle(self._on_rows_configure)

    def _on_type_card(self, kind: ConversionType) -> None:
        if self.running or kind is self.selected_type:
            return
        self.selected_type = kind
        self._reset_all_states()
        self._update_type_cards()
        self._update_type_hint()
        self._update_controls()
        self._refresh_idle_hint()

    # ------------------------------------------------------------------
    # 行内操作
    # ------------------------------------------------------------------
    def _on_row_action(self, item: FileItem, action: str) -> None:
        if self.running:
            return
        if action == "remove":
            self._remove_item(item)
        elif action == "open":
            if item.output is not None:
                self._open_folder(item.output.parent)
        elif action == "error":
            self._show_item_error(item)

    def _show_item_error(self, item: FileItem) -> None:
        text = f"文件：{item.path.name}\n\n失败原因：{item.message or '未知错误'}"
        if item.detail:
            text += f"\n\n技术细节：{item.detail}"
        messagebox.showinfo("转换失败原因", text, parent=self.root)

    def _open_folder(self, folder: Path) -> None:
        if not folder.exists():
            messagebox.showinfo(
                "文件夹不存在", "输出文件夹可能已被移动或删除。", parent=self.root,
            )
            return
        try:
            os.startfile(str(folder))
        except OSError as exc:
            messagebox.showerror("无法打开文件夹", str(exc), parent=self.root)

    def _open_last_folder(self) -> None:
        if self.last_output is None:
            return
        self._open_folder(self.last_output.parent)

    # ------------------------------------------------------------------
    # 开始转换与后台线程通信
    # ------------------------------------------------------------------
    def _start_conversion(self) -> None:
        if self.running or self.selected_type is None:
            return
        kind = self.selected_type
        targets = [it for it in self.items if it.kind is kind]
        if not targets:
            return

        for item in self.items:
            if item.kind is kind:
                item.state = "queued"
                item.output = None
                item.pages = None
                item.warning = ""
                item.message = ""
                item.detail = ""
            else:
                item.state = "incompatible"
                item.message = "不支持的格式" if item.kind is None else "类型不匹配"
            self._apply_item_view(item)

        overwrite = bool(self.overwrite_var.get())
        snapshot = [(it.uid, it.path) for it in targets]

        self.running = True
        self.running_kind = kind
        self._run_total = len(targets)
        self._run_processed = 0
        self._run_failed = []
        self._run_warnings = []
        self._worker_error = ""
        self._queue = queue.Queue()

        self._set_status(f"正在准备转换 {len(targets)} 个文件…", T.TEXT_2, 0.0, T.PRIMARY)
        self._update_type_hint()
        self._update_controls()

        self._worker = threading.Thread(
            target=self._worker_main, args=(snapshot, kind, overwrite, self._queue), daemon=True,
        )
        self._worker.start()
        self.root.after(40, self._poll_queue)

    def _worker_main(
        self,
        targets: list[tuple[int, Path]],
        kind: ConversionType,
        overwrite: bool,
        q: queue.Queue,
    ) -> None:
        try:
            convert_many(
                [path for _, path in targets],
                kind,
                overwrite=overwrite,
                on_start=lambda index, _path: q.put(("start", targets[index][0], index)),
                on_done=lambda index, res: q.put(("done", targets[index][0], index, res)),
            )
        except BaseException as exc:  # noqa: BLE001 - 后台线程的异常必须反馈给界面
            q.put(("worker_error", f"{type(exc).__name__}: {exc}"[:500]))
        finally:
            q.put(("finished",))

    def _poll_queue(self) -> None:
        q = self._queue
        if q is None:
            return
        finished = False
        while True:
            try:
                msg = q.get_nowait()
            except queue.Empty:
                break
            tag = msg[0]
            if tag == "start":
                self._on_file_start(msg[1], msg[2])
            elif tag == "done":
                self._on_file_done(msg[1], msg[2], msg[3])
            elif tag == "worker_error":
                self._worker_error = msg[1]
            elif tag == "finished":
                finished = True

        if finished:
            self._finish_run()
        elif self.running:
            self.root.after(40, self._poll_queue)

    def _on_file_start(self, uid: int, index: int) -> None:
        item = self._find_item(uid)
        if item is None:
            return
        item.state = "running"
        self._apply_item_view(item)
        name = elide_text(item.path.name, T.measure_font(10, False), T.sp(300), "middle")
        self._set_status(
            f"正在转换 {index + 1} / {self._run_total} · {name}",
            T.TEXT_2,
            self._run_processed / max(1, self._run_total),
            T.PRIMARY,
        )

    def _on_file_done(self, uid: int, index: int, res: ConversionResult) -> None:
        item = self._find_item(uid)
        if item is None:
            return
        if res.ok:
            item.state = "done"
            item.output = res.output
            item.pages = res.pages
            item.warning = res.warning
            item.message = ""
            item.detail = ""
            if res.output is not None:
                self.last_output = res.output
                self.outputs.append(res.output)
            if res.warning:
                self._run_warnings.append((item.path, res.warning))
        else:
            item.state = "failed"
            item.message = res.message or "未知错误"
            item.detail = res.detail
            item.warning = ""
            self._run_failed.append((item.path, item.message, item.detail))

        self._run_processed += 1
        self._apply_item_view(item)

        progress = self._run_processed / max(1, self._run_total)
        if self._run_processed < self._run_total:
            self._set_status(
                f"已处理 {self._run_processed} / {self._run_total} 个文件，正在继续…",
                T.TEXT_2, progress, T.PRIMARY,
            )
        else:
            self._set_status("正在整理转换结果…", T.TEXT_2, progress, T.PRIMARY)

    def _finish_run(self) -> None:
        if not self.running:
            return
        self.running = False
        self.running_kind = None
        self._queue = None

        # 兜底：若线程异常导致某些文件没有收到结果，将其标记为失败
        for item in self.items:
            if item.state in ("queued", "running"):
                item.state = "failed"
                item.message = "转换被意外中断，请重试。"
                item.detail = self._worker_error
                self._run_failed.append((item.path, item.message, item.detail))
                self._apply_item_view(item)

        total = self._run_total
        failed = len(self._run_failed)
        success = max(0, total - failed)
        warnings = len(self._run_warnings)

        if failed == 0 and warnings == 0:
            text = f"全部完成 · 成功转换 {success} 个文件，已保存到源文件所在文件夹"
            color, bar_color = T.SUCCESS, T.SUCCESS
        elif failed == 0:
            text = f"转换完成 · 成功 {success} 个文件，有 {warnings} 条提示请留意"
            color, bar_color = T.WARN, T.SUCCESS
        else:
            text = f"转换完成 · 成功 {success} 个，失败 {failed} 个，可点击「查看原因」"
            color = T.DANGER if success == 0 else T.WARN
            bar_color = T.DANGER if success == 0 else T.PRIMARY

        self._set_status(text, color, 1.0, bar_color)
        self._update_type_hint()
        self._update_controls()

        if self._run_failed or self._run_warnings or self._worker_error:
            self.root.after(150, self._show_run_dialog)

    def _show_run_dialog(self) -> None:
        if self._closing:
            return
        failed = self._run_failed
        warnings = self._run_warnings
        if not (failed or warnings or self._worker_error):
            return

        if failed:
            lines = ["以下文件转换失败：", ""]
            for idx, (path, message, _detail) in enumerate(failed[:6], 1):
                lines.append(f"{idx}. {path.name}：{message}")
            if len(failed) > 6:
                lines.append(f"……另有 {len(failed) - 6} 个失败文件")
            lines.append("")
            lines.append("可点击列表中对应文件的「查看原因」了解详情。")
            if warnings:
                lines.append("")
                lines.append("其他提示：")
                for path, warning in warnings[:3]:
                    lines.append(f"· {path.name}：{warning}")
            messagebox.showwarning("部分文件转换失败", "\n".join(lines), parent=self.root)
        elif warnings:
            lines = ["转换已完成，但有以下提示：", ""]
            for path, warning in warnings[:6]:
                lines.append(f"· {path.name}：{warning}")
            messagebox.showinfo("转换完成（有提示）", "\n".join(lines), parent=self.root)
        elif self._worker_error:
            messagebox.showerror(
                "转换出现异常", f"转换任务意外结束：\n{self._worker_error}", parent=self.root,
            )

    # ------------------------------------------------------------------
    # 关闭窗口
    # ------------------------------------------------------------------
    def _on_close(self) -> None:
        if self.running:
            if not messagebox.askyesno(
                "正在转换",
                "文件正在转换中，现在退出可能中断转换，并留下未完成的 Office 进程。\n\n确定要退出吗？",
                parent=self.root, icon="warning",
            ):
                return
        self._closing = True
        try:
            self.root.destroy()
        except tk.TclError:
            pass
