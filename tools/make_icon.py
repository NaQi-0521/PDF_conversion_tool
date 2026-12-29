# -*- coding: utf-8 -*-
"""生成应用图标 assets/app.png 与 assets/app.ico（开发辅助脚本，运行时不需要）。"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
ASSETS.mkdir(exist_ok=True)


def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def render_icon(size: int = 1024) -> Image.Image:
    """绘制蓝紫渐变圆角方形 + 白色文档 + PDF 字样 + 橙色转换徽标。"""
    # 渐变背景
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    t = (x / (size - 1) * 0.55 + y / (size - 1) * 0.45)
    c1 = np.array([59, 130, 246], dtype=np.float32)   # #3B82F6
    c2 = np.array([29, 78, 216], dtype=np.float32)    # #1D4ED8
    c3 = np.array([67, 56, 202], dtype=np.float32)    # #4338CA
    rgb = np.zeros((size, size, 3), dtype=np.float32)
    for i in range(3):
        rgb[..., i] = np.where(t < 0.6, c1[i] + (c2[i] - c1[i]) * (t / 0.6), c2[i] + (c3[i] - c2[i]) * ((t - 0.6) / 0.4))
    base = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    # 圆角裁切
    mask = Image.new("L", (size, size), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle((0, 0, size - 1, size - 1), radius=int(size * 0.225), fill=255)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    img.paste(base, (0, 0), mask)

    d = ImageDraw.Draw(img)

    # 文档主体（白色，右上角折页）
    left, top, right, bottom = int(size * 0.255), int(size * 0.17), int(size * 0.745), int(size * 0.80)
    fold = int(size * 0.145)
    body = [
        (left + int(size * 0.055), top),
        (right - fold, top),
        (right, top + fold),
        (right, bottom - int(size * 0.055)),
        (right - int(size * 0.055), bottom),
        (left + int(size * 0.055), bottom),
        (left, bottom - int(size * 0.055)),
        (left, top + int(size * 0.055)),
    ]
    # 柔和投影
    shadow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    off = int(size * 0.018)
    sd.polygon([(px + off, py + off * 2) for px, py in body], fill=(10, 25, 80, 95))
    from PIL import ImageFilter

    shadow = shadow.filter(ImageFilter.GaussianBlur(int(size * 0.028)))
    img = Image.alpha_composite(img, shadow)
    d = ImageDraw.Draw(img)
    d.polygon(body, fill=(255, 255, 255, 255))

    # 折角
    d.polygon([(right - fold, top), (right, top + fold), (right - fold, top + fold)], fill=(191, 219, 254, 255))
    d.line([(right - fold, top), (right - fold, top + fold), (right, top + fold)], fill=(219, 234, 254, 255), width=max(2, size // 180))

    # 文档内文字线条
    line_color = (203, 213, 225, 255)
    lx1, lx2 = left + int(size * 0.085), right - int(size * 0.085)
    for i, ratio in enumerate((0.33, 0.385, 0.44)):
        ly = top + int(size * ratio)
        d.rounded_rectangle((lx1, ly, lx2 if i < 2 else lx2 - int(size * 0.08), ly + int(size * 0.018)), radius=int(size * 0.009), fill=line_color)

    # PDF 字样
    font = _font(int(size * 0.215), bold=True)
    text = "PDF"
    bbox = d.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = left + (right - left - tw) / 2 - bbox[0]
    ty = top + int(size * 0.185) - bbox[1]
    d.text((tx, ty), text, font=font, fill=(29, 78, 216, 255))

    # 右下角橙色转换徽标
    cx, cy, r = int(size * 0.745), int(size * 0.745), int(size * 0.185)
    d.ellipse((cx - r - int(size * 0.018), cy - r - int(size * 0.018), cx + r + int(size * 0.018), cy + r + int(size * 0.018)), fill=(255, 255, 255, 255))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(249, 115, 22, 255))

    # 徽标里的双向箭头（白）
    aw = max(6, int(size * 0.028))
    a_len = int(size * 0.095)
    # 上箭头：向右
    y1 = cy - int(size * 0.038)
    d.line([(cx - a_len, y1), (cx + a_len, y1)], fill=(255, 255, 255, 255), width=aw)
    d.polygon([(cx + a_len + int(size * 0.035), y1), (cx + a_len - int(size * 0.038), y1 - int(size * 0.048)), (cx + a_len - int(size * 0.038), y1 + int(size * 0.048))], fill=(255, 255, 255, 255))
    # 下箭头：向左
    y2 = cy + int(size * 0.038)
    d.line([(cx + a_len, y2), (cx - a_len, y2)], fill=(255, 255, 255, 255), width=aw)
    d.polygon([(cx - a_len - int(size * 0.035), y2), (cx - a_len + int(size * 0.038), y2 - int(size * 0.048)), (cx - a_len + int(size * 0.038), y2 + int(size * 0.048))], fill=(255, 255, 255, 255))

    return img


def main() -> None:
    high = render_icon(1024)
    png = high.resize((256, 256), Image.LANCZOS)
    png.save(ASSETS / "app.png")
    # 多尺寸 ICO
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    high.save(ASSETS / "app.ico", format="ICO", sizes=sizes)
    print("icon written:", ASSETS / "app.png", ASSETS / "app.ico")


if __name__ == "__main__":
    main()
