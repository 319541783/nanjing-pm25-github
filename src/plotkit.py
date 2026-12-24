"""A tiny publication-quality charting kit built on Pillow.

The runtime does not provide matplotlib, so the figures for the report and the
slides are drawn directly with Pillow at 3x supersampling and downsampled with
Lanczos filtering, which yields crisp anti-aliased lines and text.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

S = 3  # supersampling factor
FONT_SCALE = 1.35  # enlarge small text so figures stay legible on slides
def _find_fonts():
    """Pick an installed sans-serif family; returns (None, None) if nothing is found."""
    candidates = [
        (Path(r"C:\Windows\Fonts"), {"regular": "segoeui.ttf", "semibold": "seguisb.ttf",
                                       "bold": "segoeuib.ttf", "italic": "segoeuii.ttf"}),
        (Path(r"C:\Windows\Fonts"), {"regular": "arial.ttf", "semibold": "arialbd.ttf",
                                       "bold": "arialbd.ttf", "italic": "ariali.ttf"}),
        (Path("/usr/share/fonts/truetype/dejavu"),
         {"regular": "DejaVuSans.ttf", "semibold": "DejaVuSans-Bold.ttf",
          "bold": "DejaVuSans-Bold.ttf", "italic": "DejaVuSans-Oblique.ttf"}),
        (Path("/Library/Fonts"), {"regular": "Arial.ttf", "semibold": "Arial Bold.ttf",
                                  "bold": "Arial Bold.ttf", "italic": "Arial Italic.ttf"}),
    ]
    for directory, fonts in candidates:
        if all((directory / name).exists() for name in fonts.values()):
            return directory, fonts
    return None, None


FONT_DIR, FONTS = _find_fonts()

INK = (32, 44, 58)
MUTED = (108, 122, 136)
GRID = (232, 237, 242)
AXIS = (198, 209, 220)
NAVY = (31, 73, 125)
TEAL = (42, 157, 143)
AMBER = (224, 149, 48)
CORAL = (209, 73, 91)
GRAY = (138, 151, 166)
VIOLET = (108, 92, 173)
LIGHT_TEAL = (170, 214, 208)
LIGHT_AMBER = (245, 213, 160)


def font_scale(size: float) -> float:
    """Small labels grow more than headlines (keeps titles inside the canvas)."""
    return FONT_SCALE - (FONT_SCALE - 1.0) * max(0.0, (size - 13.0) / 17.0)


def _font(size: int, kind: str = "regular"):
    px = int(round(size * font_scale(size) * S))
    if FONT_DIR is not None:
        return ImageFont.truetype(str(FONT_DIR / FONTS[kind]), px)
    try:
        return ImageFont.load_default(size=px)  # Pillow >= 10.1
    except TypeError:  # older Pillow
        return ImageFont.load_default()


class Canvas:
    def __init__(self, w: int, h: int, bg=(255, 255, 255)):
        self.w, self.h = w, h
        self.img = Image.new("RGB", (w * S, h * S), bg)
        self.d = ImageDraw.Draw(self.img)

    # -- primitives --------------------------------------------------------
    def line(self, pts, color, width=1.0, joint="curve"):
        self.d.line([(x * S, y * S) for x, y in pts], fill=color,
                    width=max(1, int(round(width * S))), joint=joint)

    def dash(self, pts, color, width=1.0, dash=6, gap=5):
        for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
            dist = math.hypot(x1 - x0, y1 - y0)
            n = max(1, int(dist // (dash + gap)))
            for i in range(n + 1):
                t0 = i * (dash + gap) / dist
                t1 = min(1.0, (i * (dash + gap) + dash) / dist)
                if t0 >= 1:
                    break
                self.line([(x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0),
                           (x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1)],
                          color, width)

    def rect(self, box, fill=None, outline=None, width=1.0, radius=0.0):
        x0, y0, x1, y1 = box
        b = [x0 * S, y0 * S, x1 * S, y1 * S]
        if radius:
            self.d.rounded_rectangle(b, radius=radius * S, fill=fill,
                                     outline=outline,
                                     width=max(1, int(round(width * S))))
        else:
            self.d.rectangle(b, fill=fill, outline=outline,
                             width=max(1, int(round(width * S))))

    def circle(self, cx, cy, r, fill=None, outline=None, width=1.0):
        self.d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S],
                       fill=fill, outline=outline,
                       width=max(1, int(round(width * S))))

    def text(self, x, y, s, size=13, color=INK, anchor="la", kind="regular"):
        self.d.text((x * S, y * S), s, font=_font(size, kind), fill=color,
                    anchor=anchor)

    def text_width(self, s, size=13, kind="regular"):
        box = self.d.textbbox((0, 0), s, font=_font(size, kind))
        return (box[2] - box[0]) / S

    def save(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.img.resize((self.w, self.h), Image.LANCZOS).save(path, "PNG")
        return path


def nice_ticks(lo, hi, n=5):
    if hi - lo < 1e-9:
        hi = lo + 1
    raw = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        step = m * mag
        if raw <= step:
            break
    start = math.ceil(lo / step) * step
    ticks = []
    v = start
    while v <= hi + 1e-9:
        ticks.append(round(v, 10))
        v += step
    return ticks


class Axes:
    """Cartesian axes inside a canvas box (x0, y0, x1, y1) in 1x pixels."""

    def __init__(self, canvas: Canvas, box, xlim, ylim,
                 xticks=None, yticks=None, yfmt=None, xfmt=None,
                 ylabel=None, xlabel=None, grid="y", ylabel_size=14,
                 tick_size=13):
        self.c = canvas
        self.x0, self.y0, self.x1, self.y1 = box
        self.xlim = xlim
        self.ylim = ylim
        self.xticks = nice_ticks(*xlim) if xticks is None else xticks
        self.yticks = nice_ticks(*ylim) if yticks is None else yticks
        self.yfmt = yfmt or (lambda v: f"{v:g}")
        self.xfmt = xfmt or (lambda v: f"{v:g}")
        self.tick_size = tick_size
        if grid:
            for t in self.yticks:
                yy = self.ys(t)
                canvas.line([(self.x0, yy), (self.x1, yy)], GRID, 1)
            if grid == "both":
                for t in self.xticks:
                    xx = self.xs(t)
                    canvas.line([(xx, self.y0), (xx, self.y1)], GRID, 1)
        canvas.line([(self.x0, self.y1), (self.x1, self.y1)], AXIS, 1.2)
        canvas.line([(self.x0, self.y0), (self.x0, self.y1)], AXIS, 1.2)
        for t in self.yticks:
            canvas.text(self.x0 - 10, self.ys(t), self.yfmt(t), tick_size,
                        MUTED, "rm")
        for t in self.xticks:
            canvas.text(self.xs(t), self.y1 + 8, self.xfmt(t), tick_size,
                        MUTED, "ma")
        if ylabel:
            canvas.text(self.x0 - 10, self.y0 - 26, ylabel, ylabel_size, MUTED, "lm")
        if xlabel:
            canvas.text((self.x0 + self.x1) / 2, self.y1 + 40, xlabel, 13,
                        MUTED, "ma")

    def xs(self, v):
        return self.x0 + (v - self.xlim[0]) / (self.xlim[1] - self.xlim[0]) * (self.x1 - self.x0)

    def ys(self, v):
        return self.y1 - (v - self.ylim[0]) / (self.ylim[1] - self.ylim[0]) * (self.y1 - self.y0)

    def polyline(self, xs, ys, color, width=2.0, smooth=False):
        self.c.line([(self.xs(x), self.ys(y)) for x, y in zip(xs, ys)], color, width)

    def area(self, xs, ys, color, baseline=0.0):
        pts = [(self.xs(x), self.ys(y)) for x, y in zip(xs, ys)]
        pts += [(self.xs(xs[-1]), self.ys(baseline)), (self.xs(xs[0]), self.ys(baseline))]
        self.c.d.polygon([(x * S, y * S) for x, y in pts], fill=color)

    def point(self, x, y, color, r=3.2, outline=None, w=1.0):
        self.c.circle(self.xs(x), self.ys(y), r, fill=color, outline=outline, width=w)

    def hline(self, y, color, width=1.0, dash=None, label=None, lsize=12):
        if dash:
            self.c.dash([(self.x0, self.ys(y)), (self.x1, self.ys(y))], color, width,
                        *dash)
        else:
            self.c.line([(self.x0, self.ys(y)), (self.x1, self.ys(y))], color, width)
        if label:
            self.c.text(self.x1 - 4, self.ys(y) - 6, label, lsize, color, "rs")

    def vline(self, x, color, width=1.0, dash=None):
        if dash:
            self.c.dash([(self.xs(x), self.y0), (self.xs(x), self.y1)], color,
                        width, *dash)
        else:
            self.c.line([(self.xs(x), self.y0), (self.xs(x), self.y1)], color, width)


def title_block(c: Canvas, title, subtitle=None, x=40, y=24, size=26):
    c.text(x, y, title, size, INK, "la", "bold")
    if subtitle:
        c.text(x, y + size + 8, subtitle, 15, MUTED, "la")


def legend(c: Canvas, items, x, y, size=13, gap=18, marker="line"):
    """items: [(label, color)] drawn left to right."""
    cx = x
    for label, color in items:
        if marker == "line":
            c.line([(cx, y + 6), (cx + 22, y + 6)], color, 2.4)
        else:
            c.rect([cx, y + 1, cx + 11, y + 12], fill=color, radius=2)
        c.text(cx + (28 if marker == "line" else 17), y, label, size, INK, "lm")
        cx += (28 if marker == "line" else 17) + c.text_width(label, size) + gap
