# /// script
# requires-python = ">=3.10"
# dependencies = ["reportlab>=4.0", "pillow>=10"]
# ///
"""Render an Aqua Beads pattern (JSON) into a printable, beatsland-branded PDF.

Usage:
    uv run scripts/render_pattern.py pattern.json -o out.pdf [--png preview.png] [--image hero.png]

Board: hexagonal (offset) grid of 26 rows; odd rows (1st, 3rd, ...) have 22 holes,
even rows (2nd, 4th, ...) have 21 holes and are shifted right by half a hole.
559 holes in total.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
PALETTE_FILE = ROOT / "references" / "palette.json"

ROWS = 26
LONG = 22   # holes in rows 1, 3, 5, ... (index 0, 2, 4, ...)
SHORT = 21  # holes in rows 2, 4, 6, ... shifted by half a hole
ROW_RATIO = 0.9  # vertical row pitch / horizontal hole pitch (measured on a real board)
BOARD_PAD = 0.035  # board frame padding, as a fraction of board width
# board height / board width, given the frame padding and the row geometry
BOARD_H_PER_W = 2 * BOARD_PAD + (1 - 2 * BOARD_PAD) / LONG * (1 + (ROWS - 1) * ROW_RATIO)

BRAND = "beatsland"
BRAND_COLORS = ["#FF7A1A", "#FFD21F", "#4CAF2E", "#1FBFB8", "#2F6FE0", "#7B3FB0", "#E0338A", "#D91E2A", "#FF7A1A"]

TEXT = {
    "pl": {
        "subtitle": "– wzór do koralików Aqua Beads –",
        "colors": "Użyte kolory:",
        "pcs": "szt.",
        "total": "Razem:",
        "total_note": "559 otworów na tablicy",
        "footer": "Powodzenia i miłej zabawy!",
        "map": "Mapa wzoru",
        "map_hint": "Numer na koraliku = kolor z legendy. Liczby po lewej to numery rzędów.",
        "row": "rząd",
    },
    "en": {
        "subtitle": "– Aqua Beads pattern –",
        "colors": "Colours used:",
        "pcs": "pcs",
        "total": "Total:",
        "total_note": "559 holes on the board",
        "footer": "Good luck and have fun!",
        "map": "Pattern map",
        "map_hint": "Number on a bead = colour from the legend. Numbers on the left are row numbers.",
        "row": "row",
    },
}


# ----------------------------------------------------------------------------- pattern

class PatternError(ValueError):
    pass


def row_len(i: int) -> int:
    return LONG if i % 2 == 0 else SHORT


def load_pattern(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    palette = json.loads(PALETTE_FILE.read_text(encoding="utf-8"))
    colors = data.get("colors") or {}
    if not colors:
        raise PatternError("pattern needs a 'colors' map, e.g. {\"G\": \"green\"}")
    resolved = {}
    for sym, spec in colors.items():
        if len(sym) != 1 or sym in ". ":
            raise PatternError(f"colour symbol {sym!r} must be one character other than '.' and space")
        if isinstance(spec, str):
            if spec not in palette:
                raise PatternError(f"unknown palette colour {spec!r} for {sym!r}; see references/palette.json")
            resolved[sym] = dict(palette[spec], key=spec)
        elif isinstance(spec, dict) and "hex" in spec:
            resolved[sym] = {"pl": spec.get("pl", spec.get("en", sym)), "en": spec.get("en", spec.get("pl", sym)),
                             "hex": spec["hex"], "key": sym}
        else:
            raise PatternError(f"colour {sym!r} must be a palette key or {{hex, pl, en}}")

    rows = data.get("rows") or []
    if len(rows) != ROWS:
        raise PatternError(f"expected {ROWS} rows, got {len(rows)}")
    grid = []
    errors = []
    for i, raw in enumerate(rows):
        r = raw.replace(" ", "")
        n = row_len(i)
        if len(r) == n + 1 and n == SHORT and r[-1] == ".":
            r = r[:-1]  # tolerate a trailing filler dot on short rows
        if len(r) != n:
            errors.append(f"row {i + 1}: expected {n} cells, got {len(r)} ({raw!r})")
            continue
        bad = sorted({c for c in r if c != "." and c not in resolved})
        if bad:
            errors.append(f"row {i + 1}: unknown symbols {bad}")
        grid.append(r)
    if errors:
        raise PatternError("\n".join(errors))
    data["_colors"] = resolved
    data["_grid"] = grid
    counts = {s: 0 for s in resolved}
    for r in grid:
        for c in r:
            if c != ".":
                counts[c] += 1
    data["_counts"] = counts
    return data


# ----------------------------------------------------------------------------- colour utils

def hex_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def mix(c1, c2, t):
    return tuple(a + (b - a) * t for a, b in zip(c1, c2))


def luminance(c):
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


# ----------------------------------------------------------------------------- PDF

def build_pdf(pat: dict, out: Path, image: Path | None):
    from reportlab.lib.colors import Color
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas

    pdfmetrics.registerFont(TTFont("Title", str(FONTS / "Baloo2-ExtraBold.ttf")))
    pdfmetrics.registerFont(TTFont("Body", str(FONTS / "Nunito-Medium.ttf")))
    pdfmetrics.registerFont(TTFont("Bold", str(FONTS / "Nunito-ExtraBold.ttf")))

    lang = pat.get("lang", "pl")
    T = TEXT.get(lang, TEXT["pl"])
    accent = hex_rgb(pat.get("accent", "#FF7A1A"))
    soft = mix(accent, (1, 1, 1), 0.78)
    ink = (0.29, 0.16, 0.09)
    paper = (1.0, 0.985, 0.955)

    W, H = A4
    c = canvas.Canvas(str(out), pagesize=A4)
    c.setTitle(f"{pat.get('title', 'Aqua Beads')} – {BRAND}")
    c.setAuthor(BRAND)
    c.setSubject("Aqua Beads pattern")

    def col(rgb, a=1.0):
        return Color(*rgb, alpha=a)

    def bead(x, y, r, rgb, label=None):
        light = mix(rgb, (1, 1, 1), 0.55)
        dark = mix(rgb, (0, 0, 0), 0.38)
        c.saveState()
        c.setFillAlpha(1)  # alpha in the graphics state would also fade the shading
        c.setStrokeAlpha(1)
        p = c.beginPath()
        p.circle(x, y, r)
        c.clipPath(p, stroke=0, fill=0)
        c.radialGradient(x - r * 0.35, y + r * 0.35, r * 1.75,
                         [col(light), col(rgb), col(dark)], [0, 0.45, 1], extend=True)
        c.restoreState()
        c.setFillColor(col((1, 1, 1), 0.55))
        c.ellipse(x - r * 0.62, y + r * 0.18, x - r * 0.12, y + r * 0.62, stroke=0, fill=1)
        c.setStrokeColor(col(mix(rgb, (0, 0, 0), 0.5), 0.6))
        c.setLineWidth(0.35)
        c.circle(x, y, r, stroke=1, fill=0)
        if label is not None:
            fg = (0.1, 0.1, 0.1) if luminance(rgb) > 0.55 else (1, 1, 1)
            c.setFillColor(col(fg))
            fs = r * (1.05 if len(label) == 1 else 0.85)
            c.setFont("Bold", fs)
            c.drawCentredString(x, y - fs * 0.36, label)

    def hole(x, y, r):
        c.setFillColor(col((0.86, 0.89, 0.92)))
        c.setStrokeColor(col((0.70, 0.74, 0.79)))
        c.setLineWidth(0.6)
        c.circle(x, y, r * 0.86, stroke=1, fill=1)
        c.setFillColor(col((0.97, 0.98, 0.99)))
        c.circle(x + r * 0.12, y - r * 0.12, r * 0.6, stroke=0, fill=1)

    def board(x0, y0, w, labels: dict | None = None, row_numbers=False):
        """Draw board with top-left corner at (x0, y0); returns board height."""
        pad = w * BOARD_PAD
        p = (w - 2 * pad) / LONG
        rp = p * ROW_RATIO
        h = 2 * pad + p + (ROWS - 1) * rp
        c.setFillColor(col((0.93, 0.95, 0.97)))
        c.setStrokeColor(col((0.75, 0.79, 0.84)))
        c.setLineWidth(1.2)
        c.roundRect(x0, y0 - h, w, h, pad * 0.9, stroke=1, fill=1)
        c.setStrokeColor(col((1, 1, 1), 0.9))
        c.setLineWidth(1.6)
        c.roundRect(x0 + 3, y0 - h + 3, w - 6, h - 6, pad * 0.7, stroke=1, fill=0)
        r = p * 0.47
        for i, row in enumerate(pat["_grid"]):
            cy = y0 - pad - p / 2 - i * rp
            off = 0 if i % 2 == 0 else p / 2
            if row_numbers:
                c.setFillColor(col(ink, 0.7))
                c.setFont("Bold", p * 0.42)
                c.drawRightString(x0 - 4, cy - p * 0.15, str(i + 1))
            for j, s in enumerate(row):
                cx = x0 + pad + p / 2 + off + j * p
                if s == ".":
                    hole(cx, cy, r)
                else:
                    bead(cx, cy, r, hex_rgb(pat["_colors"][s]["hex"]),
                         labels.get(s) if labels else None)
        return h

    used = [s for s in pat["_colors"] if pat["_counts"][s] > 0]
    used.sort(key=lambda s: -pat["_counts"][s])
    total = sum(pat["_counts"].values())

    def background():
        c.setFillColor(col(paper))
        c.rect(0, 0, W, H, stroke=0, fill=1)
        # confetti of beads in the corners, in the pattern's colours
        import random
        rnd = random.Random(pat.get("title", ""))
        cols = [hex_rgb(pat["_colors"][s]["hex"]) for s in used] or [accent]
        for cx, cy in ((26, H - 26), (W - 26, 22)):
            for k in range(7):
                a = rnd.uniform(0, 2 * math.pi)
                d = rnd.uniform(0, 16)
                bead(cx + d * math.cos(a), cy + d * math.sin(a), rnd.uniform(3, 5.5), cols[k % len(cols)])

    def wordmark(x, y, size, center=False):
        c.setFont("Title", size)
        width = sum(pdfmetrics.stringWidth(ch, "Title", size) for ch in BRAND)
        if center:
            x -= width / 2
        for k, ch in enumerate(BRAND):
            c.setFillColor(col(hex_rgb(BRAND_COLORS[k % len(BRAND_COLORS)])))
            c.drawString(x, y, ch)
            x += pdfmetrics.stringWidth(ch, "Title", size)
        return width

    def pill(x, y, w, h, fill, stroke=None):
        c.setFillColor(col(fill))
        if stroke:
            c.setStrokeColor(col(stroke))
            c.setLineWidth(1)
        c.roundRect(x, y, w, h, h / 2 if h < 60 else 16, stroke=1 if stroke else 0, fill=1)

    def fit_font(text, font, size, max_w):
        while pdfmetrics.stringWidth(text, font, size) > max_w and size > 8:
            size -= 0.5
        return size

    def header(title_y_top):
        title = pat.get("title", "Aqua Beads")
        sub = pat.get("subtitle")
        hw = W - 2 * 40 - 120
        hh = 78 if sub else 60
        pill(40, title_y_top - hh, hw, hh, soft)
        fs = fit_font(title, "Title", 34, hw - 30)
        c.setFillColor(col(ink))
        c.setFont("Title", fs)
        c.drawCentredString(40 + hw / 2, title_y_top - 40, title)
        if sub:
            fs2 = fit_font(sub, "Title", 22, hw - 30)
            c.setFont("Title", fs2)
            c.drawCentredString(40 + hw / 2, title_y_top - 66, sub)
        c.setFont("Bold", 12)
        c.setFillColor(col(ink, 0.8))
        c.drawCentredString(40 + hw / 2, title_y_top - hh - 17, T["subtitle"])
        return hh

    def badge(cx, cy, R):
        c.setFillColor(col((1, 1, 1)))
        c.setStrokeColor(col(accent))
        c.setLineWidth(3)
        c.circle(cx, cy, R, stroke=1, fill=1)
        if image and image.exists():
            c.saveState()
            p = c.beginPath()
            p.circle(cx, cy, R - 2)
            c.clipPath(p, stroke=0, fill=0)
            c.drawImage(str(image), cx - R, cy - R, 2 * R, 2 * R, preserveAspectRatio=True, anchor="c", mask="auto")
            c.restoreState()
            c.setStrokeColor(col(accent))
            c.circle(cx, cy, R, stroke=1, fill=0)
        else:
            # mini bead flower made of the pattern's colours
            cols = [hex_rgb(pat["_colors"][s]["hex"]) for s in used] or [accent]
            br = R * 0.17
            bead(cx, cy + R * 0.16, br, cols[0])
            for k in range(6):
                a = math.pi / 2 + k * math.pi / 3
                bead(cx + 2.05 * br * math.cos(a), cy + R * 0.16 + 2.05 * br * math.sin(a), br,
                     cols[(k + 1) % len(cols)])
            wordmark(cx, cy - R * 0.62, R * 0.3, center=True)

    # ------------------------------------------------------------------ page 1
    background()
    top = H - 36
    hh = header(top)
    badge(W - 40 - 50, top - 48, 50)

    # legend geometry (below the board): fixed columns, as many rows as needed
    n = len(used)
    lcols = 4 if n > 3 else max(n, 1)
    lrows = math.ceil(n / lcols)
    item_h = 32
    lh = 32 + lrows * item_h + 6
    lx, lw = 30, W - 60
    bottom_row_y = 40        # baseline of the total / good-luck pills
    bottom_row_h = 42
    ly_top = bottom_row_y + bottom_row_h + 12 + lh

    # board: as large as the space between header and legend allows
    by = top - hh - 30
    avail = by - ly_top - 14
    bw = min(W - 60, avail / BOARD_H_PER_W)
    bx = (W - bw) / 2
    bh = board(bx, by, bw)
    ly_top = by - bh - 14

    # legend card
    c.setFillColor(col((1, 1, 1)))
    c.setStrokeColor(col(soft))
    c.setLineWidth(1.5)
    c.roundRect(lx, ly_top - lh, lw, lh, 12, stroke=1, fill=1)
    c.setFillColor(col(soft))
    c.roundRect(lx, ly_top - 26, lw, 26, 12, stroke=0, fill=1)
    c.rect(lx, ly_top - 26, lw, 12, stroke=0, fill=1)
    c.setFillColor(col(ink))
    c.setFont("Title", 15)
    c.drawString(lx + 14, ly_top - 19, T["colors"])
    labels = {}
    cw = (lw - 16) / lcols
    for k, s in enumerate(used):
        labels[s] = str(k + 1)
        info = pat["_colors"][s]
        cx0 = lx + 8 + (k % lcols) * cw
        cy = ly_top - 32 - (k // lcols) * item_h - item_h / 2
        bead(cx0 + 12, cy, 10, hex_rgb(info["hex"]))
        name = info[lang] if lang in info else info["pl"]
        other = info["en"] if lang == "pl" else info["pl"]
        c.setFillColor(col(ink))
        c.setFont("Bold", fit_font(name, "Bold", 10, cw - 32))
        c.drawString(cx0 + 28, cy + 2.5, name)
        c.setFillColor(col(ink, 0.75))
        sub = f"({other}) – {pat['_counts'][s]} {T['pcs']}"
        c.setFont("Body", fit_font(sub, "Body", 8, cw - 32))
        c.drawString(cx0 + 28, cy - 8.5, sub)

    # bottom row: total + good luck
    tw = 190
    pill(lx, bottom_row_y, tw, bottom_row_h, soft)
    c.setFillColor(col(ink))
    c.setFont("Title", 16)
    c.drawCentredString(lx + tw / 2, bottom_row_y + 20, f"{T['total']} {total} {T['pcs']}")
    c.setFont("Body", 7.5)
    c.drawCentredString(lx + tw / 2, bottom_row_y + 8, T["total_note"])
    fx = lx + tw + 12
    fw = lw - tw - 12
    pill(fx, bottom_row_y, fw, bottom_row_h, soft)
    c.setFillColor(col(ink))
    msg = pat.get("footer", T["footer"])
    fs = fit_font(msg, "Title", 18, fw - 50)
    c.setFont("Title", fs)
    c.drawCentredString(fx + fw / 2 - 8, bottom_row_y + 15, msg)
    mw = pdfmetrics.stringWidth(msg, "Title", fs)
    heart(c, fx + fw / 2 - 8 + mw / 2 + 13, bottom_row_y + 20, 6, col(dark_of(accent)))
    wordmark(W / 2, 18, 15, center=True)
    c.setFont("Body", 6.5)
    c.setFillColor(col(ink, 0.55))
    c.drawCentredString(W / 2, 9, "Aqua Beads · 26 rzędów 22/21 · 559 otworów" if lang == "pl"
                        else "Aqua Beads · 26 rows 22/21 · 559 holes")
    c.showPage()

    # ------------------------------------------------------------------ page 2: numbered map
    c.setFillColor(col(paper))
    c.rect(0, 0, W, H, stroke=0, fill=1)
    c.setFillColor(col(ink))
    c.setFont("Title", 24)
    c.drawString(40, H - 56, f"{T['map']}: {pat.get('title', '')}")
    c.setFont("Body", 10)
    c.drawString(40, H - 74, T["map_hint"])
    mw = W - 80 - 130
    mh = board(60, H - 92, mw, labels=labels, row_numbers=True)
    # compact legend on the right
    lx2 = 60 + mw + 14
    yy = H - 100
    for s in used:
        info = pat["_colors"][s]
        bead(lx2 + 10, yy, 9, hex_rgb(info["hex"]), labels[s])
        c.setFillColor(col(ink))
        c.setFont("Bold", 8.5)
        c.drawString(lx2 + 24, yy + 1, info[lang] if lang in info else info["pl"])
        c.setFont("Body", 7.5)
        c.drawString(lx2 + 24, yy - 8, f"{pat['_counts'][s]} {T['pcs']}")
        yy -= 26
    wordmark(W / 2, 22, 16, center=True)
    c.showPage()
    c.save()


def dark_of(rgb):
    return mix(rgb, (0, 0, 0), 0.25)


def heart(c, x, y, s, color):
    c.setFillColor(color)
    p = c.beginPath()
    p.moveTo(x, y - s)
    p.curveTo(x - s * 1.6, y + s * 0.1, x - s * 0.7, y + s * 1.3, x, y + s * 0.45)
    p.curveTo(x + s * 0.7, y + s * 1.3, x + s * 1.6, y + s * 0.1, x, y - s)
    c.drawPath(p, stroke=0, fill=1)


# ----------------------------------------------------------------------------- PNG preview

def build_png(pat: dict, out: Path, scale: int = 28):
    """Quick raster preview of the board only (for checking a design while iterating)."""
    from PIL import Image, ImageDraw
    p = scale
    rp = p * ROW_RATIO
    pad = p // 2
    w = int(2 * pad + LONG * p)
    h = int(2 * pad + p + (ROWS - 1) * rp)
    im = Image.new("RGB", (w, h), (236, 241, 246))
    d = ImageDraw.Draw(im)
    r = p * 0.46
    for i, row in enumerate(pat["_grid"]):
        cy = pad + p / 2 + i * rp
        off = 0 if i % 2 == 0 else p / 2
        for j, s in enumerate(row):
            cx = pad + p / 2 + off + j * p
            box = (cx - r, cy - r, cx + r, cy + r)
            if s == ".":
                d.ellipse(box, fill=(250, 251, 252), outline=(190, 196, 204))
            else:
                rgb = tuple(int(v * 255) for v in hex_rgb(pat["_colors"][s]["hex"]))
                d.ellipse(box, fill=rgb, outline=tuple(int(v * 0.6) for v in rgb))
    im.save(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pattern", type=Path)
    ap.add_argument("-o", "--out", type=Path, help="output PDF (default: next to the pattern)")
    ap.add_argument("--png", type=Path, help="also write a quick PNG preview of the board")
    ap.add_argument("--png-only", action="store_true", help="only write the PNG preview")
    ap.add_argument("--image", type=Path, help="optional picture for the round badge (top right)")
    a = ap.parse_args(argv)
    try:
        pat = load_pattern(a.pattern)
    except (PatternError, json.JSONDecodeError) as e:
        print(f"Pattern error:\n{e}", file=sys.stderr)
        return 2
    counts = {pat["_colors"][s]["en"]: n for s, n in pat["_counts"].items() if n}
    print(f"beads: {sum(counts.values())} / 559  {counts}")
    if a.png or a.png_only:
        png = a.png or a.pattern.with_suffix(".png")
        build_png(pat, png)
        print(f"preview: {png}")
    if not a.png_only:
        out = a.out or a.pattern.with_suffix(".pdf")
        image = a.image or (Path(pat["image"]) if pat.get("image") else None)
        if image and not image.is_absolute():
            image = (a.pattern.parent / image).resolve()
        build_pdf(pat, out, image)
        print(f"pdf: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
