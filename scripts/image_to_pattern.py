# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow>=10", "numpy"]
# ///
"""Turn a picture into an Aqua Beads pattern JSON (26 rows, 22/21 holes, offset grid).

Usage:
    uv run scripts/image_to_pattern.py picture.png -o pattern.json --title "Kotek" [--colors 8]

Each hole samples the picture at its position on the offset grid and takes the nearest
palette colour. Transparent pixels (or pixels close to --bg) stay empty.
Always review the result with render_pattern.py --png-only and touch it up by hand.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PALETTE = json.loads((ROOT / "references" / "palette.json").read_text(encoding="utf-8"))
PALETTE.pop("_note", None)
ROWS, LONG, SHORT, ROW_RATIO = 26, 22, 21, 0.9
SYMBOLS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float)


def to_lab(c):
    c = np.asarray(c, float) / 255
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ m.T / np.array([0.9505, 1.0, 1.089])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image", type=Path)
    ap.add_argument("-o", "--out", type=Path, required=True)
    ap.add_argument("--title", default="Wzór")
    ap.add_argument("--subtitle")
    ap.add_argument("--lang", default="pl")
    ap.add_argument("--colors", type=int, default=10, help="max number of colours to keep")
    ap.add_argument("--only", help="comma-separated palette keys to choose from")
    ap.add_argument("--bg", help="hex colour treated as background (left empty), e.g. #FFFFFF")
    ap.add_argument("--bg-tolerance", type=float, default=12, help="Lab distance for --bg")
    a = ap.parse_args()

    keys = [k.strip() for k in a.only.split(",")] if a.only else list(PALETTE)
    pal_lab = to_lab(np.array([rgb(PALETTE[k]["hex"]) for k in keys]))

    im = Image.open(a.image).convert("RGBA")
    w, h = im.size
    # fit the board's aspect into the picture (board is ~22 wide x 23.5 tall in hole pitches)
    bw_units, bh_units = LONG, 1 + (ROWS - 1) * ROW_RATIO
    scale = min(w / bw_units, h / bh_units)
    ox, oy = (w - bw_units * scale) / 2, (h - bh_units * scale) / 2
    arr = np.asarray(im, float)

    def sample(cx, cy):
        r = max(1, int(scale * 0.3))
        x0, x1 = int(max(cx - r, 0)), int(min(cx + r + 1, w))
        y0, y1 = int(max(cy - r, 0)), int(min(cy + r + 1, h))
        patch = arr[y0:y1, x0:x1].reshape(-1, 4)
        if patch[:, 3].mean() < 128:
            return None
        return np.median(patch[patch[:, 3] >= 128][:, :3], axis=0)

    bg_lab = to_lab(rgb(a.bg)) if a.bg else None
    cells = []  # (row, col, palette index or None)
    for i in range(ROWS):
        n = LONG if i % 2 == 0 else SHORT
        off = 0 if i % 2 == 0 else 0.5
        for j in range(n):
            cx = ox + (j + 0.5 + off) * scale
            cy = oy + (0.5 + i * ROW_RATIO) * scale
            px = sample(cx, cy)
            idx = None
            if px is not None:
                lab = to_lab(px)
                if bg_lab is None or np.linalg.norm(lab - bg_lab) > a.bg_tolerance:
                    idx = int(np.argmin(np.linalg.norm(pal_lab - lab, axis=1)))
            cells.append((i, j, idx))

    # keep the N most used colours, remap the rest to the nearest kept one
    used = {}
    for *_, k in cells:
        if k is not None:
            used[k] = used.get(k, 0) + 1
    keep = sorted(used, key=lambda k: -used[k])[: a.colors]
    remap = {k: min(keep, key=lambda q: np.linalg.norm(pal_lab[q] - pal_lab[k])) for k in used}
    sym = {k: SYMBOLS[n] for n, k in enumerate(keep)}

    rows = []
    for i in range(ROWS):
        rows.append("".join("." if k is None else sym[remap[k]] for (r, _, k) in cells if r == i))
    pattern = {"title": a.title, "lang": a.lang, "colors": {sym[k]: keys[k] for k in keep}, "rows": rows}
    if a.subtitle:
        pattern["subtitle"] = a.subtitle
    a.out.write_text(json.dumps(pattern, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {a.out} with {len(keep)} colours")


if __name__ == "__main__":
    main()
