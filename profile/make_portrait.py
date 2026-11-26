"""Turn a photo + subject mask into a coloured ASCII portrait (profile/portrait.json).

Run locally once (needs Pillow + numpy):
    swift profile/cutout.swift photo.jpg mask.png      # macOS Vision background removal
    python profile/make_portrait.py photo.jpg mask.png

The GitHub Action never runs this: it only reads the committed portrait.json.
"""
import colorsys
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

COLS = 84
CELL_ASPECT = 1.72          # glyph cell height / width in the SVG (line 9.3px, char 5.4px)
RAMP = " .,:;-=+*cox%#@"    # dark -> bright (we draw on a dark terminal)
OUT = Path(__file__).with_name("portrait.json")


def neon(rgb, v):
    """Keep the photo's hue, lift saturation for the neon look, and tie lightness to the
    glyph brightness v (0..1) so the face reads on #0d1117."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    l = 0.42 + 0.46 * v
    s = min(1.0, s * 1.35 + 0.12)
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    q = lambda v: min(255, round(v * 255 / 24) * 24)   # quantise -> longer same-colour runs
    return "#%02x%02x%02x" % (q(r), q(g), q(b))


def main(photo, mask_path):
    img = Image.open(photo).convert("RGB")
    mask = Image.open(mask_path).convert("L").resize(img.size)
    box = mask.point(lambda v: 255 if v > 40 else 0).getbbox()
    img, mask = img.crop(box), mask.crop(box)

    rows = round(COLS * img.height / img.width / CELL_ASPECT)
    small = img.resize((COLS, rows), Image.LANCZOS)
    m = mask.resize((COLS, rows), Image.LANCZOS)
    # brightness: sharpen at full size first (keeps eyes/glasses/beard edges), then
    # stretch using only the pixels inside the subject, so the background can't eat the range
    g = img.convert("L").filter(ImageFilter.UnsharpMask(radius=4, percent=160, threshold=2))
    g = np.asarray(g.resize((COLS, rows), Image.LANCZOS), dtype=float)
    inside = np.asarray(m) >= 110
    # histogram equalisation over the subject only: every density level gets used,
    # so mid-tone skin doesn't collapse into dots
    vals = np.sort(g[inside])
    lum = np.searchsorted(vals, g, side="right") / len(vals)

    lines = []
    for y in range(rows):
        runs = []                      # [[text, colour], ...]
        for x in range(COLS):
            if m.getpixel((x, y)) < 110:
                ch, col = " ", None
            else:
                v = lum[y, x]
                ch = RAMP[max(1, min(len(RAMP) - 1, round(v * (len(RAMP) - 1))))]
                col = neon(small.getpixel((x, y)), v)
            if runs and runs[-1][1] == col:
                runs[-1][0] += ch
            else:
                runs.append([ch, col])
        lines.append(runs)

    OUT.write_text(json.dumps({"cols": COLS, "rows": rows, "lines": lines}, separators=(",", ":")))
    print(f"portrait {COLS}x{rows} -> {OUT}")
    for runs in lines:
        print("".join(t for t, _ in runs))


if __name__ == "__main__":
    main(*sys.argv[1:3])
