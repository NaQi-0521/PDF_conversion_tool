# -*- coding: utf-8 -*-
"""转换核心测试：python -m unittest tests.test_converter -v"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pymupdf
from docx import Document
from pptx import Presentation

from converter import (
    ConversionType,
    convert_file,
    convert_many,
    infer_kind,
    resolve_output_path,
)


def _make_docx(path: Path, text: str) -> None:
    doc = Document()
    doc.add_heading("测试文档", level=0)
    doc.add_paragraph(text)
    table = doc.add_table(rows=2, cols=2)
    table.style = "Table Grid"
    for r, row in enumerate(table.rows):
        for c, cell in enumerate(row.cells):
            cell.text = f"单元格 {r + 1}-{c + 1}"
    doc.save(path)


def _make_pptx(path: Path) -> None:
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    slide.shapes.title.text = "季度汇报"
    slide.placeholders[1].text = "第一页副标题"
    slide2 = prs.slides.add_slide(prs.slide_layouts[1])
    slide2.shapes.title.text = "第二页标题"
    slide2.placeholders[1].text = "要点一\n要点二"
    prs.save(path)


def _make_pdf(path: Path, text: str = "") -> None:
    doc = pymupdf.open()
    page = doc.new_page()
    if text:
        page.insert_text((72, 72), text, fontname="helv", fontsize=14)
    else:
        page.draw_rect(pymupdf.Rect(90, 90, 420, 320), color=(0.2, 0.4, 0.8), fill=(0.9, 0.93, 1))
    doc.save(path)
    doc.close()


class ConverterCoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory(prefix="pdfconv_test_")
        cls.dir = Path(cls._tmp.name)

        cls.word_a = cls.dir / "word_a.docx"
        cls.word_b = cls.dir / "word_b.docx"
        _make_docx(cls.word_a, "第一份 Word 文档，包含中文、English 和数字 2026。")
        _make_docx(cls.word_b, "第二份 Word 文档，用于验证批量转换。")
        cls.pptx = cls.dir / "slides.pptx"
        _make_pptx(cls.pptx)

        cls.pdf_text = cls.dir / "paper.pdf"
        _make_pdf(cls.pdf_text, "PDF to Word conversion test document.")
        cls.pdf_scan = cls.dir / "scan.pdf"
        _make_pdf(cls.pdf_scan, "")

        cls.pdf_locked = cls.dir / "locked.pdf"
        doc = pymupdf.open()
        doc.new_page().insert_text((72, 72), "secret", fontname="helv", fontsize=12)
        doc.save(
            str(cls.pdf_locked), encryption=pymupdf.PDF_ENCRYPT_AES_256,
            owner_pw="owner123", user_pw="user123",
        )
        doc.close()

        cls.pdf_bad = cls.dir / "bad.pdf"
        cls.pdf_bad.write_bytes(b"%PDF-1.4 this is broken")
        cls.docx_bad = cls.dir / "broken.docx"
        cls.docx_bad.write_bytes(b"this is not a docx file")
        cls.docx_empty = cls.dir / "empty.docx"
        cls.docx_empty.write_bytes(b"")
        cls.docx_secret = cls.dir / "secret.docx"
        cls.docx_secret.write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 512)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    # ---------------- 纯函数 ----------------
    def test_01_infer_kind(self) -> None:
        self.assertIs(infer_kind("a.DOCX"), ConversionType.WORD_TO_PDF)
        self.assertIs(infer_kind("a.doc"), ConversionType.WORD_TO_PDF)
        self.assertIs(infer_kind("a.pptx"), ConversionType.PPT_TO_PDF)
        self.assertIs(infer_kind("a.pps"), ConversionType.PPT_TO_PDF)
        self.assertIs(infer_kind("a.PDF"), ConversionType.PDF_TO_WORD)
        self.assertIsNone(infer_kind("a.txt"))

    def test_02_resolve_output_path(self) -> None:
        folder = self.dir / "naming"
        folder.mkdir()
        source = folder / "报告.docx"
        source.write_bytes(b"x")
        target = resolve_output_path(source, ".pdf")
        self.assertEqual(target, folder / "报告.pdf")
        (folder / "报告.pdf").write_bytes(b"old")
        (folder / "报告 (1).pdf").write_bytes(b"old")
        self.assertEqual(resolve_output_path(source, ".pdf"), folder / "报告 (2).pdf")
        self.assertEqual(resolve_output_path(source, ".pdf", overwrite=True), folder / "报告.pdf")
        self.assertEqual(resolve_output_path(source, "docx", overwrite=True), folder / "报告.docx")

    # ---------------- Word -> PDF ----------------
    def test_03_word_batch_to_pdf(self) -> None:
        # 预置一个同名目标文件，验证默认不覆盖、自动改名为 (1)
        occupied = self.dir / "word_a.pdf"
        occupied.write_bytes(b"DO NOT TOUCH")

        events: list[tuple] = []
        results = convert_many(
            [self.word_a, self.word_b],
            ConversionType.WORD_TO_PDF,
            on_start=lambda i, p: events.append(("start", i)),
            on_done=lambda i, r: events.append(("done", i, r.ok)),
        )

        self.assertEqual(events, [("start", 0), ("done", 0, True), ("start", 1), ("done", 1, True)])
        self.assertTrue(all(r.ok for r in results), [r.message for r in results])
        self.assertEqual(occupied.read_bytes(), b"DO NOT TOUCH")

        out_a, out_b = results[0].output, results[1].output
        self.assertEqual(out_a, self.dir / "word_a (1).pdf")
        self.assertEqual(out_b, self.dir / "word_b.pdf")
        for res in results:
            self.assertGreater(res.pages, 0)
            self.assertEqual(res.output.parent, self.dir)
            with pymupdf.open(res.output) as pdf:
                self.assertEqual(pdf.page_count, res.pages)
                self.assertIn("测试文档", pdf[0].get_text())

        # 没有遗留临时文件
        self.assertEqual(list(self.dir.glob(".pdfconv_*")), [])

    # ---------------- PPT -> PDF ----------------
    def test_04_ppt_to_pdf(self) -> None:
        res = convert_file(self.pptx, ConversionType.PPT_TO_PDF)
        self.assertTrue(res.ok, f"{res.message} {res.detail}")
        self.assertEqual(res.output, self.dir / "slides.pdf")
        self.assertEqual(res.pages, 2)
        with pymupdf.open(res.output) as pdf:
            self.assertEqual(pdf.page_count, 2)
            self.assertIn("季度汇报", pdf[0].get_text())
            self.assertIn("第二页标题", pdf[1].get_text())

    # ---------------- PDF -> Word ----------------
    def test_05_pdf_to_word_text(self) -> None:
        res = convert_file(self.pdf_text, ConversionType.PDF_TO_WORD)
        self.assertTrue(res.ok, f"{res.message} {res.detail}")
        self.assertEqual(res.output, self.dir / "paper.docx")
        self.assertEqual(res.warning, "")
        self.assertEqual(res.pages, 1)
        doc = Document(res.output)
        text = "\n".join(p.text for p in doc.paragraphs)
        self.assertIn("PDF to Word conversion test document", text)

        # 覆盖模式：预先写入旧内容，转换后应被有效 docx 替换
        res.output.write_bytes(b"stale")
        again = convert_file(self.pdf_text, ConversionType.PDF_TO_WORD, overwrite=True)
        self.assertTrue(again.ok, again.message)
        self.assertEqual(again.output, self.dir / "paper.docx")
        self.assertGreater(again.output.stat().st_size, 1000)
        self.assertTrue(again.output.read_bytes().startswith(b"PK"))

        # 非覆盖模式：自动命名 paper (1).docx
        third = convert_file(self.pdf_text, ConversionType.PDF_TO_WORD)
        self.assertTrue(third.ok, third.message)
        self.assertEqual(third.output, self.dir / "paper (1).docx")

    def test_06_pdf_to_word_scanned_warning(self) -> None:
        res = convert_file(self.pdf_scan, ConversionType.PDF_TO_WORD)
        self.assertTrue(res.ok, f"{res.message} {res.detail}")
        self.assertIn("扫描件", res.warning)
        self.assertEqual(res.pages, 1)
        self.assertTrue(res.output and res.output.exists())

    # ---------------- 错误处理 ----------------
    def test_07_validation_errors_are_fast(self) -> None:
        cases = [
            (self.pdf_bad, ConversionType.PDF_TO_WORD, "无法打开 PDF"),
            (self.pdf_locked, ConversionType.PDF_TO_WORD, "已加密"),
            (self.docx_empty, ConversionType.WORD_TO_PDF, "内容为空"),
            (self.docx_secret, ConversionType.WORD_TO_PDF, "已加密"),
            (self.dir / "missing.docx", ConversionType.WORD_TO_PDF, "找不到源文件"),
            (self.pdf_text, ConversionType.WORD_TO_PDF, "不匹配"),
        ]
        started = time.perf_counter()
        for source, kind, expected in cases:
            res = convert_file(source, kind)
            self.assertFalse(res.ok, source.name)
            self.assertIn(expected, res.message, f"{source.name}: {res.message}")
            self.assertIsNone(res.output)
        self.assertLess(time.perf_counter() - started, 5.0, "这些校验失败不应触发 Office 冷启动")

        # 不支持的扩展名 / 目标扩展名不符
        res = convert_file(self.word_a, ConversionType.PDF_TO_WORD)
        self.assertFalse(res.ok)
        self.assertIn("不匹配", res.message)

    def test_08_corrupt_docx_reports_failure(self) -> None:
        res = convert_file(self.docx_bad, ConversionType.WORD_TO_PDF)
        self.assertFalse(res.ok)
        self.assertIn("Word 无法打开该文件", res.message)
        self.assertFalse((self.dir / "broken.pdf").exists())
        self.assertEqual(list(self.dir.glob(".pdfconv_*")), [])
        self.assertEqual(self.docx_bad.read_bytes(), b"this is not a docx file")

    def test_09_many_callbacks_include_failures(self) -> None:
        events = []
        results = convert_many(
            [self.pdf_bad, self.pdf_text],
            ConversionType.PDF_TO_WORD,
            on_done=lambda i, r: events.append((i, r.ok)),
        )
        self.assertEqual([r.ok for r in results], [False, True])
        self.assertEqual(events, [(0, False), (1, True)])
        self.assertEqual(len(list(self.dir.glob(".pdfconv_*"))), 0)

    def test_10_relative_path_resolution(self) -> None:
        rel_dir = self.dir / "rel"
        rel_dir.mkdir()
        src = rel_dir / "rel.pdf"
        shutil.copy(self.pdf_text, src)
        old_cwd = os.getcwd()
        try:
            os.chdir(rel_dir)
            res = convert_file("rel.pdf", ConversionType.PDF_TO_WORD)
        finally:
            os.chdir(old_cwd)
        self.assertTrue(res.ok, res.message)
        self.assertTrue(res.output.is_absolute())
        self.assertEqual(res.output, rel_dir / "rel.docx")


if __name__ == "__main__":
    unittest.main(verbosity=2)
