# -*- coding: utf-8 -*-
"""PDF 转化神器 —— 命令行入口（适合批量脚本或终端用户）。

用法示例：
    python cli.py 报告.docx 汇报.pptx 论文.pdf
    python cli.py --type pdf2word --overwrite 论文.pdf 另一篇.pdf
    python cli.py --type word2pdf docs/*.docx
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from converter import (
    ConversionResult,
    ConversionType,
    convert_many,
    infer_kind,
)

TYPE_ALIASES: dict[str, ConversionType] = {
    "word2pdf": ConversionType.WORD_TO_PDF,
    "word": ConversionType.WORD_TO_PDF,
    "ppt2pdf": ConversionType.PPT_TO_PDF,
    "ppt": ConversionType.PPT_TO_PDF,
    "pdf2word": ConversionType.PDF_TO_WORD,
    "pdf": ConversionType.PDF_TO_WORD,
}


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="PDF 转化神器命令行版：Word / PPT 转 PDF，PDF 转 Word，输出到源文件所在文件夹。",
    )
    parser.add_argument("files", nargs="+", help="待转换的文件（可一次传入多个）")
    parser.add_argument(
        "-t", "--type", default="auto",
        choices=["auto", "word2pdf", "ppt2pdf", "pdf2word", "word", "ppt", "pdf"],
        help="转换类型；默认 auto，按每个文件的扩展名自动判断",
    )
    parser.add_argument(
        "-f", "--overwrite", action="store_true",
        help="覆盖已存在的同名输出文件；默认自动重命名为「文件名 (1).pdf」等",
    )
    return parser


def _print_result(index: int, total: int, res: ConversionResult) -> None:
    name = res.source.name
    if res.ok and res.output is not None:
        pages = f"，{res.pages} 页" if res.pages else ""
        print(f"[{index}/{total}] 成功  {name} -> {res.output.name}（{res.duration:.1f}s{pages}）")
        if res.warning:
            print(f"         提示：{res.warning}")
    else:
        print(f"[{index}/{total}] 失败  {name}：{res.message}")
        if res.detail:
            print(f"         细节：{res.detail}")


def _run_auto(files: list[Path], overwrite: bool) -> list[ConversionResult]:
    results: dict[int, ConversionResult] = {}
    groups: dict[ConversionType, list[tuple[int, Path]]] = {}

    for idx, path in enumerate(files):
        kind = infer_kind(path)
        if kind is None:
            results[idx] = ConversionResult(
                source=path,
                ok=False,
                message="不支持的文件格式（仅支持 Word、PPT 与 PDF 文档）。",
            )
        else:
            groups.setdefault(kind, []).append((idx, path))

    for kind, entries in groups.items():
        batch = convert_many([path for _, path in entries], kind, overwrite=overwrite)
        for (idx, _path), res in zip(entries, batch):
            results[idx] = res

    return [results[i] for i in range(len(files))]


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(errors="replace")
        except Exception:
            pass

    parser = _build_parser()
    args = parser.parse_args(argv)
    files = [Path(f).expanduser() for f in args.files]
    overwrite = bool(args.overwrite)

    started = time.perf_counter()
    print(f"共 {len(files)} 个文件，开始转换…\n")

    if args.type == "auto":
        results = _run_auto(files, overwrite)
    else:
        kind = TYPE_ALIASES[args.type]
        results = convert_many(files, kind, overwrite=overwrite)

    for idx, res in enumerate(results, 1):
        _print_result(idx, len(results), res)

    ok = sum(1 for r in results if r.ok)
    failed = len(results) - ok
    print(f"\n完成：成功 {ok} 个，失败 {failed} 个，耗时 {time.perf_counter() - started:.1f}s")
    if ok:
        print("输出文件已保存在各源文件所在文件夹。")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
