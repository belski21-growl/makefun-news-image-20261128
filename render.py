#!/usr/bin/env python3
"""Draw the Saturday 28 November 2026 front page (1024x1024, PIL).

One dense newspaper page, drawn entirely in code: a giant serif
masthead, a region bar that adds up to the story count, a UTC timeline,
a numbers strip, three illustrated heroes, ten illustrated panels,
25 more dated briefs, a pinned world map, and an honest date-check box.
Every text block is measured before it is placed; any block that would
not fit raises instead of overflowing. Deterministic: same data, same
bytes. No network, no third-party code beyond Pillow at build time.
"""

import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "entry.png")

W, H = 1024, 1024
MX = 24
CW = W - 2 * MX

PAPER = (250, 244, 230)
PAPER2 = (244, 236, 218)
INK = (18, 18, 18)
RED = (178, 34, 34)
DARKRED = (139, 30, 30)
NAVY = (24, 48, 88)
TEAL = (0, 96, 100)
GREEN = (31, 92, 46)
GOLD = (176, 132, 30)
GREY = (92, 88, 80)
RULE = (120, 110, 95)
SEA = (206, 224, 231)
LAND = (216, 200, 163)
LANDEDGE = (170, 152, 115)
SCENE_BG = (232, 222, 196)

FONT_DIR = "/usr/share/fonts/truetype/dejavu"


def font(name, size):
    try:
        return ImageFont.truetype(os.path.join(FONT_DIR, name), size)
    except OSError:
        return ImageFont.load_default()


def serif_b(s):
    return font("DejaVuSerif-Bold.ttf", s)


def serif(s):
    return font("DejaVuSerif.ttf", s)


def serif_i(s):
    return font("DejaVuSerif-Italic.ttf", s)


def sans(s):
    return font("DejaVuSans.ttf", s)


def sans_b(s):
    return font("DejaVuSans-Bold.ttf", s)


def tw(d, text, f):
    return d.textlength(text, font=f)


def wrap(d, text, f, max_w, max_lines):
    words = text.split()
    lines, cur = [], ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if tw(d, trial, f) <= max_w:
            cur = trial
        else:
            if not cur:
                raise ValueError("word too wide: %r" % word)
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        raise ValueError("needs %d lines, max %d: %r"
                         % (len(lines), max_lines, text))
    return lines


def block(d, x, y, lines, f, fill=INK, leading=None):
    if leading is None:
        leading = f.size + 3
    for line in lines:
        d.text((x, y), line, font=f, fill=fill)
        y += leading
    return y


def hline(d, x0, x1, y, fill=RULE, width=1):
    d.line([(x0, y), (x1, y)], fill=fill, width=width)


def badge(d, x, y, text, fill):
    f = sans_b(9)
    w = int(tw(d, text, f)) + 10
    d.rounded_rectangle([x, y, x + w, y + 15], radius=3, fill=fill)
    d.text((x + 5, y + 2), text, font=f, fill=(255, 255, 255))
    return w


# ---------------------------------------------------------------- scenes
# ---------------------------------------------------------------- scenes
# Round 2 technique kit. Every scene is composed on its own opaque RGBA
# tile, so it can carry per-object vertical gradients, clipped shading,
# blurred drop/cast shadows, seeded grain and stipple texture, then be
# pasted onto the page. Palette is per scene (never the page cream).
# Depth: three faded layers. Deterministic: fixed seeds, no clock/random.

import math
import random

from PIL import ImageChops, ImageFilter


class _BD(object):
    """Draw wrapper: alpha fills are composited, not written over."""

    def __init__(self, img):
        self.img = img
        self._d = ImageDraw.Draw(img)

    def __getattr__(self, name):
        fn = getattr(self._d, name)

        def call(*a, **kw):
            fill = kw.get("fill", None)
            if isinstance(fill, (tuple, list)) and len(fill) == 4 \
                    and fill[3] < 255:
                lay = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
                kw2 = dict(kw)
                kw2["fill"] = tuple(fill)
                getattr(ImageDraw.Draw(lay), name)(*a, **kw2)
                self.img.alpha_composite(lay)
                return None
            return fn(*a, **kw)

        return call


def _sheet(w, h, bg):
    t = Image.new("RGBA", (max(1, int(w)), max(1, int(h))), bg + (255,))
    return t, _BD(t)


def _blit(d, t, x, y):
    img = getattr(d, "_image", None)
    if img is None:
        img = getattr(d, "im", None)
    img.paste(t, (int(round(x)), int(round(y))), t)


def _mix(c0, c1, f):
    return tuple(int(round(c0[i] + (c1[i] - c0[i]) * f)) for i in range(3))


def _dark(c, f):
    return tuple(int(round(v * (1.0 - f))) for v in c[:3])


def _light(c, f):
    return tuple(int(round(v + (255 - v) * f)) for v in c[:3])


def _stop(stops, tt):
    col = stops[-1][1]
    for i in range(len(stops) - 1):
        f0, c0 = stops[i]
        f1, c1 = stops[i + 1]
        if f0 <= tt <= f1:
            u = 0.0 if f1 == f0 else (tt - f0) / (f1 - f0)
            col = _mix(c0, c1, u)
            break
    return (col[0], col[1], col[2], col[3] if len(col) > 3 else 255)


def grad(t, d, box, stops):
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    n = max(1, y1 - y0)
    for i in range(n):
        d.line([(x0, y0 + i), (x1, y0 + i)], fill=_stop(stops, i / float(n - 1)))


def gshape(t, pts, c_top, c_bot):
    """Vertical gradient clipped to a polygon, spanning the polygon itself."""
    m = Image.new("L", t.size, 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    ys = [p[1] for p in pts]
    y0 = float(min(ys))
    y1 = float(max(ys))
    span = max(1.0, y1 - y0)
    shp = Image.new("RGB", t.size)
    sd = ImageDraw.Draw(shp)
    cache = {}
    for i in range(t.height):
        key = int(round((i - y0) / span * 24.0))
        key = max(0, min(24, key))
        col = cache.get(key)
        if col is None:
            col = _mix(c_top, c_bot, key / 24.0)
            cache[key] = col
        sd.line([(0, i), (t.width, i)], fill=col)
    t.paste(shp, (0, 0), m)


def drop(t, cx, cy, rx, ry, a=110, blur=None, col=(26, 30, 36)):
    """Soft contact shadow ellipse (T2)."""
    if blur is None:
        blur = max(0.6, min(rx, ry) * 0.45)
    s = Image.new("RGBA", t.size, (0, 0, 0, 0))
    ImageDraw.Draw(s).ellipse([cx - rx, cy - ry, cx + rx, cy + ry],
                              fill=col + (a,))
    t.alpha_composite(s.filter(ImageFilter.GaussianBlur(blur)))


def castpoly(t, pts, a=86, blur=2.0, col=(26, 30, 36)):
    """Angled cast shadow polygon (T2)."""
    s = Image.new("RGBA", t.size, (0, 0, 0, 0))
    ImageDraw.Draw(s).polygon(pts, fill=col + (a,))
    t.alpha_composite(s.filter(ImageFilter.GaussianBlur(blur)))


def glow(t, cx, cy, r, col=(255, 150, 60), a=90, blur=None):
    if blur is None:
        blur = max(0.8, r * 0.8)
    s = Image.new("RGBA", t.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(s)
    for k, aa in ((1.0, 0.40), (0.66, 0.68), (0.36, 1.0)):
        sd.ellipse([cx - r * k, cy - r * k, cx + r * k, cy + r * k],
                   fill=col + (int(a * aa),))
    t.alpha_composite(s.filter(ImageFilter.GaussianBlur(blur)))


def grain(t, alpha=26, seed=20261128, y0=None, y1=None):
    """Seeded print grain, visible as fine tooth without looking like dirt (T3)."""
    if y0 is None:
        y0 = 0
    if y1 is None:
        y1 = t.height
    hh = max(1, int(y1) - int(y0))
    rnd = random.Random(seed)
    n = Image.new("L", (t.width, hh))
    vals = []
    for _ in range(t.width * hh):
        r = rnd.random()
        # sparse darker/lighter flecks over a mid-grey field
        if r < 0.12:
            v = 64
        elif r > 0.88:
            v = 190
        else:
            v = 128 + rnd.randint(-7, 7)
        vals.append(v)
    n.putdata(vals)
    rgb = Image.merge("RGB", (n, n, n)).convert("RGBA")
    rgb.putalpha(alpha)
    t.alpha_composite(rgb, dest=(0, int(y0)))


def print_tooth(t, alpha=40, spacing=3, seed=20261222):
    """Visible seeded print tooth: tiny offset flecks, deterministic (T3)."""
    rnd = random.Random(seed)
    lay = Image.new("RGBA", t.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    for yy in range(1, t.height, spacing):
        for xx in range(1, t.width, spacing):
            if rnd.random() < 0.36:
                ox = rnd.randint(-1, 1)
                oy = rnd.randint(-1, 1)
                v = rnd.choice((88, 96, 168, 178))
                ld.point((xx + ox, yy + oy), fill=(v, v, v, alpha))
    t.alpha_composite(lay)


def ridge(t, d, x0, x1, base, hgt, col, phase=0.0, n=48):
    """Smooth organic mountain ridge (T6): summed sines, no hard triangles."""
    pts = [(x0, base)]
    for i in range(n + 1):
        f = i / float(n)
        yy = base - hgt * (0.40 + 0.24 * math.sin(f * 6.4 + phase)
                           + 0.19 * math.sin(f * 15.0 + phase * 2.1)
                           + 0.12 * math.sin(f * 27.0 + phase * 3.7))
        pts.append((x0 + f * (x1 - x0), yy))
    pts.append((x1, base))
    d.polygon(pts, fill=col + (255,))
    return pts


def stipple(t, poly, col, n, seed, size=1):
    """Seeded dither dots clipped to a polygon (T3)."""
    m = Image.new("L", t.size, 0)
    ImageDraw.Draw(m).polygon(poly, fill=255)
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    rnd = random.Random(seed)
    d = _BD(t)
    for _ in range(n):
        px = rnd.uniform(x0, x1)
        py = rnd.uniform(y0, y1)
        if m.getpixel((int(px), int(py))) > 0:
            d.ellipse([px - size, py - size, px + size, py + size],
                      fill=col + (255,))


def cloud(t, cx, cy, s, col=(255, 255, 255), a=120, seed=0):
    lay = Image.new("RGBA", t.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    puffs = ((0.0, 0.0, 1.0), (-1.15, 0.26, 0.62), (1.10, 0.30, 0.56),
             (-0.50, -0.40, 0.66), (0.55, -0.34, 0.52))
    for dx, dy, r in puffs:
        ld.ellipse([cx + dx * s - s * r, cy + dy * s - s * r * 0.52,
                    cx + dx * s + s * r, cy + dy * s + s * r * 0.52],
                   fill=col + (a,))
    t.alpha_composite(lay.filter(ImageFilter.GaussianBlur(max(0.5, s * 0.12))))


def facade(t, d, x0, y0, x1, y1, ctop, cbot, side=0.12, edge=True):
    """Front wall with vertical gradient + a genuinely darker side plane."""
    gshape(t, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], ctop, cbot)
    sw = max(1.4, (x1 - x0) * side)
    d.rectangle([x1 - sw, y0, x1, y1], fill=_dark(cbot, 0.20) + (255,))
    d.rectangle([x1 - sw - 0.8, y0, x1 - sw + 0.2, y1],
                fill=_dark(cbot, 0.34) + (255,))
    if edge:
        d.line([(x0 + 0.5, y0), (x0 + 0.5, y1)],
               fill=_light(ctop, 0.40) + (255,), width=1)
        d.line([(x0, y0 + 0.5), (x1, y0 + 0.5)],
               fill=_light(ctop, 0.50) + (255,), width=1)
    # eave / foundation ambient occlusion
    d.rectangle([x0, y1 - max(1.0, (y1 - y0) * 0.035), x1, y1],
                fill=_dark(cbot, 0.26) + (255,))


def roof_gable(t, d, x0, y0, x1, y1, c_body, c_edge, sag=0.10):
    """Gable roof with slightly concave slopes and a thin ridge (T6)."""
    n = 22
    pts = []
    for i in range(n + 1):
        f = i / float(n)
        g = (1.0 - abs(2.0 * f - 1.0)) ** 1.18
        pts.append((x0 + f * (x1 - x0), y1 - (y1 - y0) * g))
    gshape(t, pts + [(x1, y1), (x0, y1)], _light(c_body, 0.10),
           _dark(c_body, 0.30))
    # shaded right slope
    d.polygon([(x0 + 0.5 * (x1 - x0), y0), (x1, y1),
               (x0 + 0.52 * (x1 - x0), y1)], fill=_dark(c_body, 0.22) + (80,))
    d.line(pts, fill=_light(c_body, 0.42) + (255,), width=1)
    d.line([(x0 - 1.5, y1), (x1 + 1.5, y1)], fill=_dark(c_edge, 0.10) + (255,),
           width=1)
    d.rectangle([x0 - 1.5, y1 - 1.2, x1 + 1.5, y1],
                fill=_dark(c_edge, 0.34) + (160,))


def win_grid(t, d, x0, y0, x1, y1, cols, rows, seed, lit=0.42,
             warm=(255, 208, 132), cool=(104, 128, 148), margin=0.26):
    rnd = random.Random(seed)
    cw = (x1 - x0) / float(max(1, cols))
    ch = (y1 - y0) / float(max(1, rows))
    for r in range(rows):
        for c in range(cols):
            bx0 = x0 + c * cw + cw * margin
            by0 = y0 + r * ch + ch * margin
            bx1 = x0 + (c + 1) * cw - cw * margin
            by1 = y0 + (r + 1) * ch - ch * margin
            if bx1 - bx0 < 0.8 or by1 - by0 < 0.8:
                continue
            d.rectangle([bx0 - 0.6, by0 - 0.6, bx1 + 0.6, by1 + 0.6],
                        fill=(30, 34, 40, 150))
            if rnd.random() < lit:
                col = warm if rnd.random() < 0.82 else (255, 240, 196)
            else:
                col = _mix(cool, (38, 52, 66), rnd.random() * 0.55)
            d.rectangle([bx0, by0, bx1, by1], fill=col + (255,))


def tree(t, cx, base, r, dark, light, trunk=(78, 60, 42)):
    d = _BD(t)
    d.rectangle([cx - r * 0.09, base - r * 0.5, cx + r * 0.09, base],
                fill=trunk + (255,))
    d.ellipse([cx - r * 1.0, base - r * 1.45, cx + r * 0.5, base - r * 0.28],
              fill=dark + (255,))
    d.ellipse([cx - r * 0.4, base - r * 1.72, cx + r * 1.0, base - r * 0.45],
              fill=dark + (255,))
    d.ellipse([cx - r * 0.58, base - r * 1.66, cx + r * 0.44, base - r * 0.95],
              fill=light + (255,))
    d.ellipse([cx - r * 0.26, base - r * 1.50, cx + r * 0.38, base - r * 1.08],
              fill=_light(light, 0.20) + (255,))


def burst_layers(t, cx, cy, r, hot=(255, 246, 214), core=(255, 214, 96),
                 mid=(250, 140, 40), edge=(200, 58, 24), rays=11, phase=0.0):
    """Layered explosion: bloom, uneven ray fan, three hot cores (T7)."""
    glow(t, cx, cy, r * 2.4, mid, 105, blur=r * 0.9)
    d = _BD(t)
    for i in range(rays):
        ang = phase + i * (2 * math.pi / rays) + 0.14 * math.sin(i * 2.1)
        ln = r * (0.90 + 0.45 * ((i * 7) % 5) / 4.0)
        wd = 0.26 + 0.15 * ((i * 3) % 4) / 3.0
        a0 = ang - wd * 0.5
        a1 = ang + wd * 0.5
        d.polygon([(cx + math.cos(a0) * r * 0.30, cy + math.sin(a0) * r * 0.30),
                   (cx + math.cos(ang) * ln, cy + math.sin(ang) * ln),
                   (cx + math.cos(a1) * r * 0.30, cy + math.sin(a1) * r * 0.30)],
                  fill=(edge if i % 3 == 0 else mid) + (220,))
    d.ellipse([cx - r * 0.80, cy - r * 0.80, cx + r * 0.80, cy + r * 0.80],
              fill=mid + (250,))
    d.ellipse([cx - r * 0.52, cy - r * 0.54, cx + r * 0.52, cy + r * 0.48],
              fill=core + (255,))
    d.ellipse([cx - r * 0.24, cy - r * 0.30, cx + r * 0.24, cy + r * 0.20],
              fill=hot + (255,))


def smoke_puff(t, cx, cy, r, col, a=200):
    d = _BD(t)
    for dx, dy, rr in ((-0.72, 0.18, 0.66), (0.0, -0.14, 0.86),
                       (0.76, 0.20, 0.60), (0.28, 0.46, 0.58),
                       (-0.34, 0.48, 0.54)):
        d.ellipse([cx + dx * r - r * rr, cy + dy * r - r * rr * 0.80,
                   cx + dx * r + r * rr, cy + dy * r + r * rr * 0.80],
                  fill=col + (a,))
    d.ellipse([cx - r * 0.42, cy - r * 0.68, cx + r * 0.40, cy - r * 0.20],
              fill=_light(col, 0.20) + (int(a * 0.75),))


def sphere(t, cx, cy, r, base, hi=0.55, sh=0.40, tilt=(-0.30, -0.34)):
    """Ball volume: base, terminator crescent, offset specular."""
    s = Image.new("RGBA", t.size, (0, 0, 0, 0))
    ImageDraw.Draw(s).ellipse([cx - r, cy - r, cx + r, cy + r],
                              fill=base + (255,))
    t.alpha_composite(s)
    mask = Image.new("L", t.size, 0)
    ImageDraw.Draw(mask).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    over = Image.new("RGBA", t.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(over)
    od.ellipse([cx - r * 0.05 + r * 0.28, cy + r * 0.10,
                cx + r * 1.25 + r * 0.28, cy + r * 1.25],
               fill=_dark(base, sh) + (175,))
    od.ellipse([cx - r * 0.86, cy - r * 0.92, cx + r * 0.22,
                cy - r * 0.12], fill=_light(base, hi) + (145,))
    od.ellipse([cx - r * 0.62, cy - r * 0.70, cx - r * 0.26, cy - r * 0.36],
               fill=_light(base, 0.85) + (150,))
    over.putalpha(ImageChops.multiply(over.getchannel("A"), mask))
    t.alpha_composite(over)


def fgband(t, w, h, col, n=9, seed=7, height=0.07):
    """Dark foreground band with grass/rebar silhouettes (near layer)."""
    rnd = random.Random(seed)
    d = _BD(t)
    bh = h * height
    pts = [(0, h)]
    for i in range(n + 1):
        pts.append((w * i / float(n), h - bh * (0.55 + 0.55 * rnd.random())))
    pts.append((w, h))
    d.polygon(pts, fill=col + (255,))


def _star4(d, cx, cy, r, fill):
    d.polygon([(cx, cy - r), (cx + r * 0.30, cy - r * 0.30), (cx + r, cy),
               (cx + r * 0.30, cy + r * 0.30), (cx, cy + r),
               (cx - r * 0.30, cy + r * 0.30), (cx - r, cy),
               (cx - r * 0.30, cy - r * 0.30)], fill=fill)


def _drone(t, cx, cy, s, body=(206, 210, 216)):
    d = _BD(t)
    for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        px, py = cx + sx * s * 1.45, cy + sy * s * 0.80
        d.line([(cx, cy), (px, py)], fill=_dark(body, 0.40) + (255,), width=1)
        d.ellipse([px - s * 0.72, py - s * 0.16, px + s * 0.72, py + s * 0.16],
                  fill=_light(body, 0.22) + (210,))
    d.ellipse([cx - s, cy - s * 0.50, cx + s, cy + s * 0.50],
              fill=body + (255,))
    d.ellipse([cx - s * 0.60, cy - s * 0.38, cx + s * 0.26, cy + s * 0.06],
              fill=_light(body, 0.45) + (255,))
    glow(t, cx, cy - s * 0.60, s * 0.50, (255, 70, 60), 150, blur=s * 0.45)
    d.ellipse([cx - s * 0.11, cy - s * 0.72, cx + s * 0.11, cy - s * 0.48],
              fill=(255, 92, 78, 255))


def _piece(d, cx, base, s, col, kind, hi=None, sh=None):
    hi = _light(col, 0.5) if hi is None else hi
    sh = _dark(col, 0.45) if sh is None else sh
    d.polygon([(cx - s * 0.34, base), (cx - s * 0.20, base - s * 0.52),
               (cx + s * 0.20, base - s * 0.52), (cx + s * 0.34, base)],
              fill=col + (255,))
    d.ellipse([cx - s * 0.21, base - s * 0.82, cx + s * 0.21, base - s * 0.36],
              fill=col + (255,))
    d.ellipse([cx - s * 0.15, base - s * 0.76, cx + s * 0.02, base - s * 0.50],
              fill=hi + (150,))
    d.polygon([(cx + s * 0.10, base - s * 0.46),
               (cx + s * 0.20, base - s * 0.52), (cx + s * 0.34, base),
               (cx + s * 0.16, base)], fill=sh + (110,))
    if kind == "king":
        d.line([(cx, base - s * 1.02), (cx, base - s * 0.80)],
               fill=col + (255,), width=1)
        d.line([(cx - s * 0.10, base - s * 0.92),
                (cx + s * 0.10, base - s * 0.92)],
               fill=col + (255,), width=1)
    elif kind == "queen":
        for dx in (-0.17, 0.0, 0.17):
            d.polygon([(cx + dx * s - 1.1, base - s * 0.80),
                       (cx + dx * s, base - s * 0.99),
                       (cx + dx * s + 1.1, base - s * 0.80)],
                      fill=col + (255,))
    elif kind == "rook":
        d.rectangle([cx - s * 0.20, base - s * 0.99, cx + s * 0.20,
                     base - s * 0.80], fill=col + (255,))
        d.rectangle([cx - s * 0.20, base - s * 0.99, cx - s * 0.06,
                     base - s * 0.90], fill=hi + (110,))


def scene_blast(d, x, y, w, h):
    """Kunar: blue noon, shaded school, layered smoke, hot blast core."""
    t, dd = _sheet(w, h, (0, 0, 0))
    sky_lo = (220, 232, 234)
    grad(t, dd, [0, 0, w, h * 0.82],
         [(0.0, (96, 156, 200, 255)), (0.42, (150, 194, 220, 255)),
          (0.78, (198, 222, 232, 255)), (1.0, sky_lo + (255,))])
    glow(t, w * 0.80, h * 0.24, h * 0.30, (255, 236, 190), 55, blur=h * 0.26)
    cloud(t, w * 0.20, h * 0.22, h * 0.15, (255, 255, 255), 58, 11)
    cloud(t, w * 0.56, h * 0.14, h * 0.11, (255, 255, 255), 44, 12)
    gy = int(h * 0.80)
    ridge(t, dd, -2, w + 2, gy - 1, h * 0.30,
          _mix((126, 146, 158), sky_lo, 0.56), 0.4, 40)
    ridge(t, dd, -2, w + 2, gy, h * 0.20,
          _mix((96, 122, 118), sky_lo, 0.32), 2.1, 36)
    grad(t, dd, [0, gy - 2, w, h],
         [(0.0, (188, 170, 130, 255)), (0.4, (172, 152, 112, 255)),
          (1.0, (134, 114, 82, 255))])
    # school: wall gradient + turned side + curved roof + lit windows
    sx0, sx1 = w * 0.02, w * 0.44
    st = gy - h * 0.38
    castpoly(t, [(sx0 + 1, gy), (sx1 + w * 0.07, gy + 1),
                 (sx1 + w * 0.08, gy + 3), (sx0 + w * 0.01, gy + 3)], 95, 1.4)
    facade(t, dd, sx0, st, sx1, gy, (252, 244, 226), (204, 188, 160), 0.11)
    roof_gable(t, dd, sx0 - 3, st - h * 0.11, sx1 + 3, st,
               (192, 58, 42), (120, 32, 26), 0.06)
    win_grid(t, dd, sx0 + w * 0.025, st + h * 0.055, sx1 - w * 0.035,
             gy - h * 0.075, 3, 2, 101, 0.45)
    dx0, dx1 = w * 0.198, w * 0.236
    dd.rectangle([dx0 - 2.5, gy - h * 0.185, dx1 + 2.5, gy],
                 fill=(200, 184, 156, 255))
    dd.rectangle([dx0 - 1.2, gy - h * 0.175, dx1 + 1.2, gy],
                 fill=(232, 220, 198, 255))
    dd.rectangle([dx0, gy - h * 0.165, dx1, gy + 0.5],
                 fill=(40, 54, 78, 255))
    dd.rectangle([dx0, gy - h * 0.165, dx0 + w * 0.008, gy],
                 fill=(70, 88, 114, 255))
    # rubble blocks with shaded faces
    for fx, bw_, bh_ in ((0.485, 0.075, 0.13), (0.545, 0.055, 0.085),
                         (0.455, 0.040, 0.060)):
        bx0 = w * fx
        by0 = gy - h * bh_
        gshape(t, [(bx0, by0), (bx0 + w * bw_, by0 - 1),
                   (bx0 + w * bw_, gy), (bx0, gy)],
               (172, 166, 152), (116, 110, 100))
        dd.rectangle([bx0 + w * bw_ - w * 0.008, by0, bx0 + w * bw_, gy],
                     fill=(56, 52, 48, 255))
    # layered smoke, back to front, then the blast
    bxx, byy = w * 0.79, gy - h * 0.17
    smoke_puff(t, bxx + w * 0.01, byy - h * 0.42, h * 0.13,
               (196, 192, 184), 165)
    smoke_puff(t, bxx - w * 0.03, byy - h * 0.28, h * 0.16,
               (162, 156, 148), 185)
    smoke_puff(t, bxx + w * 0.02, byy - h * 0.12, h * 0.18,
               (120, 112, 104), 195)
    burst_layers(t, bxx, byy, h * 0.13, rays=11, phase=0.2)
    # ambulance, with wheels and contact shadow
    ax, aw = w * 0.66, w * 0.20
    drop(t, ax + aw * 0.5, gy + 1.5, aw * 0.55, h * 0.022, 110, 1.0)
    gshape(t, [(ax, gy - h * 0.14), (ax + aw * 0.68, gy - h * 0.14),
               (ax + aw * 0.68, gy), (ax, gy)],
           (255, 255, 255), (200, 206, 210))
    gshape(t, [(ax + aw * 0.66, gy - h * 0.19), (ax + aw, gy - h * 0.19),
               (ax + aw, gy), (ax + aw * 0.66, gy)],
           (240, 244, 244), (206, 212, 214))
    dd.rectangle([ax + aw * 0.71, gy - h * 0.17, ax + aw * 0.95,
                  gy - h * 0.10], fill=(118, 162, 194, 255))
    dd.rectangle([ax + aw * 0.10, gy - h * 0.10, ax + aw * 0.24,
                  gy - h * 0.045], fill=(190, 42, 38, 255))
    dd.rectangle([ax + aw * 0.145, gy - h * 0.125, ax + aw * 0.195,
                  gy - h * 0.02], fill=(190, 42, 38, 255))
    for wx in (ax + aw * 0.15, ax + aw * 0.83):
        dd.ellipse([wx - w * 0.012, gy - 1.4, wx + w * 0.012, gy + 3.2],
                   fill=(28, 28, 32, 255))
    grain(t, 20, 20261128, 0, h)
    print_tooth(t, 22, 3, 20261300)
    _blit(d, t, x, y)


def scene_vote(d, x, y, w, h):
    """Taiwan: blue city haze, 3 skyline layers, shaft tower, red ballot box."""
    t, dd = _sheet(w, h, (0, 0, 0))
    sky_lo = (226, 230, 226)
    grad(t, dd, [0, 0, w, h],
         [(0.0, (142, 174, 200, 255)), (0.50, (194, 208, 218, 255)),
          (1.0, sky_lo + (255,))])
    gy = int(h * 0.84)
    cloud(t, w * 0.76, h * 0.16, h * 0.14, (255, 255, 255), 50, 21)
    rnd = random.Random(20261128)
    for layer, (fade, base_y, hmin, hmax, col) in enumerate((
            (0.64, gy - h * 0.02, 0.17, 0.44, (128, 146, 164)),
            (0.34, gy + 1, 0.24, 0.54, (92, 108, 126)),
            (0.08, gy + 3, 0.28, 0.46, (56, 70, 86)))):
        bx = -3.0
        i = 0
        while bx < w:
            bw_ = w * (0.050 + 0.040 * ((i * 5) % 4) / 3.0)
            bh_ = h * (hmin + (hmax - hmin) * rnd.random())
            c = _mix(col, sky_lo, fade)
            dd.rectangle([bx, base_y - bh_, bx + bw_, base_y], fill=c + (255,))
            dd.rectangle([bx + bw_ * 0.76, base_y - bh_, bx + bw_, base_y],
                         fill=_dark(c, 0.16) + (255,))
            if layer == 2:
                win_grid(t, dd, bx + bw_ * 0.10, base_y - bh_ + 2,
                         bx + bw_ * 0.68, base_y - 1.5, 2, 3,
                         300 + i, 0.28, (255, 214, 146), (84, 98, 114))
                if i % 3 == 0:
                    dd.rectangle([bx + bw_ * 0.48, base_y - bh_ - h * 0.06,
                                  bx + bw_ * 0.52, base_y - bh_],
                                 fill=c + (255,))
            bx += bw_ + w * 0.010
            i += 1
    grad(t, dd, [0, gy, w, h],
         [(0.0, (158, 160, 158, 255)), (1.0, (112, 114, 114, 255))])
    # Taipei 101: straight-sided shaft, flat roof, vertical window bays
    tx = w * 0.265
    top = h * 0.13
    hw = w * 0.052
    castpoly(t, [(tx - hw * 1.1, gy), (tx + hw * 1.6, gy + 1),
                 (tx + hw * 1.75, gy + 3), (tx - hw * 0.95, gy + 3)], 100, 1.3)
    body = [(tx - hw, top), (tx + hw, top), (tx + hw * 1.10, gy),
            (tx - hw * 1.10, gy)]
    gshape(t, body, (40, 158, 142), (6, 76, 82))
    dd.polygon([(tx + hw * 0.34, top), (tx + hw, top), (tx + hw * 1.10, gy),
                (tx + hw * 0.40, gy)], fill=(4, 52, 58, 255))
    dd.polygon([(tx - hw, top), (tx - hw * 0.86, top), (tx - hw * 0.94, gy),
                (tx - hw * 1.10, gy)], fill=(132, 206, 190, 255))
    # vertical window bays: continuous mullions, lit cells
    for i in range(5):
        bx0 = tx - hw * 0.74 + i * hw * 0.34
        win_grid(t, dd, bx0, top + h * 0.02, bx0 + hw * 0.24, gy - h * 0.02,
                 1, 9, 420 + i, 0.42, (255, 218, 146), (6, 64, 70),
                 margin=0.14)
    # shallow setback ledges every third floor (subtle, not cone-like)
    for i in range(4):
        yy = top + h * (0.10 + 0.155 * i)
        dd.rectangle([tx - hw * 1.04, yy, tx + hw * 1.06, yy + h * 0.012],
                     fill=(96, 190, 174, 255))
        dd.rectangle([tx - hw * 1.04, yy + h * 0.008, tx + hw * 1.06,
                      yy + h * 0.012], fill=(18, 92, 96, 200))
    # flat roof, parapet, stepped crown block, antenna
    dd.rectangle([tx - hw * 1.02, top - h * 0.022, tx + hw * 1.02, top + 0.5],
                 fill=(150, 208, 198, 255))
    dd.rectangle([tx - hw * 0.62, top - h * 0.075, tx + hw * 0.62, top],
                 fill=(36, 132, 128, 255))
    dd.rectangle([tx - hw * 0.62, top - h * 0.075, tx + hw * 0.62,
                  top - h * 0.066], fill=(170, 216, 206, 230))
    dd.rectangle([tx - w * 0.004, top - h * 0.185, tx + w * 0.004,
                  top - h * 0.070], fill=(186, 210, 206, 255))
    # saturated red ballot box = the single focal point
    bx0, bx1 = w * 0.545, w * 0.735
    by0, by1 = gy - h * 0.32, gy
    drop(t, (bx0 + bx1) / 2 + w * 0.012, gy + 1.5, (bx1 - bx0) * 0.60,
         h * 0.030, 125, 1.2)
    gshape(t, [(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)],
           (222, 62, 46), (140, 24, 24))
    dd.rectangle([bx1 - (bx1 - bx0) * 0.20, by0, bx1, by1],
                 fill=(92, 12, 14, 255))
    dd.rectangle([bx0, by0, bx1, by0 + h * 0.045], fill=(112, 20, 20, 255))
    dd.rectangle([bx0, by0 + h * 0.045, bx1, by0 + h * 0.058],
                 fill=(248, 132, 108, 220))
    dd.rectangle([bx0 + (bx1 - bx0) * 0.26, by0 - h * 0.010,
                  bx0 + (bx1 - bx0) * 0.74, by0 + h * 0.030],
                 fill=(48, 18, 18, 255))
    # white ballot with green tick, pushed into the slot
    px0, px1 = bx0 + (bx1 - bx0) * 0.32, bx0 + (bx1 - bx0) * 0.68
    gshape(t, [(px0, by0 - h * 0.20), (px1, by0 - h * 0.23),
               (px1, by0 + h * 0.02), (px0, by0 + h * 0.02)],
           (255, 255, 255), (208, 212, 208))
    dd.line([(px0 + 2.5, by0 - h * 0.10), (px0 + 6, by0 - h * 0.045),
             (px1 - 3.5, by0 - h * 0.175)],
            fill=(22, 112, 58, 255), width=max(2, int(h * 0.022)))
    # two small flags
    for fx, col in ((w * 0.055, (30, 104, 58)), (w * 0.93, (34, 56, 110))):
        dd.line([(fx, h * 0.36), (fx, gy)], fill=(86, 84, 80, 255), width=1)
        dd.polygon([(fx, h * 0.36), (fx + w * 0.042, h * 0.375),
                    (fx, h * 0.405)], fill=col + (255,))
    grain(t, 19, 20261129, 0, h)
    print_tooth(t, 22, 3, 20261301)
    _blit(d, t, x, y)


def scene_parliament(d, x, y, w, h):
    """Victoria: orange dusk, graded golden dome, shadowed steps, figures."""
    t, dd = _sheet(w, h, (0, 0, 0))
    grad(t, dd, [0, 0, w, h],
         [(0.0, (168, 144, 172, 255)), (0.32, (234, 178, 144, 255)),
          (0.58, (250, 212, 164, 255)), (1.0, (252, 232, 196, 255))])
    glow(t, w * 0.84, h * 0.28, h * 0.24, (255, 206, 140), 80, blur=h * 0.20)
    dd.ellipse([w * 0.818, h * 0.225, w * 0.848, h * 0.285],
               fill=(255, 234, 180, 255))
    cloud(t, w * 0.22, h * 0.20, h * 0.12, (255, 226, 206), 62, 31)
    cloud(t, w * 0.60, h * 0.13, h * 0.09, (255, 232, 214), 48, 32)
    gy = int(h * 0.81)
    ridge(t, dd, -2, w + 2, gy - h * 0.01, h * 0.17,
          _mix((132, 112, 128), (252, 232, 196), 0.55), 1.2, 30)
    grad(t, dd, [0, gy - h * 0.02, w, h],
         [(0.0, (108, 152, 96, 255)), (0.5, (72, 120, 74, 255)),
          (1.0, (44, 84, 56, 255))])
    cx = w * 0.50
    roof = gy - h * 0.34
    bay = w * 0.20
    castpoly(t, [(cx - bay, gy), (cx + bay + w * 0.05, gy + 1),
                 (cx + bay + w * 0.06, gy + 4), (cx - bay, gy + 4)], 96, 1.6)
    # drum, graded dome, lantern, finial
    dd.rectangle([cx - bay * 0.46, roof - h * 0.02, cx + bay * 0.46, roof + 1],
                 fill=(208, 190, 152, 255))
    # shallow ribbed dome sitting on a drum (reads architectural, not lunar)
    drx, dry = bay * 0.50, h * 0.115
    dby = roof + h * 0.010
    dd.rectangle([cx - drx * 0.82, dby - h * 0.035, cx + drx * 0.82, dby],
                 fill=(224, 208, 174, 255))
    dd.rectangle([cx - drx * 0.82, dby - h * 0.035, cx + drx * 0.82,
                  dby - h * 0.027], fill=(200, 184, 152, 220))
    for i in range(5):
        wx_ = cx - drx * 0.60 + i * drx * 0.30
        dd.rectangle([wx_, dby - h * 0.030, wx_ + drx * 0.10,
                      dby - h * 0.008], fill=(158, 144, 118, 220))
    mask = Image.new("L", t.size, 0)
    ImageDraw.Draw(mask).pieslice([cx - drx, dby - dry, cx + drx, dby],
                                  180, 360, fill=255)
    dome = Image.new("RGBA", t.size, (0, 0, 0, 0))
    dg = ImageDraw.Draw(dome)
    dg.pieslice([cx - drx, dby - dry, cx + drx, dby + 1], 180, 360,
                fill=(232, 186, 86, 255))
    sh = Image.new("RGBA", t.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).pieslice([cx + drx * 0.02, dby - dry * 1.05,
                                 cx + drx * 1.30, dby + dry],
                                270, 390, fill=(152, 108, 48, 175))
    sh.putalpha(ImageChops.multiply(sh.getchannel("A"), mask))
    dome.alpha_composite(sh)
    dh = Image.new("RGBA", t.size, (0, 0, 0, 0))
    ImageDraw.Draw(dh).pieslice([cx - drx * 0.92, dby - dry * 1.10,
                                 cx + drx * 0.30, dby - dry * 0.10],
                                180, 330, fill=(255, 226, 150, 185))
    dh.putalpha(ImageChops.multiply(dh.getchannel("A"), mask))
    dome.alpha_composite(dh)
    dg = ImageDraw.Draw(dome)
    for i in range(1, 6):
        f = i / 6.0
        rx_ = drx * f
        ry_ = dry * (1.0 - f * f) ** 0.5
        dg.arc([cx - rx_, dby - ry_, cx + rx_, dby + ry_], 180, 360,
               fill=(158, 116, 56, 155), width=1)
    t.alpha_composite(dome)
    dd.rectangle([cx - w * 0.006, roof - h * 0.19, cx + w * 0.006,
                  roof - h * 0.115], fill=(222, 178, 94, 255))
    dd.ellipse([cx - w * 0.013, roof - h * 0.215, cx + w * 0.013,
                roof - h * 0.175], fill=(248, 206, 104, 255))
    dd.rectangle([cx - w * 0.006, roof - h * 0.19, cx + w * 0.006,
                  roof - h * 0.125], fill=(228, 212, 178, 255))
    dd.ellipse([cx - w * 0.011, roof - h * 0.215, cx + w * 0.011,
                roof - h * 0.180], fill=(240, 196, 100, 255))
    # pediment + entablature + wall
    gshape(t, [(cx - bay * 1.02, roof + 1.5), (cx, roof - h * 0.075),
               (cx + bay * 1.02, roof + 1.5)],
           (250, 242, 224), (226, 212, 186))
    dd.line([(cx - bay * 1.02, roof + 1.5), (cx, roof - h * 0.075),
             (cx + bay * 1.02, roof + 1.5)],
            fill=(196, 180, 154, 255), width=1)
    gshape(t, [(cx - bay * 1.06, roof + 2), (cx + bay * 1.06, roof + 2),
               (cx + bay * 1.06, gy - h * 0.055),
               (cx - bay * 1.06, gy - h * 0.055)],
           (246, 236, 214), (208, 194, 168))
    dd.rectangle([cx + bay * 0.84, roof + 2, cx + bay * 1.06, gy - h * 0.055],
                 fill=(158, 142, 118, 150))
    dd.rectangle([cx - bay * 1.06, gy - h * 0.075, cx + bay * 1.06,
                  gy - h * 0.055], fill=(198, 184, 158, 255))
    # columns with a shadowed right third and a dark reveal behind
    for i in range(6):
        colx = cx - bay * 0.84 + i * bay * 0.336
        cwid = bay * 0.105
        dd.rectangle([colx, roof + h * 0.032, colx + cwid, gy - h * 0.072],
                     fill=(240, 230, 208, 255))
        dd.rectangle([colx + cwid * 0.58, roof + h * 0.032,
                      colx + cwid, gy - h * 0.072],
                     fill=(182, 168, 144, 235))
        dd.rectangle([colx - 1, roof + h * 0.026, colx + cwid + 1,
                      roof + h * 0.038], fill=(224, 212, 188, 255))
        dd.rectangle([colx - 1, gy - h * 0.082, colx + cwid + 1,
                      gy - h * 0.070], fill=(214, 202, 178, 255))
    # central dark doorway
    dd.rectangle([cx - bay * 0.10, gy - h * 0.16, cx + bay * 0.10,
                  gy - h * 0.055], fill=(86, 78, 66, 255))
    dd.rectangle([cx - bay * 0.10, gy - h * 0.16, cx + bay * 0.10,
                  gy - h * 0.145], fill=(120, 110, 94, 255))
    # steps with per-tread shadow
    for i in range(4):
        sx0 = cx - bay * 1.16 - i * w * 0.010
        sx1 = cx + bay * 1.16 + i * w * 0.010
        yy = gy - h * 0.055 + i * h * 0.0135
        dd.rectangle([sx0, yy, sx1, yy + h * 0.0135],
                     fill=(208, 196, 174, 255))
        dd.rectangle([sx0, yy + h * 0.0095, sx1, yy + h * 0.0135],
                     fill=(162, 150, 130, 220))
    # flag on a pole, left
    fx = w * 0.075
    dd.line([(fx, h * 0.32), (fx, gy)], fill=(96, 92, 88, 255), width=1)
    gshape(t, [(fx, h * 0.32), (fx + w * 0.055, h * 0.336),
               (fx + w * 0.055, h * 0.386), (fx, h * 0.374)],
           (42, 62, 128), (24, 38, 88))
    for sxx, syy in ((0.014, 0.014), (0.034, 0.012), (0.024, 0.026),
                     (0.010, 0.040), (0.040, 0.036)):
        dd.ellipse([fx + w * sxx - 1, h * 0.32 + h * syy - 1,
                    fx + w * sxx + 1, h * 0.32 + h * syy + 1],
                   fill=(246, 246, 244, 255))
    # two silhouettes, long shadows on the lawn
    for px, ph in ((w * 0.80, h * 0.19), (w * 0.865, h * 0.16)):
        castpoly(t, [(px - w * 0.006, gy), (px + w * 0.055, gy - 1),
                     (px + w * 0.060, gy + 2), (px - w * 0.004, gy + 2)],
                 105, 1.2)
        hr = w * 0.0085
        hy = gy - ph
        dd.ellipse([px - hr, hy - hr * 1.15, px + hr, hy + hr * 0.85],
                   fill=(34, 38, 64, 255))
        dd.rectangle([px - hr * 0.30, hy - hr * 0.1, px + hr * 0.30,
                      hy + hr * 0.9], fill=(34, 38, 64, 255))
        dd.polygon([(px - hr * 1.5, hy + h * 0.045), (px - hr * 1.05, hy + h * 0.006),
                    (px + hr * 1.05, hy + h * 0.006), (px + hr * 1.5, hy + h * 0.045)],
                   fill=(34, 38, 64, 255))
        dd.line([(px - hr * 0.55, hy + h * 0.030), (px - hr * 0.9, gy)],
                fill=(34, 38, 64, 255), width=2)
        dd.line([(px + hr * 0.55, hy + h * 0.030), (px + hr * 0.95, gy)],
                fill=(34, 38, 64, 255), width=2)
        dd.line([(px + hr * 1.2, hy + h * 0.012), (px + hr * 2.3, hy + h * 0.026)],
                fill=(34, 38, 64, 255), width=2)
    grain(t, 20, 20261130, 0, h)
    print_tooth(t, 22, 3, 20261302)
    _blit(d, t, x, y)


def scene_shop(d, x, y, w, h):
    """Black Friday: teal storefront, lit window, striped awning, red bag."""
    t, dd = _sheet(w, h, (0, 0, 0))
    grad(t, dd, [0, 0, w, h],
         [(0.0, (12, 50, 56, 255)), (0.55, (18, 70, 74, 255)),
          (1.0, (26, 90, 90, 255))])
    gy = int(h * 0.88)
    # shop window, warm interior
    wx0, wx1 = w * 0.04, w * 0.62
    wy0, wy1 = h * 0.30, gy - h * 0.02
    glow(t, (wx0 + wx1) / 2, (wy0 + wy1) / 2, (wx1 - wx0) * 0.48,
         (255, 196, 116), 62, blur=h * 0.13)
    gshape(t, [(wx0, wy0), (wx1, wy0), (wx1, wy1), (wx0, wy1)],
           (255, 224, 168), (234, 180, 118))
    dd.rectangle([wx0, wy0, wx1, wy0 + 0.8], fill=(16, 46, 52, 255))
    dd.line([(wx0 + (wx1 - wx0) * 0.52, wy0), (wx0 + (wx1 - wx0) * 0.52, wy1)],
            fill=(16, 50, 54, 220), width=1)
    for i in range(3):
        yy = wy0 + (wy1 - wy0) * (0.24 + 0.25 * i)
        dd.line([(wx0 + 1, yy), (wx1 - 1, yy)], fill=(180, 132, 88, 120))
    # awning: stripes, dark underside shadow, scallops
    ay0, ay1 = h * 0.14, h * 0.30
    for i in range(7):
        col = (192, 44, 36) if i % 2 == 0 else (246, 238, 224)
        dd.rectangle([i * w / 7.0, ay0, (i + 1) * w / 7.0, ay1],
                     fill=col + (255,))
        dd.rectangle([i * w / 7.0, ay1 - h * 0.045, (i + 1) * w / 7.0, ay1],
                     fill=_dark(col, 0.26) + (120,))
    dd.rectangle([0, ay1, w, ay1 + h * 0.022], fill=(24, 34, 38, 120))
    for i in range(7):
        cxx = (i + 0.5) * w / 7.0
        dd.ellipse([cxx - w * 0.0715, ay1 - h * 0.016, cxx + w * 0.0715,
                    ay1 + h * 0.026],
                   fill=((192, 44, 36) if i % 2 == 0
                         else (246, 238, 224)) + (255,))
        dd.rectangle([cxx - w * 0.0715, ay1 + h * 0.010, cxx + w * 0.0715,
                      ay1 + h * 0.026], fill=(20, 30, 34, 70))
    # white sign, text sized to the sign
    sg0, sg1 = w * 0.40, w * 0.88
    sy0, sy1 = h * 0.34, h * 0.72
    drop(t, (sg0 + sg1) / 2, sy1 + h * 0.035, (sg1 - sg0) * 0.52,
         h * 0.030, 110, 1.2)
    gshape(t, [(sg0, sy0), (sg1, sy0), (sg1, sy1), (sg0, sy1)],
           (255, 255, 255), (222, 220, 210))
    dd.rectangle([sg0, sy0, sg1, sy0 + h * 0.035], fill=(180, 34, 34, 255))
    f1 = sans_b(max(7, int(w * 0.056)))
    f2 = sans_b(max(6, int(w * 0.038)))
    dd.text((sg0 + w * 0.020, sy0 + h * 0.090), "$13.1bn", font=f1,
            fill=(176, 30, 30))
    dd.text((sg0 + w * 0.038, sy1 - h * 0.190), "ONLINE", font=f2,
            fill=(26, 26, 26))
    # shopping bag: cast shadow, body gradient, turned side, rope handle
    bx0, bx1 = w * 0.06, w * 0.34
    by0, by1 = gy - h * 0.40, gy - h * 0.01
    drop(t, (bx0 + bx1) / 2 + w * 0.02, by1 + h * 0.035,
         (bx1 - bx0) * 0.55, h * 0.028, 130, 1.2)
    gshape(t, [(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)],
           (222, 60, 46), (152, 26, 24))
    # rope handles, drawn over the body so both ends read
    for hx0 in (0.24, 0.52):
        dd.arc([bx0 + (bx1 - bx0) * hx0, by0 - h * 0.135,
                bx0 + (bx1 - bx0) * (hx0 + 0.24), by0 + h * 0.055],
               182, 358, fill=(232, 208, 170, 255),
               width=max(2, int(h * 0.036)))
        dd.arc([bx0 + (bx1 - bx0) * hx0, by0 - h * 0.135,
                bx0 + (bx1 - bx0) * (hx0 + 0.24), by0 + h * 0.055],
               182, 358, fill=(176, 146, 108, 200),
               width=max(1, int(h * 0.014)))
    dd.rectangle([bx1 - (bx1 - bx0) * 0.20, by0, bx1, by1],
                 fill=(92, 14, 16, 110))
    dd.line([(bx0 + 1, by0), (bx1 - 1, by0)],
            fill=(255, 152, 132, 230), width=1)
    dd.rectangle([bx0 + (bx1 - bx0) * 0.28, by0 + h * 0.17,
                  bx0 + (bx1 - bx0) * 0.72, by0 + h * 0.25],
                 fill=(255, 238, 222, 140))
    # gold discount medallion
    mcx, mcy, mr = w * 0.895, h * 0.22, min(w * 0.060, h * 0.195)
    sphere(t, mcx, mcy, mr, (198, 152, 54), 0.5, 0.38)
    f3 = sans_b(max(6, int(w * 0.042)))
    dd.text((mcx - w * 0.014, mcy - h * 0.085), "%", font=f3,
            fill=(255, 250, 236, 255))
    grain(t, 19, 20261201, 0, h)
    print_tooth(t, 22, 3, 20261303)
    _blit(d, t, x, y)


def scene_balloon(d, x, y, w, h):
    """Macy's: morning blue, faded skyline, three shaded balloons, crowd."""
    t, dd = _sheet(w, h, (0, 0, 0))
    grad(t, dd, [0, 0, w, h],
         [(0.0, (110, 166, 210, 255)), (0.5, (172, 206, 228, 255)),
          (1.0, (224, 234, 236, 255))])
    gy = int(h * 0.88)
    cloud(t, w * 0.15, h * 0.20, h * 0.13, (255, 255, 255), 62, 41)
    cloud(t, w * 0.86, h * 0.26, h * 0.09, (255, 255, 255), 48, 42)
    for fade, base_y, tint, n in ((0.58, gy - h * 0.02, (150, 170, 186), 6),
                                  (0.22, gy + 1, (104, 122, 142), 5)):
        bw_ = w / float(n)
        for i in range(n):
            bh_ = h * (0.24 + 0.20 * ((i * 3 + 1) % 4) / 3.0)
            bx0 = i * bw_ + 1
            c = _mix(tint, (224, 234, 236), fade)
            dd.rectangle([bx0, base_y - bh_, bx0 + bw_ - 2, base_y],
                         fill=c + (255,))
            dd.rectangle([bx0 + bw_ * 0.72, base_y - bh_, bx0 + bw_ - 2,
                          base_y], fill=_dark(c, 0.14) + (255,))
            if fade < 0.3:
                win_grid(t, dd, bx0 + 2, base_y - bh_ + 2, bx0 + bw_ - 3,
                         base_y - 1.5, 2, 3, 500 + i, 0.45)
    grad(t, dd, [0, gy, w, h],
         [(0.0, (106, 106, 110, 255)), (1.0, (70, 70, 76, 255))])
    # three balloons: sphere() on a square radius, strings with tension
    br = min(h * 0.155, w * 0.085)
    for cxb, cyb, rs, col, tilt in (
            (w * 0.20, h * 0.31, 1.00, (236, 112, 138), -0.02),
            (w * 0.50, h * 0.23, 0.92, (238, 188, 70), 0.02),
            (w * 0.79, h * 0.33, 0.86, (84, 140, 212), 0.01)):
        rr = br * rs
        dd.line([(cxb, cyb + rr), (cxb + w * tilt, gy - h * 0.05)],
                fill=(88, 88, 92, 230), width=1)
        sphere(t, cxb, cyb, rr, col, 0.52, 0.36)
    # confetti, seeded
    rnd = random.Random(20261202)
    for i in range(20):
        cx = rnd.uniform(2, w - 2)
        cy = rnd.uniform(2, h * 0.60)
        col = ((228, 60, 48), (250, 208, 96), (40, 110, 74),
               (58, 84, 168), (240, 130, 150))[i % 5]
        dd.rectangle([cx, cy, cx + 1.3, cy + 2.2], fill=col + (225,))
    # crowd with contact shadows
    rnd = random.Random(20261203)
    cxx = 4.0
    while cxx < w - 4:
        hh = h * (0.09 + 0.08 * rnd.random())
        drop(t, cxx + 1, gy + 1.5, 3.4, h * 0.020, 120, 0.8)
        dd.ellipse([cxx - 1.5, gy - hh - 2.0, cxx + 1.5, gy - hh + 0.9],
                   fill=(28, 32, 50, 255))
        dd.polygon([(cxx - 2.2, gy), (cxx - 1.9, gy - hh),
                    (cxx + 1.9, gy - hh), (cxx + 2.2, gy)],
                   fill=(28, 32, 50, 255))
        cxx += 4.4
    grain(t, 20, 20261204, 0, h)
    print_tooth(t, 22, 3, 20261304)
    _blit(d, t, x, y)


def scene_scales(d, x, y, w, h):
    """Falklands: pale stone court, stippled facade, brass scales, gavel."""
    t, dd = _sheet(w, h, (0, 0, 0))
    sky_lo = (240, 236, 224)
    grad(t, dd, [0, 0, w, h],
         [(0.0, (178, 194, 206, 255)), (0.6, (222, 222, 216, 255)),
          (1.0, sky_lo + (255,))])
    gy = int(h * 0.88)
    cloud(t, w * 0.74, h * 0.16, h * 0.11, (255, 255, 255), 55, 51)
    ridge(t, dd, -2, w + 2, gy - h * 0.02, h * 0.14,
          _mix((140, 150, 148), sky_lo, 0.58), 0.8, 26)
    grad(t, dd, [0, gy - h * 0.02, w, h],
         [(0.0, (166, 154, 130, 255)), (1.0, (120, 110, 92, 255))])
    cx = w * 0.44
    bx0, bx1 = w * 0.04, w * 0.86
    bt = h * 0.28
    castpoly(t, [(bx0, gy), (bx1 + w * 0.06, gy + 1),
                 (bx1 + w * 0.07, gy + 4), (bx0, gy + 4)], 92, 1.6)
    facade(t, dd, bx0, bt, bx1, gy, (244, 238, 222), (198, 188, 164), 0.09)
    stipple(t, [(bx0, bt), (bx1, bt), (bx1, gy), (bx0, gy)],
            (172, 162, 140), 110, 20261205)
    dd.rectangle([bx0, bt - h * 0.020, bx1, bt + h * 0.010],
                 fill=(224, 216, 198, 255))
    dd.rectangle([bx0, bt + h * 0.010, bx1, bt + h * 0.020],
                 fill=(150, 140, 120, 220))
    # pediment, stippled
    gshape(t, [(bx0 + w * 0.14, bt), (cx, bt - h * 0.115),
               (bx1 - w * 0.14, bt)],
           (246, 240, 226), (212, 202, 182))
    dd.line([(bx0 + w * 0.14, bt), (cx, bt - h * 0.115),
             (bx1 - w * 0.14, bt)], fill=(166, 156, 136, 255), width=1)
    # columns: lit face, shaded face, dark reveal
    for i in range(4):
        colx = bx0 + w * 0.115 + i * w * 0.205
        cwid = w * 0.030
        dd.rectangle([colx - 1, bt + h * 0.035, colx + cwid + 1, gy - h * 0.05],
                     fill=(126, 118, 100, 255))
        dd.rectangle([colx, bt + h * 0.035, colx + cwid * 0.62, gy - h * 0.05],
                     fill=(238, 232, 214, 255))
        dd.rectangle([colx + cwid * 0.62, bt + h * 0.035, colx + cwid,
                      gy - h * 0.05], fill=(186, 176, 154, 255))
        dd.rectangle([colx - 1, bt + h * 0.030, colx + cwid + 1,
                      bt + h * 0.040], fill=(224, 216, 198, 255))
    # scales of justice: graded beam, pans, post
    px, py = w * 0.50, h * 0.34
    arm = w * 0.17
    gshape(t, [(px - 1.2, py), (px + 1.2, py), (px + 1.8, gy - h * 0.07),
               (px - 1.8, gy - h * 0.07)],
           (248, 212, 120), (146, 100, 28))
    dd.line([(px - arm, py + h * 0.045), (px + arm, py + h * 0.045)],
            fill=(186, 140, 54, 255), width=max(2, int(h * 0.026)))
    dd.line([(px - arm, py + h * 0.045), (px + arm, py + h * 0.045)],
            fill=(252, 226, 154, 170), width=1)
    dd.ellipse([px - w * 0.010, py + h * 0.020, px + w * 0.010,
                py + h * 0.058], fill=(238, 198, 104, 255))
    for sxx, dlen in ((px - arm, h * 0.115), (px + arm, h * 0.070)):
        dd.line([(sxx, py + h * 0.045), (sxx, py + h * 0.045 + dlen)],
                fill=(178, 132, 50, 255), width=1)
        # pan: shallow dish, lit rim, dark bowl
        gshape(t, [(sxx - w * 0.042, py + h * 0.045 + dlen),
                   (sxx + w * 0.042, py + h * 0.045 + dlen),
                   (sxx + w * 0.026, py + h * 0.045 + dlen + h * 0.040),
                   (sxx - w * 0.026, py + h * 0.045 + dlen + h * 0.040)],
               (244, 206, 116), (140, 96, 26))
        dd.line([(sxx - w * 0.042, py + h * 0.045 + dlen),
                 (sxx + w * 0.042, py + h * 0.045 + dlen)],
                fill=(254, 234, 176, 220), width=1)
    dd.rectangle([px - w * 0.042, gy - h * 0.085, px + w * 0.042,
                  gy - h * 0.055], fill=(172, 128, 46, 255))
    dd.rectangle([px - w * 0.042, gy - h * 0.085, px + w * 0.042,
                  gy - h * 0.078], fill=(240, 202, 122, 200))
    # gavel: head + handle, contact shadow
    gx, gyy = w * 0.855, gy - h * 0.20
    drop(t, gx + 2, gy + 1.5, w * 0.050, h * 0.020, 110, 0.9)
    gshape(t, [(gx - w * 0.040, gyy), (gx + w * 0.040, gyy - 1),
               (gx + w * 0.040, gyy + h * 0.070),
               (gx - w * 0.040, gyy + h * 0.070)],
           (170, 128, 78), (108, 76, 40))
    dd.rectangle([gx - w * 0.040, gyy, gx - w * 0.028, gyy + h * 0.070],
                 fill=(198, 158, 104, 200))
    dd.line([(gx + w * 0.012, gyy + h * 0.055),
             (gx + w * 0.058, gyy + h * 0.185)],
            fill=(124, 90, 50, 255), width=max(2, int(h * 0.030)))
    # flag
    fx = w * 0.015
    dd.line([(fx, h * 0.32), (fx, gy)], fill=(96, 92, 88, 255), width=1)
    dd.rectangle([fx, h * 0.32, fx + w * 0.030, h * 0.375],
                 fill=(34, 54, 110, 255))
    grain(t, 21, 20261206, 0, h)
    print_tooth(t, 22, 3, 20261305)
    _blit(d, t, x, y)


def scene_drone(d, x, y, w, h):
    """Russia: navy gradient night, stars, lit skyline, red-lit drones."""
    t, dd = _sheet(w, h, (0, 0, 0))
    grad(t, dd, [0, 0, w, h],
         [(0.0, (6, 12, 32, 255)), (0.42, (18, 30, 58, 255)),
          (0.74, (44, 56, 86, 255)), (1.0, (62, 68, 94, 255))])
    gy = int(h * 0.86)
    rnd = random.Random(20261207)
    for i in range(26):
        sxx = rnd.uniform(1, w - 1)
        syy = rnd.uniform(1, h * 0.60)
        rr = 0.4 + rnd.random() * 0.9
        dd.ellipse([sxx - rr, syy - rr, sxx + rr, syy + rr],
                   fill=(240, 238, 224, int(110 + 120 * rnd.random())))
    mx, my, mr = w * 0.80, h * 0.20, min(w * 0.042, h * 0.10)
    glow(t, mx, my, mr * 2.6, (200, 214, 240), 60, blur=mr * 1.4)
    dd.ellipse([mx - mr, my - mr, mx + mr, my + mr],
               fill=(238, 238, 214, 255))
    dd.ellipse([mx - mr * 0.40, my - mr * 0.55, mx + mr * 0.55,
                my + mr * 0.15], fill=(214, 216, 196, 255))
    for fade, base_y, tint, n, lit in ((0.55, gy - h * 0.02, (40, 52, 82), 7, 0),
                                       (0.10, gy + 2, (16, 22, 40), 6, 1)):
        bw_ = w / float(n)
        for i in range(n):
            bh_ = h * (0.24 + 0.28 * ((i * 5 + 2) % 4) / 3.0)
            bx0 = i * bw_ + 1
            c = _mix(tint, (62, 68, 94), fade)
            dd.rectangle([bx0, base_y - bh_, bx0 + bw_ - 2, base_y],
                         fill=c + (255,))
            if lit:
                win_grid(t, dd, bx0 + 2, base_y - bh_ + 2, bx0 + bw_ - 3,
                         base_y - 1.5, 2, 3, 600 + i, 0.55,
                         (255, 206, 108), (24, 32, 50))
                if i % 4 == 2:
                    dd.rectangle([bx0 + bw_ * 0.45, base_y - bh_ - h * 0.07,
                                  bx0 + bw_ * 0.49, base_y - bh_],
                                 fill=c + (255,))
    grad(t, dd, [0, gy, w, h],
         [(0.0, (20, 24, 38, 255)), (1.0, (10, 12, 22, 255))])
    glow(t, w * 0.86, gy - h * 0.05, w * 0.20, (255, 128, 44), 110,
         blur=w * 0.11)
    burst_layers(t, w * 0.86, gy - h * 0.10, h * 0.11, rays=9, phase=0.5)
    _drone(t, w * 0.26, h * 0.32, w * 0.036)
    _drone(t, w * 0.55, h * 0.20, w * 0.024)
    _drone(t, w * 0.73, h * 0.42, w * 0.016)
    grain(t, 22, 20261208, 0, h)
    print_tooth(t, 22, 3, 20261306)
    _blit(d, t, x, y)


def scene_shield(d, x, y, w, h):
    """Houthi: night sky, shaded missile body, graded flame, starburst."""
    t, dd = _sheet(w, h, (0, 0, 0))
    grad(t, dd, [0, 0, w, h],
         [(0.0, (8, 14, 34, 255)), (0.48, (24, 36, 62, 255)),
          (1.0, (56, 64, 86, 255))])
    gy = int(h * 0.87)
    rnd = random.Random(20261209)
    for i in range(20):
        sxx = rnd.uniform(1, w - 1)
        syy = rnd.uniform(1, h * 0.58)
        rr = 0.4 + rnd.random() * 0.6
        dd.ellipse([sxx - rr, syy - rr, sxx + rr, syy + rr],
                   fill=(236, 236, 226, 145))
    for fade, base_y, tint, n in ((0.55, gy - h * 0.01, (34, 46, 74), 7),
                                  (0.10, gy + 2, (14, 20, 36), 6)):
        bw_ = w / float(n)
        for i in range(n):
            bh_ = h * (0.22 + 0.24 * ((i * 3 + 1) % 4) / 3.0)
            bx0 = i * bw_ + 1
            c = _mix(tint, (56, 64, 86), fade)
            dd.rectangle([bx0, base_y - bh_, bx0 + bw_ - 2, base_y],
                         fill=c + (255,))
            if fade < 0.2:
                win_grid(t, dd, bx0 + 2, base_y - bh_ + 2, bx0 + bw_ - 3,
                         base_y - 1.5, 2, 2, 700 + i, 0.45)
    grad(t, dd, [0, gy, w, h],
         [(0.0, (24, 28, 40, 255)), (1.0, (12, 14, 22, 255))])
    # flame trail, wide and dark at the tail, hot and tight at the nose
    x0, y0 = w * 0.05, gy - h * 0.05
    x1, y1 = w * 0.60, h * 0.14
    steps = 30
    for i in range(steps):
        f0 = i / float(steps)
        f1 = (i + 1) / float(steps)
        col = _mix((168, 40, 26), (255, 240, 190), f0 ** 0.65)
        wdt = (1.0 - f0) * h * 0.052 + 0.8
        dd.line([(x0 + (x1 - x0) * f0, y0 + (y1 - y0) * f0),
                 (x0 + (x1 - x0) * f1, y0 + (y1 - y0) * f1)],
                fill=col + (int(110 + 130 * f0),), width=max(1, int(wdt * 2)))
    glow(t, x0, y0, w * 0.12, (255, 150, 60), 95, blur=w * 0.07)
    # missile: body with top highlight, dark underside, nose taper, fins
    ang = math.atan2(y1 - y0, x1 - x0)
    ux, uy = math.cos(ang), math.sin(ang)
    nx, ny = -uy, ux
    ln, wd = w * 0.115, h * 0.052
    nose = (x1, y1)
    tail = (x1 - ux * ln, y1 - uy * ln)
    body = [(tail[0] + nx * wd * 0.55, tail[1] + ny * wd * 0.55),
            (nose[0] - ux * ln * 0.30 + nx * wd * 0.55,
             nose[1] - uy * ln * 0.30 + ny * wd * 0.55),
            (nose[0] - ux * ln * 0.20 + nx * wd * 0.24,
             nose[1] - uy * ln * 0.20 + ny * wd * 0.24),
            (nose[0] - ux * ln * 0.20 - nx * wd * 0.24,
             nose[1] - uy * ln * 0.20 - ny * wd * 0.24),
            (nose[0] - ux * ln * 0.30 - nx * wd * 0.55,
             nose[1] - uy * ln * 0.30 - ny * wd * 0.55),
            (tail[0] - nx * wd * 0.55, tail[1] - ny * wd * 0.55)]
    dd.polygon(body, fill=(196, 200, 206, 255))
    dd.polygon([(tail[0] + nx * wd * 0.20, tail[1] + ny * wd * 0.20),
                (nose[0] - ux * ln * 0.28 + nx * wd * 0.20,
                 nose[1] - uy * ln * 0.28 + ny * wd * 0.20),
                (nose[0] - ux * ln * 0.28 - nx * wd * 0.52,
                 nose[1] - uy * ln * 0.28 - ny * wd * 0.52),
                (tail[0] - nx * wd * 0.52, tail[1] - ny * wd * 0.52)],
               fill=(120, 126, 138, 235))
    dd.line([(tail[0] + nx * wd * 0.42, tail[1] + ny * wd * 0.42),
             (nose[0] - ux * ln * 0.30 + nx * wd * 0.42,
              nose[1] - uy * ln * 0.30 + ny * wd * 0.42)],
            fill=(244, 246, 250, 210), width=1)
    for sgn in (-1, 1):
        dd.polygon([(tail[0] + nx * wd * 0.45 * sgn, tail[1] + ny * wd * 0.45 * sgn),
                    (tail[0] - ux * ln * 0.10 + nx * wd * 0.95 * sgn,
                     tail[1] - uy * ln * 0.10 + ny * wd * 0.95 * sgn),
                    (tail[0] - ux * ln * 0.02 - nx * wd * 0.10 * sgn,
                     tail[1] - uy * ln * 0.02 - ny * wd * 0.10 * sgn)],
                   fill=(150, 30, 34, 255))
    burst_layers(t, nose[0], nose[1], h * 0.13, rays=10, phase=0.1)
    for i in range(4):
        f = i / 3.0
        smoke_puff(t, x0 + (x1 - x0) * f * 0.50,
                   y0 + (y1 - y0) * f * 0.50 + h * 0.06,
                   h * (0.045 + 0.025 * f),
                   _mix((104, 104, 108), (170, 170, 170), f * 0.5), 110)
    grain(t, 22, 20261210, 0, h)
    print_tooth(t, 22, 3, 20261307)
    _blit(d, t, x, y)


def scene_clinic(d, x, y, w, h):
    """MSF Gaza: pale blue day, white clinic with shade, ambulance shadow."""
    t, dd = _sheet(w, h, (0, 0, 0))
    sky_lo = (228, 238, 238)
    grad(t, dd, [0, 0, w, h],
         [(0.0, (150, 194, 220, 255)), (0.6, (196, 218, 230, 255)),
          (1.0, sky_lo + (255,))])
    gy = int(h * 0.87)
    cloud(t, w * 0.22, h * 0.16, h * 0.10, (255, 255, 255), 50, 61)
    ridge(t, dd, -2, w + 2, gy - h * 0.01, h * 0.10,
          _mix((152, 162, 160), sky_lo, 0.60), 1.6, 24)
    grad(t, dd, [0, gy - h * 0.01, w, h],
         [(0.0, (188, 178, 154, 255)), (1.0, (138, 128, 106, 255))])
    cx0, cx1 = w * 0.03, w * 0.52
    ct = gy - h * 0.50
    castpoly(t, [(cx0, gy), (cx1 + w * 0.07, gy + 1),
                 (cx1 + w * 0.08, gy + 4), (cx0, gy + 4)], 100, 1.5)
    facade(t, dd, cx0, ct, cx1, gy, (255, 255, 252), (208, 216, 216), 0.11)
    dd.rectangle([cx0 - 1, ct - h * 0.030, cx1 + 1, ct],
                 fill=(228, 232, 230, 255))
    dd.rectangle([cx0 - 1, ct - h * 0.030, cx1 + 1, ct - h * 0.018],
                 fill=(184, 192, 192, 220))
    win_grid(t, dd, cx0 + w * 0.025, ct + h * 0.055, cx1 - w * 0.030,
             gy - h * 0.110, 3, 2, 800, 0.40, (255, 226, 158),
             (106, 140, 166))
    # red cross sign on the roof
    sxx = (cx0 + cx1) / 2
    drop(t, sxx, ct - h * 0.020, w * 0.040, h * 0.010, 70, 0.6)
    dd.rectangle([sxx - w * 0.026, ct - h * 0.125, sxx + w * 0.026,
                  ct - h * 0.045], fill=(252, 252, 248, 255))
    dd.rectangle([sxx - w * 0.017, ct - h * 0.114, sxx + w * 0.017,
                  ct - h * 0.056], fill=(198, 44, 40, 255))
    dd.rectangle([sxx - w * 0.005, ct - h * 0.108, sxx + w * 0.005,
                  ct - h * 0.062], fill=(252, 252, 248, 255))
    dd.rectangle([sxx - w * 0.013, ct - h * 0.092, sxx + w * 0.013,
                  ct - h * 0.078], fill=(252, 252, 248, 255))
    # ambulance: box body, cab, red cross, shadow
    ax, aw = w * 0.55, w * 0.40
    ab = gy - h * 0.02
    drop(t, ax + aw * 0.5, gy + 1.5, aw * 0.50, h * 0.028, 120, 1.1)
    gshape(t, [(ax, ab - h * 0.26), (ax + aw * 0.62, ab - h * 0.26),
               (ax + aw * 0.62, ab), (ax, ab)],
           (255, 255, 255), (198, 208, 212))
    gshape(t, [(ax + aw * 0.60, ab - h * 0.20), (ax + aw, ab - h * 0.20),
               (ax + aw, ab), (ax + aw * 0.60, ab)],
           (250, 252, 252), (204, 214, 216))
    dd.rectangle([ax + aw * 0.64, ab - h * 0.185, ax + aw * 0.95,
                  ab - h * 0.105], fill=(112, 158, 192, 255))
    dd.rectangle([ax + aw * 0.08, ab - h * 0.215, ax + aw * 0.22,
                  ab - h * 0.135], fill=(198, 46, 40, 255))
    dd.rectangle([ax + aw * 0.125, ab - h * 0.245, ax + aw * 0.175,
                  ab - h * 0.105], fill=(198, 46, 40, 255))
    dd.rectangle([ax, ab - h * 0.245, ax + aw * 0.62, ab - h * 0.235],
                 fill=(236, 240, 242, 255))
    for wx in (ax + aw * 0.16, ax + aw * 0.52, ax + aw * 0.84):
        dd.ellipse([wx - w * 0.014, ab - 1.2, wx + w * 0.014, ab + 3.6],
                   fill=(26, 28, 32, 255))
    # aid tent at the right edge
    tx0, tx1 = w * 0.80, w * 0.995
    drop(t, (tx0 + tx1) / 2, gy + 1, (tx1 - tx0) * 0.50, h * 0.022, 105, 0.9)
    gshape(t, [(tx0, ab), ((tx0 + tx1) / 2, ab - h * 0.30), (tx1, ab)],
           (252, 252, 248), (210, 206, 196))
    dd.line([((tx0 + tx1) / 2, ab - h * 0.26), ((tx0 + tx1) / 2, ab - h * 0.09)],
            fill=(198, 44, 40, 255), width=1)
    dd.line([((tx0 + tx1) / 2 - w * 0.017, ab - h * 0.175),
             ((tx0 + tx1) / 2 + w * 0.017, ab - h * 0.175)],
            fill=(198, 44, 40, 255), width=1)
    grain(t, 19, 20261211, 0, h)
    print_tooth(t, 22, 3, 20261308)
    _blit(d, t, x, y)


def scene_chess(d, x, y, w, h):
    """Gukesh: textured felt, graded wooden board, lit pieces + shadows."""
    t, dd = _sheet(w, h, (0, 40, 30))
    grad(t, dd, [0, 0, w, h],
         [(0.0, (26, 96, 68, 255)), (0.55, (18, 74, 54, 255)),
          (1.0, (10, 50, 38, 255))])
    stipple(t, [(0, 0), (w, 0), (w, h), (0, h)], (34, 112, 82), 190, 20261212)
    stipple(t, [(0, 0), (w, 0), (w, h), (0, h)], (8, 42, 32), 150, 20261213)
    # board on a slight plinth, leaving room for the clock
    n = 6
    s = min((h - 2) / float(n), (w * 0.56) / float(n))
    bx, by = 2.0, (h - n * s) / 2.0
    drop(t, bx + n * s / 2 + 2, by + n * s + 1.2, n * s * 0.52, 1.0, 140, 0.9)
    gshape(t, [(bx - 1.5, by - 1.5), (bx + n * s + 1.5, by - 1.5),
               (bx + n * s + 1.5, by + n * s + 1.5),
               (bx - 1.5, by + n * s + 1.5)],
           (152, 114, 68), (94, 66, 38))
    for r in range(n):
        for c in range(n):
            x0 = bx + c * s
            y0 = by + r * s
            if (r + c) % 2 == 0:
                gshape(t, [(x0, y0), (x0 + s, y0), (x0 + s, y0 + s),
                           (x0, y0 + s)], (248, 238, 214), (220, 204, 172))
            else:
                gshape(t, [(x0, y0), (x0 + s, y0), (x0 + s, y0 + s),
                           (x0, y0 + s)], (136, 96, 56), (94, 62, 34))
    # pieces on square centres, with contact shadows
    for pxc, prow, col_, kind in ((1.0, 1.0, (250, 246, 236), "king"),
                                  (3.0, 2.0, (26, 24, 28), "queen"),
                                  (5.0, 4.0, (250, 246, 236), "pawn"),
                                  (0.0, 4.0, (26, 24, 28), "rook")):
        px = bx + (pxc + 0.5) * s
        py = by + (prow + 0.92) * s
        drop(t, px + s * 0.10, py + s * 0.05, s * 0.40, s * 0.12, 130, 0.7)
        _piece(dd, px, py, s * 1.02, col_, kind)
    # clock: dark case, two pale dials, lit top edge
    cx0 = bx + n * s + max(2.0, w * 0.022)
    cpw = w - 1 - cx0
    cph = h * 0.44
    cy0 = h * 0.30
    drop(t, cx0 + cpw / 2, cy0 + cph + 1.2, cpw * 0.50, 1.2, 120, 0.8)
    gshape(t, [(cx0, cy0), (cx0 + cpw, cy0), (cx0 + cpw, cy0 + cph),
               (cx0, cy0 + cph)], (56, 54, 56), (14, 14, 16))
    dd.rectangle([cx0, cy0, cx0 + cpw, cy0 + 1],
                 fill=(126, 124, 128, 220))
    rd = max(1.4, min(cpw * 0.21, cph * 0.40))
    for i in range(2):
        dx = cx0 + cpw * (0.30 + 0.40 * i)
        dy = cy0 + cph * 0.52
        dd.ellipse([dx - rd, dy - rd, dx + rd, dy + rd],
                   fill=(238, 234, 218, 255))
        dd.ellipse([dx - rd, dy - rd, dx + rd, dy + rd],
                   outline=(44, 42, 40, 255), width=1)
        dd.line([(dx, dy), (dx + rd * 0.45, dy - rd * 0.52)],
                fill=(30, 30, 32, 255), width=1)
        dd.line([(dx, dy), (dx - rd * 0.38, dy + rd * 0.26)],
                fill=(30, 30, 32, 255), width=1)
    grain(t, 18, 20261214, 0, h)
    print_tooth(t, 22, 3, 20261309)
    _blit(d, t, x, y)


def scene_crowd(d, x, y, w, h):
    """Tirana: dusk, faded buildings, varied silhouettes, layered gas smoke."""
    t, dd = _sheet(w, h, (0, 0, 0))
    grad(t, dd, [0, 0, w, h],
         [(0.0, (192, 136, 130, 255)), (0.38, (238, 172, 132, 255)),
          (0.70, (250, 202, 160, 255)), (1.0, (246, 214, 178, 255))])
    gy = int(h * 0.88)
    cloud(t, w * 0.80, h * 0.22, h * 0.11, (255, 214, 186), 62, 71)
    for fade, base_y, tint, n in ((0.55, gy - h * 0.06, (176, 146, 132), 5),
                                  (0.22, gy, (138, 108, 96), 4)):
        bw_ = w / float(n)
        for i in range(n):
            bh_ = h * (0.26 + 0.20 * ((i * 3 + 2) % 4) / 3.0)
            bx0 = i * bw_ + 1
            c = _mix(tint, (246, 214, 178), fade)
            dd.rectangle([bx0, base_y - bh_, bx0 + bw_ - 2, base_y],
                         fill=c + (255,))
            dd.rectangle([bx0 + bw_ * 0.74, base_y - bh_, bx0 + bw_ - 2,
                          base_y], fill=_dark(c, 0.15) + (255,))
            if fade > 0.4:
                win_grid(t, dd, bx0 + 2, base_y - bh_ + 2, bx0 + bw_ - 3,
                         base_y - 1.5, 2, 3, 900 + i, 0.32,
                         (255, 216, 150), (150, 120, 108))
    grad(t, dd, [0, gy - h * 0.015, w, h],
         [(0.0, (126, 98, 76, 255)), (1.0, (82, 62, 48, 255))])
    # crowd: irregular heights, contact shadows, some raised arms
    rnd = random.Random(20261215)
    cxx = 3.0
    while cxx < w - 3:
        hh = h * (0.14 + 0.14 * rnd.random())
        drop(t, cxx + 1, gy + 1.5, 3.2, h * 0.020, 120, 0.8)
        col = (30, 26, 34) if rnd.random() < 0.72 else (52, 40, 44)
        dd.ellipse([cxx - 1.6, gy - hh - 2.2, cxx + 1.6, gy - hh + 0.7],
                   fill=col + (255,))
        dd.polygon([(cxx - 2.4, gy), (cxx - 2.0, gy - hh),
                    (cxx + 2.0, gy - hh), (cxx + 2.4, gy)],
                   fill=col + (255,))
        if rnd.random() < 0.28:
            dd.line([(cxx + 1.9, gy - hh + 1), (cxx + 4.0, gy - hh - 4.5)],
                    fill=col + (255,), width=2)
        cxx += 4.5 + rnd.random() * 1.4
    # red banner and a pale banner, with fold shading
    for fx, col, bw_ in ((w * 0.13, (188, 36, 36), w * 0.115),
                         (w * 0.71, (246, 240, 226), w * 0.100)):
        dd.line([(fx, h * 0.26), (fx, gy - h * 0.06)],
                fill=(90, 78, 68, 255), width=1)
        gshape(t, [(fx, h * 0.26), (fx + bw_, h * 0.295),
                   (fx + bw_, h * 0.395), (fx, h * 0.368)],
               col, _dark(col, 0.24))
        dd.line([(fx, h * 0.26), (fx + bw_, h * 0.295)],
                fill=_light(col, 0.35) + (220,), width=1)
    # tear gas: three tones drifting right, soft edges
    smoke_puff(t, w * 0.46, h * 0.31, h * 0.15, (200, 190, 174), 130)
    smoke_puff(t, w * 0.59, h * 0.37, h * 0.18, (228, 220, 204), 145)
    smoke_puff(t, w * 0.71, h * 0.27, h * 0.13, (246, 240, 226), 125)
    grain(t, 20, 20261216, 0, h)
    print_tooth(t, 22, 3, 20261310)
    _blit(d, t, x, y)


def scene_school(d, x, y, w, h):
    """Myanmar: orange dusk (distinct from the blue hero), blast + smoke."""
    t, dd = _sheet(w, h, (0, 0, 0))
    grad(t, dd, [0, 0, w, h],
         [(0.0, (228, 132, 84, 255)), (0.36, (244, 168, 108, 255)),
          (0.66, (250, 200, 144, 255)), (1.0, (248, 218, 168, 255))])
    gy = int(h * 0.87)
    glow(t, w * 0.15, h * 0.20, h * 0.20, (255, 226, 160), 80, blur=h * 0.14)
    dd.ellipse([w * 0.132, h * 0.155, w * 0.178, h * 0.235],
               fill=(255, 238, 186, 255))
    ridge(t, dd, -2, w + 2, gy - h * 0.01, h * 0.16,
          _mix((150, 112, 104), (248, 218, 168), 0.55), 2.4, 26)
    grad(t, dd, [0, gy - h * 0.01, w, h],
         [(0.0, (150, 132, 92, 255)), (1.0, (104, 88, 60, 255))])
    # smoke behind the roof, rising to the right
    smoke_puff(t, w * 0.72, h * 0.22, h * 0.15, (176, 150, 140), 155)
    smoke_puff(t, w * 0.81, h * 0.34, h * 0.17, (208, 180, 164), 180)
    smoke_puff(t, w * 0.66, h * 0.34, h * 0.13, (138, 110, 104), 180)
    burst_layers(t, w * 0.78, h * 0.46, h * 0.12, rays=10, phase=0.35)
    # school: warm cream wall in shade, red roof, dark door, fence
    sx0, sx1 = w * 0.04, w * 0.55
    st = gy - h * 0.40
    castpoly(t, [(sx0, gy), (sx1 + w * 0.07, gy + 1),
                 (sx1 + w * 0.08, gy + 4), (sx0, gy + 4)], 100, 1.5)
    facade(t, dd, sx0, st, sx1, gy, (250, 230, 200), (194, 162, 136), 0.11)
    roof_gable(t, dd, sx0 - 3, st - h * 0.10, sx1 + 3, st,
               (168, 56, 42), (108, 30, 26), 0.07)
    win_grid(t, dd, sx0 + w * 0.025, st + h * 0.060, sx1 - w * 0.035,
             gy - h * 0.105, 3, 2, 950, 0.50, (255, 222, 150),
             (94, 68, 58))
    dd.rectangle([(sx0 + sx1) / 2 - w * 0.018, gy - h * 0.20,
                  (sx0 + sx1) / 2 + w * 0.018, gy], fill=(56, 38, 38, 255))
    for i in range(6):
        fx = sx0 + i * (sx1 - sx0) / 6.0
        dd.line([(fx, gy - h * 0.055), (fx, gy)], fill=(120, 90, 56, 255),
                width=1)
    dd.line([(sx0, gy - h * 0.055), (sx1, gy - h * 0.055)],
            fill=(120, 90, 56, 255), width=1)
    # two figures at the right, with shadows
    for px, ph in ((w * 0.895, h * 0.20), (w * 0.945, h * 0.165)):
        drop(t, px + 1.5, gy + 1, 3.2, h * 0.018, 120, 0.8)
        dd.ellipse([px - 1.4, gy - ph - 2.0, px + 1.4, gy - ph + 0.4],
                   fill=(46, 32, 40, 255))
        dd.polygon([(px - 2.0, gy), (px - 1.7, gy - ph),
                    (px + 1.7, gy - ph), (px + 2.0, gy)],
                   fill=(46, 32, 40, 255))
    grain(t, 20, 20261217, 0, h)
    print_tooth(t, 22, 3, 20261311)
    _blit(d, t, x, y)


def scene_trophy(d, x, y, w, h):
    """Senegal: blue sky over stands, graded pitch, gold trophy + shadows."""
    t, dd = _sheet(w, h, (0, 0, 0))
    gy = int(h * 0.42)
    grad(t, dd, [0, 0, w, gy],
         [(0.0, (104, 164, 212, 255)), (0.7, (172, 206, 228, 255)),
          (1.0, (212, 226, 232, 255))])
    cloud(t, w * 0.20, h * 0.15, h * 0.11, (255, 255, 255), 55, 81)
    # stands: dark band, lighter lip, crowd dots
    dd.rectangle([0, gy - h * 0.11, w, gy], fill=(48, 58, 70, 255))
    dd.rectangle([0, gy - h * 0.11, w, gy - h * 0.085],
                 fill=(94, 106, 114, 255))
    rnd = random.Random(20261218)
    for i in range(60):
        sxx = rnd.uniform(1, w - 1)
        syy = rnd.uniform(gy - h * 0.082, gy - 2)
        dd.ellipse([sxx - 0.5, syy - 0.5, sxx + 0.5, syy + 0.5],
                   fill=(212, 202, 178, int(60 + 90 * rnd.random())))
    # pitch: gradient + mown stripes + markings
    gshape(t, [(0, gy), (w, gy), (w, h), (0, h)],
           (80, 152, 86), (32, 92, 56))
    for i in range(5):
        x0 = i * w / 5.0
        dd.rectangle([x0, gy, x0 + w / 10.0, h],
                     fill=(255, 255, 255, 14))
    dd.rectangle([w * 0.03, gy + h * 0.06, w * 0.97, h - h * 0.06],
                 outline=(248, 248, 242, 210), width=1)
    dd.line([(w * 0.5, gy + h * 0.06), (w * 0.5, h - h * 0.06)],
            fill=(248, 248, 242, 200), width=1)
    dd.ellipse([w * 0.5 - h * 0.11, (gy + h) / 2 - h * 0.11,
                w * 0.5 + h * 0.11, (gy + h) / 2 + h * 0.11],
               outline=(248, 248, 242, 200), width=1)
    # trophy: graded cup, handles, stem, base, cast shadow
    cx = w * 0.34
    drop(t, cx + w * 0.015, h - h * 0.11, w * 0.105, h * 0.026, 130, 1.1)
    _star4(dd, cx, h * 0.45, max(2, h * 0.035), (255, 232, 160, 255))
    gshape(t, [(cx - w * 0.085, h * 0.50), (cx + w * 0.085, h * 0.50),
               (cx + w * 0.050, h * 0.70), (cx - w * 0.050, h * 0.70)],
           (255, 226, 128), (172, 114, 22))
    dd.polygon([(cx + w * 0.010, h * 0.50), (cx + w * 0.085, h * 0.50),
                (cx + w * 0.050, h * 0.70), (cx + w * 0.012, h * 0.70)],
               fill=(156, 102, 18, 120))
    dd.line([(cx - w * 0.065, h * 0.53), (cx - w * 0.040, h * 0.67)],
            fill=(255, 248, 214, 200), width=2)
    dd.arc([cx - w * 0.150, h * 0.50, cx - w * 0.070, h * 0.64], 85, 275,
           fill=(226, 176, 60, 255), width=max(2, int(h * 0.040)))
    dd.arc([cx + w * 0.070, h * 0.50, cx + w * 0.150, h * 0.64], 265, 455,
           fill=(192, 138, 38, 255), width=max(2, int(h * 0.040)))
    dd.rectangle([cx - w * 0.016, h * 0.70, cx + w * 0.016, h * 0.775],
                 fill=(212, 156, 40, 255))
    gshape(t, [(cx - w * 0.058, h * 0.775), (cx + w * 0.058, h * 0.775),
               (cx + w * 0.062, h * 0.835), (cx - w * 0.062, h * 0.835)],
           (232, 186, 78), (152, 100, 20))
    dd.line([(cx - w * 0.052, h * 0.788), (cx + w * 0.052, h * 0.788)],
            fill=(255, 240, 180, 210), width=1)
    # ball with shading + shadow
    bx, by = w * 0.68, h - h * 0.17
    br = min(w * 0.055, h * 0.11)
    drop(t, bx + 1, h - h * 0.105, br * 1.10, h * 0.018, 125, 0.9)
    sphere(t, bx, by, br, (250, 250, 246), 0.5, 0.28)
    for pxx, pyy in ((-0.30, -0.34), (0.34, 0.06), (-0.18, 0.38)):
        dd.ellipse([bx + br * pxx - 1.2, by + br * pyy - 1.2,
                    bx + br * pxx + 1.2, by + br * pyy + 1.2],
                   fill=(58, 58, 60, 235))
    # confetti
    rnd = random.Random(20261219)
    for i in range(16):
        cx2 = rnd.uniform(2, w - 2)
        cy2 = rnd.uniform(2, max(3, gy - 2))
        col = ((255, 226, 140), (255, 255, 255), (232, 92, 72),
               (110, 180, 210))[i % 4]
        dd.rectangle([cx2, cy2, cx2 + 1.1, cy2 + 2.0], fill=col + (215,))
    # a few crowd silhouettes at the bottom right
    rnd = random.Random(20261220)
    cxx = w * 0.76
    while cxx < w - 2:
        hh = h * (0.06 + 0.04 * rnd.random())
        dd.ellipse([cxx - 1.1, h - hh - 1.4, cxx + 1.1, h - hh + 0.3],
                   fill=(18, 28, 22, 255))
        dd.polygon([(cxx - 1.6, h), (cxx - 1.3, h - hh),
                    (cxx + 1.3, h - hh), (cxx + 1.6, h)],
                   fill=(18, 28, 22, 255))
        cxx += 2.8 + rnd.random() * 1.0
    grain(t, 19, 20261221, 0, h)
    print_tooth(t, 22, 3, 20261312)
    _blit(d, t, x, y)


SCENES = [scene_blast, scene_vote, scene_parliament, scene_shop,
          scene_balloon, scene_scales, scene_drone, scene_shield,
          scene_clinic, scene_chess, scene_crowd, scene_school,
          scene_trophy]

# ---------------------------------------------------------------- data

HEROES = [
    ("BLAST BESIDE A SCHOOL KILLS 10 IN KUNAR",
     "Explosives depot beside a middle school in Asadabad blows up on "
     "Saturday morning; about 110 hurt, most of them pupils.",
     "AP / AL JAZEERA", "CONFIRMED", GREEN),
    ("TAIWAN VOTES: KMT 11, DPP 10",
     "Ruling DPP gains six places, taking Taichung, but the KMT holds "
     "Taipei; voters also back scrapping the nuclear-free policy.",
     "REUTERS / CEC", "OFFICIAL", NAVY),
    ("VICTORIA SWEEPS LABOR OUT",
     "Coalition landslide ends 12 years of Labor; Jess Wilson, 36, to be "
     "the first woman elected premier. Carroll loses his own seat.",
     "ABC / REUTERS", "OFFICIAL", DARKRED),
]

PANELS = [
    ("Black Friday: $13.1bn online, a record", "ADOBE / REUTERS", "OFFICIAL", GREEN),
    ("Macy's 100th parade marches \u2014 a day late", "AP", "CONFIRMED", NAVY),
    ("Court: Argentina can't halt Falklands oil", "REUTERS", "OFFICIAL", NAVY),
    ("Russia claims 1,246 drones downed", "REUTERS", "CLAIM", GOLD),
    ("Houthi missile aimed at Riyadh shot down", "SPA / AFP", "CONFIRMED", GREEN),
    ("Strike kills two MSF staff in Gaza City", "REUTERS / BBC", "REPORTED", TEAL),
    ("Chess: Gukesh\u2013Sindarov draw again, 2\u20132", "FIDE", "OFFICIAL", NAVY),
    ("Tirana clashes on Independence Day", "EURONEWS", "CONFIRMED", GREEN),
    ("Myanmar school strike kills 30 \u2014 reported", "REUTERS", "REPORTED", TEAL),
    ("Senegal reclaims AFCON title in court", "CAS", "OFFICIAL", NAVY),
]

ALSO = [
    ("Spain votes Sun; PP leads, Vox may be kingmaker", "Reuters"),
    ("US trade gap $149.5bn; imports hit record", "Census"),
    ("Steelers beat Broncos 27\u20135 on Black Friday", "NFL"),
    ("Brentford 4\u20130 Man Utd; Leeds 3\u20130 Coventry", "PL"),
    ("Colorado certifies vote; Boebert loses seat", "Co. SoS"),
    ("myColorado breach hits ~100,000 users", "Denver7"),
    ("Iowa blast tests: no lead rise in water", "EPA"),
    ("China flies 33 jets, 8 ships near Taiwan", "AP"),
    ("India police water-cannon Meta protest", "Reuters"),
    ("Bisleri sample fails; water crackdown widens", "Reuters"),
    ("Fashion orders shift Bangladesh to India", "Reuters"),
    ("Thailand to ban Myanmar mining chemicals", "Reuters"),
    ("Binance wins Bhutan hub approval", "Reuters"),
    ("Musk: Google eyes SpaceX computing power", "Reuters"),
    ("Mexico wage rise splits Sheinbaum, business", "Reuters"),
    ("Lula to name Alckmin security minister", "Reuters"),
    ("Sweden: Centre Party may unlock government", "Reuters"),
    ("Bukele's Haiti mission: fans, few results", "Reuters"),
    ("Glass Lewis backs Vail board vs Oasis", "Reuters"),
    ("Spurs edge Lakers into NBA Cup knockouts", "Reuters"),
    ("Egypt tanker-fire toll rises to 32", "Egypt Ind."),
    ("Nigeria boat capsizes; 24 dead in Bayelsa", "NEMA"),
    ("S&P lifts South Africa rating to BB+", "S&P"),
    ("State funeral for Mlambo-Ngcuka, 71", "S. Africa"),
    ("UN rights chief Turk seeks US visit", "Reuters"),
]

REGIONS = [("N AMERICA", 12, NAVY), ("S AMERICA", 2, TEAL),
           ("EUROPE", 6, (90, 60, 120)), ("AFRICA", 5, GOLD),
           ("MID EAST", 2, DARKRED), ("S ASIA", 5, GREEN),
           ("E ASIA", 2, (200, 80, 40)), ("SE ASIA", 2, (0, 130, 130)),
           ("OCEANIA", 1, (120, 90, 160)), ("GLOBAL", 1, GREY)]

NUMBERS = [("10", "students killed in the Kunar blast"),
           ("$13.1bn", "record Black Friday online sales"),
           ("1,246", "drones Russia claims it downed"),
           ("18\u20133", "ITLOS votes vs Argentina's bid"),
           ("11\u201310", "KMT\u2013DPP split in Taiwan's vote"),
           ("12 yrs", "of Labor rule ended in Victoria")]

TIMELINE = [("02:00", "Kunar blast reported"),
            ("07:00", "Victoria polls close"),
            ("08:00", "Taiwan polls close"),
            ("13:30", "Macy's parade steps off"),
            ("14:00", "Chess Game 4 begins"),
            ("15:48", "Black Friday $13.1bn confirmed")]

CONTINENTS = [
    [(-168, 66), (-140, 70), (-125, 72), (-110, 73), (-95, 80), (-85, 80),
     (-75, 72), (-65, 60), (-55, 47), (-60, 45), (-70, 42), (-75, 35),
     (-80, 26), (-85, 20), (-90, 15), (-95, 16), (-105, 20), (-115, 28),
     (-125, 40), (-125, 48), (-140, 60), (-155, 58), (-165, 60)],
    [(-80, 10), (-75, 5), (-80, -5), (-80, -15), (-70, -20), (-70, -30),
     (-65, -40), (-65, -52), (-68, -55), (-60, -45), (-50, -35), (-40, -25),
     (-35, -10), (-40, -5), (-50, 0), (-55, 5), (-60, 8), (-70, 10)],
    [(-17, 15), (-10, 30), (0, 36), (10, 37), (20, 32), (30, 31), (35, 28),
     (40, 15), (48, 11), (51, 10), (45, 0), (40, -10), (35, -20), (30, -30),
     (20, -35), (15, -30), (12, -18), (8, -5), (8, 4), (-8, 5), (-15, 10)],
    [(-10, 36), (-9, 43), (-2, 48), (-5, 50), (0, 51), (5, 53), (8, 57),
     (10, 59), (18, 56), (21, 55), (24, 60), (30, 70), (40, 68), (45, 60),
     (40, 55), (35, 50), (30, 46), (28, 41), (23, 36), (19, 40), (15, 44),
     (12, 44), (8, 44), (3, 42), (0, 40), (-2, 37)],
    [(30, 70), (45, 68), (60, 70), (75, 73), (90, 75), (110, 76), (130, 72),
     (150, 70), (170, 66), (178, 65), (170, 60), (160, 55), (150, 45),
     (140, 40), (130, 35), (127, 33), (122, 30), (120, 25), (110, 20),
     (105, 10), (100, 8), (95, 15), (90, 22), (85, 20), (80, 10), (77, 8),
     (72, 20), (65, 25), (60, 25), (55, 26), (50, 30), (45, 30), (40, 36),
     (35, 42), (30, 46)],
    [(113, -22), (114, -30), (115, -35), (120, -34), (125, -32), (130, -32),
     (135, -35), (140, -38), (145, -38), (150, -37), (153, -32), (153, -27),
     (150, -22), (146, -19), (142, -15), (142, -11), (137, -12), (135, -15),
     (132, -12), (130, -13), (126, -14), (122, -17), (118, -20)],
]

PINS = [(71, 35), (121, 25), (145, -38), (-74, 41), (-71, 42), (-59, -52),
        (30, 50), (47, 25), (34, 31), (6, 46), (20, 41), (95, 20),
        (-17, 15)]

DATE_CHECK = (
    "DATE CHECK \u2014 Every story above happened or was first reported on "
    "Saturday 28 November 2026 (any time zone). Two were reported today but "
    "happened earlier: the Myanmar school strike (Thu 26 Nov) and the Gaza "
    "MSF deaths (late Fri 27 Nov). LEFT OUT ON PURPOSE \u2014 first reported "
    "Fri 27 Nov: UN hunger-hotspots warning; Kenya cult leader's 123-death "
    "verdict; OpenAI countersues Apple; Air Force Cloud One breach; US ship "
    "disabled off Iran. Compiled 29 Nov 2026, about 06:40 WIB "
    "(23:40 UTC 28 Nov).")

FOOTER = ("Sources: AP \u00b7 Reuters \u00b7 BBC \u00b7 AFP \u00b7 ABC \u00b7 FIDE \u00b7 "
          "CEC \u00b7 Census \u00b7 Adobe \u00b7 NEMA \u00b7 S&P \u00b7 SPA \u00b7 "
          "Euronews \u00b7 CAS \u2014 drawn in code for make.fun "
          "news-image-20261128.")


def draw_map(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=SEA)
    d.rectangle([x, y, x + w, y + h], outline=RULE, width=1)

    def proj(lon, lat):
        px = x + (lon + 180.0) / 360.0 * w
        py = y + (90.0 - lat) / 180.0 * h
        return (px, py)

    for poly in CONTINENTS:
        d.polygon([proj(lon, lat) for lon, lat in poly], fill=LAND,
                  outline=LANDEDGE)
    for i, (lon, lat) in enumerate(PINS, start=1):
        px, py = proj(lon, lat)
        d.ellipse([px - 8, py - 8, px + 8, py + 8], fill=RED,
                  outline=(255, 255, 255), width=1)
        num = str(i)
        f = sans_b(8)
        d.text((px - tw(d, num, f) / 2, py - 5), num, font=f,
               fill=(255, 255, 255))


def render():
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)

    # ---- masthead
    y = 10
    d.text((MX, y), "MAKE.FUN  \u00b7  THE DAY IN ONE PICTURE",
           font=sans_b(11), fill=RED)
    d.text((W - MX - tw(d, "SATURDAY EDITION", sans_b(11)), y),
           "SATURDAY EDITION", font=sans_b(11), fill=GREY)
    y = 24
    title = "THE WORLD IN ONE PAGE"
    tf = serif_b(54)
    if tw(d, title, tf) > CW:
        raise ValueError("masthead too wide")
    d.text((MX, y), title, font=tf, fill=INK)
    y = 84
    d.text((MX, y), "SATURDAY 28 NOVEMBER 2026", font=serif_b(24),
           fill=DARKRED)
    right = "38 STORIES FROM 10 REGIONS"
    d.text((W - MX - tw(d, right, sans_b(12)), y + 6), right,
           font=sans_b(12), fill=INK)
    hline(d, MX, W - MX, 110, fill=INK, width=2)
    hline(d, MX, W - MX, 114, fill=RED, width=3)

    # ---- strip
    y = 120
    strip = ("38 STORIES  \u2022  10 REGIONS  \u2022  12 FIELDS  \u2022  "
             "EVERY ONE DATED 28 NOVEMBER 2026")
    sf = sans_b(13)
    if tw(d, strip, sf) > CW:
        raise ValueError("strip too wide")
    d.text((MX + (CW - tw(d, strip, sf)) / 2, y), strip, font=sf, fill=INK)
    hline(d, MX, W - MX, 142, fill=RULE, width=1)

    # ---- region bar (must reconcile: sums to 38)
    total = sum(n for _, n, _ in REGIONS)
    if total != 38:
        raise ValueError("region bar sums to %d, not 38" % total)
    y = 148
    bx, bw = MX, CW
    for name, n, col in REGIONS:
        seg = bw * n / 38.0
        d.rectangle([bx, y, bx + seg, y + 20], fill=col)
        label = "%s %d" % (name.split()[0][:2], n)
        lf = sans_b(9)
        if tw(d, label, lf) <= seg - 4:
            d.text((bx + (seg - tw(d, label, lf)) / 2, y + 5), label,
                   font=lf, fill=(255, 255, 255))
        bx += seg
    d.text((MX, y + 24), "SHARE OF THE DAY, BY REGION \u2014 COUNTS ADD TO 38",
           font=sans_b(9), fill=GREY)

    # ---- UTC timeline (one compact line per point)
    y = 186
    d.text((MX, y), "THE DAY IN UTC", font=sans_b(10), fill=RED)
    hline(d, MX, W - MX, y + 16, fill=RULE, width=1)
    cell = CW / 6.0
    for i, (t, ev) in enumerate(TIMELINE):
        cx = MX + cell * i
        d.ellipse([cx + 6, y + 11, cx + 16, y + 21], fill=RED)
        lines = wrap(d, "%s  %s" % (t, ev), sans(9), cell - 8, 2)
        block(d, cx + 2, y + 24, lines, sans(9), fill=INK, leading=11)

    # ---- numbers strip
    y = 232
    d.rectangle([MX, y, W - MX, y + 52], fill=NAVY)
    cell = CW / 6.0
    for i, (num, lab) in enumerate(NUMBERS):
        cx = MX + cell * i
        if i:
            d.line([(cx, y + 8), (cx, y + 44)], fill=(255, 255, 255),
                   width=1)
        nf = serif_b(24)
        d.text((cx + (cell - tw(d, num, nf)) / 2, y + 4), num, font=nf,
               fill=(255, 220, 120))
        lines = wrap(d, lab, sans(8), cell - 12, 2)
        block(d, cx + 6, y + 32, lines, sans(8), fill=(255, 255, 255),
              leading=10)

    # ---- heroes
    y = 290
    d.text((MX, y), "TOP STORIES", font=sans_b(11), fill=RED)
    hy = y + 16
    hw = (CW - 2 * 12) / 3.0
    hh = 210
    for i, (head, dek, src, status, col) in enumerate(HEROES):
        hx = MX + i * (hw + 12)
        d.rectangle([hx, hy, hx + hw, hy + hh], fill=PAPER2,
                    outline=RULE, width=1)
        SCENES[i](d, hx + 1, hy + 1, hw - 2, 100)
        ty = hy + 106
        d.text((hx + 8, ty), "%d" % (i + 1), font=serif_b(26), fill=RED)
        lines = wrap(d, head, serif_b(17), hw - 46, 2)
        block(d, hx + 38, ty + 2, lines, serif_b(17), leading=19)
        ty += 42
        lines = wrap(d, dek, sans(11), hw - 16, 3)
        ty = block(d, hx + 8, ty, lines, sans(11), fill=(40, 40, 40),
                   leading=12)
        d.text((hx + 8, hy + hh - 20), src, font=sans_b(9), fill=GREY)
        badge(d, hx + hw - 8 - (int(tw(d, status, sans_b(9))) + 10),
              hy + hh - 21, status, col)

    # ---- panels (10, two rows of five)
    y = hy + hh + 14
    d.text((MX, y), "ALSO LEADING", font=sans_b(11), fill=RED)
    py = y + 16
    pw = (CW - 4 * 10) / 5.0
    ph = 112
    for row in range(2):
        for col_i in range(5):
            idx = row * 5 + col_i
            head, src, status, col = PANELS[idx]
            px = MX + col_i * (pw + 10)
            pyy = py + row * (ph + 6)
            d.rectangle([px, pyy, px + pw, pyy + ph], fill=PAPER2,
                        outline=RULE, width=1)
            SCENES[3 + idx](d, px + 1, pyy + 1, pw - 2, 50)
            ty = pyy + 54
            lines = wrap(d, head, serif_b(12), pw - 12, 3)
            ty = block(d, px + 6, ty, lines, serif_b(12), leading=13)
            d.text((px + 6, pyy + ph - 16), src, font=sans_b(8), fill=GREY)
            badge(d, px + pw - 8 - (int(tw(d, status, sans_b(9))) + 10),
                  pyy + ph - 17, status, col)

    # ---- ALSO list + map
    y = py + 2 * ph + 8 + 14
    d.text((MX, y), "ALSO ON SATURDAY 28 NOVEMBER", font=sans_b(11),
           fill=RED)
    d.text((MX + 660, y), "WHERE IT HAPPENED", font=sans_b(11), fill=RED)
    ay = y + 16
    col_w = 318
    for i, (text, src) in enumerate(ALSO):
        col_i = i // 13
        row = i % 13
        ax = MX + col_i * (col_w + 10)
        ayy = ay + row * 10
        num = "%d." % (14 + i)
        d.text((ax, ayy), num, font=sans_b(9), fill=RED)
        line = "%s \u2014 %s" % (text, src)
        if tw(d, line, sans(9)) > col_w - 22:
            raise ValueError("ALSO line too wide: %r" % line)
        d.text((ax + 20, ayy), line, font=sans(9), fill=INK)
    draw_map(d, MX + 660, ay, CW - 660, 13 * 10 - 2)

    # ---- date check
    y = ay + 13 * 10 + 8
    d.rectangle([MX, y, W - MX, y + 56], fill=(255, 250, 235),
                outline=DARKRED, width=1)
    lines = wrap(d, DATE_CHECK, sans(10), CW - 20, 4)
    block(d, MX + 10, y + 5, lines, sans(10), fill=INK, leading=12)

    # ---- footer (one line)
    y = y + 56 + 7
    if y + 12 > H:
        raise ValueError("footer overflows: y=%d" % y)
    if tw(d, FOOTER, sans(8)) > CW:
        raise ValueError("footer too wide")
    d.text((MX, y), FOOTER, font=sans(8), fill=GREY)

    img.save(OUT, format="PNG", optimize=True)
    print("wrote %s %dx%d" % (OUT, W, H))


if __name__ == "__main__":
    try:
        render()
    except ValueError as exc:
        sys.stderr.write("render.py: %s\n" % exc)
        sys.exit(1)
