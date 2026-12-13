---
name: aquabeads
description: Designs Aqua Beads (water-fusing bead) patterns and renders them as a printable, beatsland-branded PDF with the bead layout on a real 22/21 × 26 offset board, a colour legend with exact bead counts, and a numbered placement map. Use when someone asks for an Aqua Beads / aquabeads / koraliki wodne pattern, a "wzór do koralików", a bead template of an animal, character or object, or wants a picture turned into a bead pattern.
---

# Aqua Beads patterns (beatsland)

Aqua Beads are small plastic beads that fuse together when sprayed with water. Kids place them
on a clear tray following a printed pattern, spray, let it dry and lift out the finished figure.

This skill produces a **PDF pattern**: page 1 is the picture of the beads on the board with a colour
legend, exact counts and a total; page 2 is a numbered map (number on each bead = legend colour,
row numbers on the left) for placing beads one by one. Branding **beatsland** is built in.

## The board (do not change)

- 26 rows, **hexagonal / offset**: rows 1, 3, 5 … have **22** holes; rows 2, 4, 6 … have **21**
  holes and sit half a hole to the right. 13 × 22 + 13 × 21 = **559 holes**.
- A pattern is 26 strings, one per row from the top: odd rows 22 characters, even rows 21.
  `.` is an empty hole, any other character is a colour symbol.
- Because of the offset, a vertical line in the pattern zig-zags by half a bead. Think of it as a
  honeycomb: the neighbours of cell *j* in a short row are *j* and *j+1* of the rows above and below;
  the neighbours of cell *j* in a long row are *j-1* and *j* of the short rows.

## Workflow

1. **Agree on the subject.** If the request is vague, ask about pose (side view, face only),
   style (cute or realistic) and language of the PDF (default Polish, `"lang": "en"` for English).
   Otherwise pick sensible defaults and go.
2. **Make the pattern JSON** (format below), either:
   - **Design it yourself** (the usual path). Sketch the silhouette first so it fills most of
     the board, then add a 1-bead dark outline, then inner details (eyes, mouth, belly, spots).
     Rules of thumb: 5–10 colours; eyes of 1–4 beads with a white highlight; a darker shade of the
     main colour for outline and shading, a light one for belly or highlights; leave the background
     empty unless the user wants a scene (a strip of grass/ground at the bottom is a nice touch).
     Small features need at least 2 beads to read.
   - **Convert a picture** the user gives you:
     `uv run scripts/image_to_pattern.py picture.png -o pattern.json --title "..." --colors 8 --bg "#FFFFFF"`
     then clean it up by hand (stray beads, missing outline, eyes).
3. **Preview and iterate.** Render the board only and look at the PNG with the Read tool:
   `uv run scripts/render_pattern.py pattern.json --png-only --png /tmp/preview.png`
   The script validates row lengths and symbols and prints bead counts. Fix anything that looks
   off (asymmetry, broken outline, unrecognisable features) and preview again. Usually 2–3 rounds.
4. **Render the PDF:**
   `uv run scripts/render_pattern.py pattern.json -o pattern.pdf`
   Optional `--image hero.png` puts a picture in the round badge at the top right (otherwise a
   beatsland bead badge is drawn). Open the PDF pages (e.g. render with PyMuPDF) and check them.
5. Give the user the PDF path, the colour list with counts and the total.

Save the pattern JSON next to the PDF so it can be edited later.

## Pattern format

```json
{
  "title": "Tyranozaur Rex",
  "subtitle": "(T-Rex)",
  "lang": "pl",
  "accent": "#4CAF2E",
  "colors": { "G": "green", "D": "dark_green", "K": "black", "W": "white",
              "X": { "hex": "#9B5DE5", "pl": "Fioletowy neon", "en": "Neon Purple" } },
  "rows": [
    "............DDDDDD....",
    "...........DGGGGGGD..",
    "... 26 rows in total: 22, 21, 22, 21 ..."
  ]
}
```

- `colors` maps one-character symbols to keys of `references/palette.json` (Polish + English
  names and print colours for ~30 typical Aqua Beads colours) or to a custom `{hex, pl, en}`.
- `accent` tints the header and pills; pick the dominant colour of the design.
- Optional: `footer` (replaces "Powodzenia i miłej zabawy!"), `image` (badge picture, path
  relative to the JSON).
- Spaces in rows are ignored, so you may group cells for readability.

See `examples/trex.json` and `examples/trex.pdf` for a complete example.

## Requirements

`uv` (the scripts declare their own dependencies: reportlab, pillow, numpy). Fonts (Baloo 2,
Nunito, OFL) are bundled in `assets/fonts` and cover Polish characters.
