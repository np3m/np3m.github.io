#!/usr/bin/env python3
"""Build the comic-book panel of the NP3M fellows used on the home page.

Each fellow's website photo is turned into a comic-style drawing (flat
poster colours, ink outlines, halftone shading, tinted background) and
placed in a page of slanted comic panels. If there are fewer than ten
fellows, the last panel is an "NP3M FELLOWS" title burst.

Requirements: Python 3 with Pillow and NumPy (pip install pillow numpy).

Run from anywhere:
    python3 fellows/make_fellows_comic.py
This writes news_images/fellows_comic.jpg (1200 x 800), the image used
by the "NP3M Fellows" card in index.html.

To add or change a fellow, edit PEOPLE below. Each entry gives the photo
file (in this fellows/ folder) and the position of the head as fractions
of the photo's width/height:
    (file, x of head centre, y of top of head/hair, y of chin)
For example, 0.50, 0.10, 0.62 means the head is centred horizontally and
runs from 10% to 62% of the way down the photo.
Order: current fellows first (top row), then former fellows.
"""
import argparse
import math
import os

import numpy as np
from PIL import Image, ImageOps, ImageDraw, ImageFilter, ImageEnhance, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

PEOPLE = [
    # current fellows
    ('Harris_Cairns_2024.jpg', 0.48, 0.10, 0.62),
    ('maslov_dp.jpg',          0.50, 0.13, 0.62),
    ('JG_photo.jpg',           0.50, 0.20, 0.405),
    ('Ghosh_dp.jpg',           0.50, 0.12, 0.62),
    ('Saito_dp.jpeg',          0.50, 0.10, 0.68),
    # former fellows
    ('Suleiman_dp.jpg',        0.455, 0.245, 0.40),
    ('Lin_dp.jpg',             0.50, 0.10, 0.95),
    ('Hammond_dp.jpg',         0.50, 0.25, 0.70),
    ('Somasundaram_dp.jpeg',   0.50, 0.08, 0.62),
]

# Panel background tints, used in order (site palette: sky, amber, blue, sand-yellow, orange)
TINTS = [(156, 203, 216), (222, 138, 46), (120, 150, 210), (240, 190, 90), (196, 83, 42),
         (156, 203, 216), (240, 190, 90), (222, 138, 46), (120, 150, 210), (196, 83, 42)]

FONT_CANDIDATES = [
    '/usr/share/fonts/opentype/inter/InterDisplay-BlackItalic.otf',
    os.path.expanduser('~/Library/Fonts/InterDisplay-BlackItalic.otf'),
    '/Library/Fonts/InterDisplay-BlackItalic.otf',
    'C:/Windows/Fonts/InterDisplay-BlackItalic.otf',
]

W, H = 1200, 800                                  # output size
NAVY = (27, 37, 102); NAVY2 = (46, 58, 140); ORANGE = (196, 83, 42)
AMBER = (222, 138, 46); YELLOW = (255, 206, 64); INK = (20, 20, 28)
PANEL_INK = (24, 22, 34)

# Panel area: kept inside the central 16:9 band, because on phones the
# card crops the 3:2 image to 16:9.
X0, X1, Y0, Y1 = 26, W - 26, 78, H - 78
GUT = 12                                          # gutter between panels
COLS, ROWS = 5, 2
SLANT = 14                                        # horizontal offset of the slanted gutters


# ------------------------------------------------------------------ photo -> comic

def face_crop(im, cx, top, chin, bw, bh, face_frac=0.46, face_c=0.42):
    """Crop so the head fills face_frac of the box height, head centre at face_c."""
    iw, ih = im.size
    ch = (chin - top) * ih / face_frac
    cw = ch * bw / bh
    if cw > iw or ch > ih:                        # not enough picture: shrink crop to fit
        k = min(iw / cw, ih / ch)
        cw, ch = cw * k, ch * k
    x0 = cx * iw - cw / 2
    y0 = (top + chin) / 2 * ih - face_c * ch
    x0 = min(max(x0, 0), iw - cw)
    y0 = min(max(y0, 0), ih - ch)
    return im.crop((round(x0), round(y0), round(x0 + cw), round(y0 + ch))).resize((bw, bh), Image.LANCZOS)


def _blur(a, r):
    im = Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(r)), dtype=float) / 255


def ink_lines(gray, sigma, k=1.6, t=0.012, phi=70.0):
    """Difference-of-Gaussians line art: ink where the image is darker than its
    blurred surround by more than t. Returns 1 = paper, 0 = ink."""
    d = _blur(gray, sigma) - _blur(gray, sigma * k)
    out = np.where(d >= -t, 1.0, 1.0 + np.tanh(phi * (d + t)))
    return np.clip(out, 0, 1)


def comicify(img, S=1.0, levels=20, line_sigma=1.3, sat=1.25):
    """Flat poster colours + ink outlines + light halftone in the shadows."""
    w, h = img.size
    sm = img.filter(ImageFilter.MedianFilter(3)).filter(ImageFilter.MedianFilter(3))
    sm = sm.filter(ImageFilter.GaussianBlur(0.8 * S))
    flat = sm.quantize(colors=levels, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert('RGB')
    flat = flat.filter(ImageFilter.ModeFilter(int(3 * S) | 1))      # tidy speckles
    flat = ImageEnhance.Color(flat).enhance(sat)
    flat = ImageEnhance.Contrast(flat).enhance(1.08)

    gray = np.asarray(img.convert('L'), dtype=float) / 255
    lines = Image.fromarray((ink_lines(gray, line_sigma * S) * 255).astype(np.uint8))
    lines = lines.filter(ImageFilter.MedianFilter(3))                # drop isolated specks
    out = Image.composite(Image.new('RGB', (w, h), PANEL_INK), flat, lines.point(lambda p: 255 - p))

    L = np.asarray(flat.convert('L'), dtype=float) / 255
    step = max(4, int(round(6 * S)))
    dots = Image.new('L', (w, h), 0)
    dd = ImageDraw.Draw(dots)
    for yy in range(0, h, step):
        off = step // 2 if (yy // step) % 2 else 0
        for xx in range(off, w, step):
            v = L[min(yy, h - 1), min(xx, w - 1)]
            if v < 0.42:
                r = (0.42 - v) / 0.42 * step * 0.5
                dd.ellipse([xx - r, yy - r, xx + r, yy + r], fill=255)
    return Image.composite(Image.new('RGB', (w, h), (40, 36, 70)), out, dots.point(lambda p: int(p * 0.30)))


def spotlight(img, tint, strength=0.62, S=1.0, head=(0.5, 0.40, 0.33, 0.30), body=0.60):
    """Fade the surroundings toward a flat tint, keeping head and shoulders."""
    w, h = img.size
    m = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(m)
    cx, cy, rx, ry = head
    d.ellipse([w * (cx - rx), h * (cy - ry), w * (cx + rx), h * (cy + ry)], fill=255)
    d.polygon([(w * 0.30, h * body), (w * 0.70, h * body), (w * 1.02, h * 1.02), (w * -0.02, h * 1.02)], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(14 * S))
    fade = m.point(lambda p: int(255 - (255 - p) * strength))
    tex = Image.blend(Image.new('RGB', (w, h), tint), img.convert('L').convert('RGB'), 0.18)
    return Image.composite(img, tex, fade)


# ------------------------------------------------------------------ page pieces

def halftone_bg(w, h, base, dot, step, rmax, cx, cy):
    """Background with dots that grow toward (cx, cy)."""
    bg = Image.new('RGB', (w, h), base)
    d = ImageDraw.Draw(bg)
    dmax = math.hypot(max(cx, w - cx), max(cy, h - cy))
    for yy in range(0, h + step, step):
        off = step // 2 if (yy // step) % 2 else 0
        for xx in range(off, w + step, step):
            r = rmax * (0.25 + 0.75 * (1 - math.hypot(xx - cx, yy - cy) / dmax))
            d.ellipse([xx - r, yy - r, xx + r, yy + r], fill=dot)
    return bg


def burst(cx, cy, r1, r2, n, rot=0.0):
    """Star-burst polygon with n points."""
    return [(cx + (r1 if k % 2 == 0 else r2) * math.cos(rot + math.pi * k / n),
             cy + (r1 if k % 2 == 0 else r2) * math.sin(rot + math.pi * k / n)) for k in range(2 * n)]


def panel_poly(r, c):
    """Corners of panel (row r, column c) in output pixels; inner gutters alternate slant."""
    pw = (X1 - X0 - (COLS - 1) * GUT) / COLS
    ph = (Y1 - Y0 - (ROWS - 1) * GUT) / ROWS
    y0 = Y0 + r * (ph + GUT); y1 = y0 + ph
    xl = X0 + c * (pw + GUT); xr = xl + pw
    sl = SLANT * (1 if (c + r) % 2 == 0 else -1) if c > 0 else 0
    sr = SLANT * (1 if (c + 1 + r) % 2 == 0 else -1) if c < COLS - 1 else 0
    return [(xl + sl / 2, y0), (xr + sr / 2, y0), (xr - sr / 2, y1), (xl - sl / 2, y1)]


def load_font(path, size):
    for p in ([path] if path else []) + FONT_CANDIDATES:
        if p and os.path.exists(p):
            return ImageFont.truetype(p, size)
    print('warning: Inter Display Black Italic not found; using Pillow default font')
    return ImageFont.load_default(size)


# ------------------------------------------------------------------ main

def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=os.path.join(REPO, 'news_images', 'fellows_comic.jpg'))
    ap.add_argument('--scale', type=float, default=2.0, help='supersampling factor (default 2)')
    ap.add_argument('--font', default=None, help='path to a bold display font for the title')
    args = ap.parse_args()
    S = args.scale

    def s(v):
        return int(round(v * S))

    Wp, Hp = s(W), s(H)
    page = halftone_bg(Wp, Hp, AMBER, YELLOW, s(16), s(5.5), Wp / 2, Hp / 2)
    rays = Image.new('L', (Wp, Hp), 0)
    rd = ImageDraw.Draw(rays)
    for k in range(24):
        a0 = 2 * math.pi * k / 24; a1 = a0 + 2 * math.pi / 48
        rd.polygon([(Wp / 2, Hp / 2), (Wp / 2 + Wp * math.cos(a0), Hp / 2 + Wp * math.sin(a0)),
                    (Wp / 2 + Wp * math.cos(a1), Hp / 2 + Wp * math.sin(a1))], fill=70)
    page = Image.composite(Image.new('RGB', (Wp, Hp), ORANGE), page, rays)

    slots = [(r, c) for r in range(ROWS) for c in range(COLS)]
    if len(PEOPLE) > len(slots):
        raise SystemExit('Too many fellows for a %dx%d page: increase COLS/ROWS' % (COLS, ROWS))
    title_slot = slots[-1] if len(PEOPLE) < len(slots) else None
    people_slots = [sl for sl in slots if sl != title_slot]

    def paste_panel(art, poly):
        nonlocal page
        bx0 = min(p[0] for p in poly); by0 = min(p[1] for p in poly)
        mask = Image.new('L', (Wp, Hp), 0)
        ImageDraw.Draw(mask).polygon(poly, fill=255)
        layer = Image.new('RGB', (Wp, Hp)); layer.paste(art, (bx0, by0))
        page = Image.composite(layer, page, mask)

    def box(poly):
        xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
        return max(xs) - min(xs), max(ys) - min(ys)

    for i, ((f, cx, top, chin), slot) in enumerate(zip(PEOPLE, people_slots)):
        poly = [(s(x), s(y)) for x, y in panel_poly(*slot)]
        bw, bh = box(poly)
        im = ImageOps.exif_transpose(Image.open(os.path.join(HERE, f))).convert('RGB')
        art = spotlight(comicify(face_crop(im, cx, top, chin, bw, bh), S=S), TINTS[i % len(TINTS)], S=S)
        paste_panel(art, poly)
        print('panel', slot, f)

    if title_slot:
        poly = [(s(x), s(y)) for x, y in panel_poly(*title_slot)]
        bw, bh = box(poly)
        tp = halftone_bg(bw, bh, NAVY, NAVY2, s(10), s(3.6), bw / 2, bh * 0.45)
        td = ImageDraw.Draw(tp)
        td.polygon(burst(bw / 2, bh * 0.45, bw * 0.62, bw * 0.40, 14, 0.1), fill=YELLOW, outline=INK, width=s(4))
        td.polygon(burst(bw / 2, bh * 0.45, bw * 0.47, bw * 0.31, 14, 0.32), fill=ORANGE)
        for text, y, size, fill, stroke in [('NP3M', 0.43, 62, (255, 255, 255), 5), ('FELLOWS', 0.84, 36, YELLOW, 4)]:
            font = load_font(args.font, s(size))
            x, yy = bw / 2, bh * y
            td.text((x + s(5), yy + s(5)), text, font=font, fill=INK, anchor='mm', stroke_width=s(stroke), stroke_fill=INK)
            td.text((x, yy), text, font=font, fill=fill, anchor='mm', stroke_width=s(stroke), stroke_fill=INK)
        paste_panel(tp, poly)

    pd = ImageDraw.Draw(page)
    for slot in slots:
        poly = [(s(x), s(y)) for x, y in panel_poly(*slot)]
        pd.line(poly + [poly[0]], fill=INK, width=s(7), joint='curve')

    if S != 1:
        page = page.resize((W, H), Image.LANCZOS)
    page.save(args.out, quality=88, optimize=True, progressive=True)
    print('saved', args.out, page.size)


if __name__ == '__main__':
    main()
