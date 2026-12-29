# -*- coding: utf-8 -*-
"""界面交互逻辑测试：python -m unittest tests.test_ui_logic -v

只测试不弹出真实对话框的流程；messagebox 被替换为记录器。
"""

from __future__ import annotations

import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pymupdf

from converter import ConversionType


class UiLogicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        try:
            import tkinter as tk
        except Exception as exc:  # pragma: no cover
            raise unittest.SkipTest(f"Tk 不可用：{exc}")

        from ui import theme as T
        import ui.main_window as mw

        cls.tk = tk
        cls.T = T
        cls.mw = mw
        cls._tmp = tempfile.TemporaryDirectory(prefix="pdfconv_ui_test_")
        cls.dir = Path(cls._tmp.name)

        cls.msgs: list[tuple] = []
        cls._orig = {
            name: getattr(mw.messagebox, name)
            for name in ("showinfo", "showwarning", "showerror", "askyesno")
        }
        mw.messagebox.showinfo = lambda *a, **k: cls.msgs.append(("info", a))
        mw.messagebox.showwarning = lambda *a, **k: cls.msgs.append(("warning", a))
        mw.messagebox.showerror = lambda *a, **k: cls.msgs.append(("error", a))
        mw.messagebox.askyesno = lambda *a, **k: True

        cls.root = tk.Tk()
        cls.root.withdraw()
        cls.root.geometry("1120x820+40+30")
        T.set_scale(1.0)
        cls.win = mw.MainWindow(cls.root)
        cls.root.deiconify()
        cls.root.update()

        # 测试用素材（PDF 用 PyMuPDF 生成，docx/pptx 只为占位，不参与 Office 转换）
        cls.pdf = cls.dir / "资料.pdf"
        doc = pymupdf.open()
        doc.new_page().insert_text((72, 72), "UI test PDF.", fontname="helv", fontsize=14)
        doc.save(cls.pdf)
        doc.close()
        cls.docx1 = cls.dir / "文档一.docx"
        cls.docx2 = cls.dir / "文档二.docx"
        cls.docx1.write_bytes(b"placeholder-docx-1")
        cls.docx2.write_bytes(b"placeholder-docx-2")
        cls.pptx = cls.dir / "演示文稿.pptx"
        cls.pptx.write_bytes(b"placeholder-pptx")
        cls.txt = cls.dir / "说明.txt"
        cls.txt.write_text("hello", encoding="utf-8")

    @classmethod
    def tearDownClass(cls) -> None:
        try:
            cls.root.destroy()
        except Exception:
            pass
        for name, fn in cls._orig.items():
            setattr(cls.mw.messagebox, name, fn)
        cls._tmp.cleanup()

    def setUp(self) -> None:
        self.msgs.clear()
        self.win._clear_all()
        self.win.last_output = None
        self.win.outputs.clear()
        self.root.update()

    def _pump(self, condition, timeout: float = 20.0) -> None:
        deadline = time.time() + timeout
        while time.time() < deadline:
            self.root.update()
            if condition():
                return
            time.sleep(0.03)
        # 最后再处理一次事件循环，便于断言给出真实状态
        self.root.update()

    # ------------------------------------------------------------------
    def test_01_import_auto_select_switch_and_remove(self) -> None:
        win, root = self.win, self.root
        self.assertIsNone(win.selected_type)
        self.assertFalse(win.start_btn._enabled)
        self.assertFalse(win.open_btn._enabled)
        self.assertTrue(win.import_btn._enabled)

        # 导入单个 docx → 自动选择 Word→PDF
        win._add_files([self.docx1])
        root.update()
        self.assertIs(win.selected_type, ConversionType.WORD_TO_PDF)
        self.assertEqual(win.items[0].state, "pending")
        self.assertTrue(win.start_btn._enabled)
        self.assertEqual(win.empty_state.winfo_manager(), "")

        # 重复导入被忽略并提示
        win._add_files([self.docx1])
        root.update()
        self.assertEqual(len(win.items), 1)
        self.assertTrue(any(m[0] == "info" and "无需重复导入" in m[1][1] for m in self.msgs))

        # 混合导入：不支持的 txt 被忽略并提示，docx 保持选中类型，pptx/pdf 标为不匹配
        win._add_files([self.docx2, self.pptx, self.pdf, self.txt])
        root.update()
        self.assertEqual(len(win.items), 4)
        self.assertTrue(any(m[0] == "info" and "已跳过部分文件" in m[1][0] for m in self.msgs))
        by_name = {it.path.name: it for it in win.items}
        self.assertEqual(by_name["演示文稿.pptx"].state, "incompatible")
        self.assertEqual(by_name["演示文稿.pptx"].message, "类型不匹配")
        self.assertEqual(by_name["资料.pdf"].state, "incompatible")
        self.assertEqual(by_name["资料.pdf"].row._action_btn._text, "移除")
        self.assertIs(win.selected_type, ConversionType.WORD_TO_PDF)

        # 点击卡片切换类型，状态与按钮同步重算
        win._on_type_card(ConversionType.PPT_TO_PDF)
        root.update()
        self.assertIs(win.selected_type, ConversionType.PPT_TO_PDF)
        self.assertEqual(by_name["演示文稿.pptx"].state, "pending")
        self.assertEqual(by_name["文档一.docx"].state, "incompatible")
        self.assertTrue(win.type_cards[ConversionType.PPT_TO_PDF]._selected)
        self.assertFalse(win.type_cards[ConversionType.WORD_TO_PDF]._selected)
        self.assertTrue(win.start_btn._enabled)

        win._on_type_card(ConversionType.PDF_TO_WORD)
        root.update()
        self.assertEqual(by_name["资料.pdf"].state, "pending")
        self.assertTrue(win.start_btn._enabled)

        win._on_type_card(ConversionType.WORD_TO_PDF)
        root.update()
        self.assertEqual(by_name["文档一.docx"].state, "pending")
        self.assertEqual(by_name["文档二.docx"].state, "pending")

        # 所有可转换文件都被移除后，应自动切换到剩余文件的类型
        win._clear_all()
        root.update()
        win._add_files([self.pptx, self.docx1])
        root.update()
        self.assertIs(win.selected_type, ConversionType.PPT_TO_PDF)
        win._remove_item(win.items[0])
        root.update()
        self.assertIs(win.selected_type, ConversionType.WORD_TO_PDF)
        self.assertEqual(win.items[0].state, "pending")

        # 清空后回到空状态
        win._clear_all()
        root.update()
        self.assertEqual(len(win.items), 0)
        self.assertIsNone(win.selected_type)
        self.assertFalse(win.start_btn._enabled)
        self.assertEqual(win.empty_state.winfo_manager(), "place")

    def test_02_scrollbar_visibility(self) -> None:
        win, root = self.win, self.root
        docs = []
        for i in range(7):
            p = self.dir / f"批量文档{i}.docx"
            p.write_bytes(b"placeholder")
            docs.append(p)

        win._add_files(docs[:2])
        root.update()
        root.update_idletasks()
        self.assertEqual(win.scrollbar.winfo_manager(), "")

        win._add_files(docs[2:])
        root.update()
        root.update_idletasks()
        time.sleep(0.1)
        root.update()
        self.assertEqual(win.scrollbar.winfo_manager(), "grid")

    def test_03_background_pdf_to_word_and_no_overwrite(self) -> None:
        win, root = self.win, self.root
        win._add_files([self.pdf])
        root.update()
        self.assertIs(win.selected_type, ConversionType.PDF_TO_WORD)

        win._start_conversion()
        self._pump(lambda: not win.running and win.items[0].state == "done")
        root.update()

        self.assertEqual(win.items[0].state, "done")
        out = self.dir / "资料.docx"
        self.assertTrue(out.exists() and out.stat().st_size > 0)
        self.assertEqual(win.last_output, out)
        self.assertTrue(win.open_btn._enabled)
        self.assertIn("全部完成", win.status_label.cget("text"))
        self.assertEqual(win.items[0].row._action_btn._text, "打开目录")

        # 再次转换不覆盖，自动生成 资料 (1).docx
        win._start_conversion()
        self._pump(lambda: not win.running and win.items[0].state == "done" and win._run_processed == 1)
        self.assertTrue((self.dir / "资料 (1).docx").exists())
        self.assertEqual(win.last_output, self.dir / "资料 (1).docx")

        # 页面错误详情弹窗（替换为记录器）
        win._on_row_action(win.items[0], "error")
        self.assertTrue(any(m[0] == "info" and "转换失败原因" in m[1][0] for m in self.msgs))


if __name__ == "__main__":
    unittest.main(verbosity=2)
