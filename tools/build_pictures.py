#!/usr/bin/env python3
"""Export the five approved website pictures as WebP into assets/img/ (CTO-222, CCO-R247 I).

Usage: python3 -I tools/build_pictures.py SRC_DIR
SRC_DIR holds 24.jpg 31.jpg 12.jpg 2.jpg 28.jpg, the files of Drive folder 'PV grid approved (CCO-131)'
(#24 v10 hero, #31 v3, #12, #2, #28 v5); the folder is outside the repo and never committed.
Hero #24: 4:5 crop from the top left, cards 16:9 centred crops. Widths 800 and 1600, never upscaled
(a source narrower than 1600 px gets its own width as the large size). Prints file sizes and width x height.
Needs Pillow.
"""
import pathlib
import sys

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "img"
# name -> (source file, aspect w, aspect h, anchor x, anchor y, quality)
JOBS = {
    "hero-trailers": ("24.jpg", 4, 5, 0.0, 0.0, 72),
    "card-fleet": ("31.jpg", 16, 9, 0.5, 0.5, 76),
    "card-oem": ("12.jpg", 16, 9, 0.5, 0.5, 76),
    "card-suppliers": ("2.jpg", 16, 9, 0.5, 0.5, 76),
    "card-cities": ("28.jpg", 16, 9, 0.5, 0.5, 74),
}
SIZES = (800, 1600)


def crop(im, aw, ah, ax, ay):
    w, h = im.size
    if w * ah > h * aw:  # too wide
        nw, nh = round(h * aw / ah), h
    else:
        nw, nh = w, round(w * ah / aw)
    x = round((w - nw) * ax)
    y = round((h - nh) * ay)
    return im.crop((x, y, x + nw, y + nh))


def main():
    src = pathlib.Path(sys.argv[1])
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (f, aw, ah, ax, ay, q) in JOBS.items():
        im = Image.open(src / f).convert("RGB")
        c = crop(im, aw, ah, ax, ay)
        for wd in SIZES:
            if c.width < wd:  # no upscaling: the largest export is the source width
                wd = c.width
            r = c.resize((wd, round(wd * ah / aw)), Image.LANCZOS)
            p = OUT / ("%s-%d.webp" % (name, wd))
            r.save(p, "WEBP", quality=q, method=6)
            print("%s %dx%d %d bytes" % (p.name, r.width, r.height, p.stat().st_size))


if __name__ == "__main__":
    main()
