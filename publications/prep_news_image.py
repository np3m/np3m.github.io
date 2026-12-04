#!/usr/bin/env python3
"""Make the figure and the 4:3 thumbnail for a news item.

    python3 -I publications/prep_news_image.py RAW_IMAGE NAME [--crop x0,y0,x1,y1]
                                               [--thumb-crop x0,y0,x1,y1] [--thumb-fill]

RAW_IMAGE is a PNG/JPEG (render PDF figures first, e.g. pdftoppm -png -r 180 -singlefile).
Writes news_images/NAME.(png|jpg) (at most 1400 px wide, transparency flattened onto
white) and news_images/NAME_thumb.(png|jpg) (640x480). By default the thumbnail shows
the whole figure (or --thumb-crop region) padded onto white; --thumb-fill crops it to
fill the 4:3 frame instead, which suits simulation snapshots. Plots are saved as PNG,
photo-like images as JPEG. Prints the two paths to use in the news spec.
"""
import argparse
import os

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def box(s):
    return tuple(int(v) for v in s.split(",")) if s else None


def flatten(im):
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, "white")
        bg.paste(im, mask=im.split()[-1])
        return bg
    return im.convert("RGB")


def save(im, base):
    small = im.resize((min(im.width, 400), max(1, im.height * min(im.width, 400) // im.width)))
    photo = small.getcolors(20000) is None          # more than 20000 colours: photo-like
    path = base + (".jpg" if photo else ".png")
    if photo:
        im.save(path, quality=88, optimize=True, progressive=True)
    else:
        im.save(path, optimize=True)
    return os.path.relpath(path, ROOT)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("raw")
    ap.add_argument("name")
    ap.add_argument("--crop")
    ap.add_argument("--thumb-crop")
    ap.add_argument("--thumb-fill", action="store_true")
    a = ap.parse_args()

    im = flatten(Image.open(a.raw))
    if a.crop:
        im = im.crop(box(a.crop))
    full = im if im.width <= 1400 else im.resize((1400, round(im.height * 1400 / im.width)), Image.LANCZOS)
    base = os.path.join(ROOT, "news_images", a.name)
    print(save(full, base))

    t = im.crop(box(a.thumb_crop)) if a.thumb_crop else im
    W, H = 640, 480
    if a.thumb_fill:
        if t.width * 3 > t.height * 4:      # too wide: trim the sides
            w = t.height * 4 // 3
            t = t.crop(((t.width - w) // 2, 0, (t.width - w) // 2 + w, t.height))
        else:                               # too tall: trim top and bottom
            h = t.width * 3 // 4
            t = t.crop((0, (t.height - h) // 2, t.width, (t.height - h) // 2 + h))
        thumb = t.resize((W, H), Image.LANCZOS)
    else:
        t = t.copy()
        t.thumbnail((W - 20, H - 20), Image.LANCZOS)
        thumb = Image.new("RGB", (W, H), "white")
        thumb.paste(t, ((W - t.width) // 2, (H - t.height) // 2))
    print(save(thumb, base + "_thumb"))


if __name__ == "__main__":
    main()
