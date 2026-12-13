# Aqua Beads patterns — a Claude skill by beatsland

A [Claude Code / Claude](https://docs.claude.com/en/docs/claude-code/skills) skill that designs
**Aqua Beads** (water-fusing bead) patterns and renders them as printable PDFs:

- the bead picture on a real **26-row offset board** (rows of 22 and 21 holes, 559 in total),
- a colour legend in Polish and English with **exact bead counts** and a total,
- page 2: a **numbered placement map** with row numbers,
- **beatsland** branding.

Ask Claude for e.g. *"zrób wzór do aquabeads: dinozaur T-Rex"* or give it a picture to convert.

| Page 1 | Page 2 |
|---|---|
| ![T-Rex pattern](examples/trex-page1.png) | ![Numbered map](examples/trex-page2.png) |

## Install

```bash
git clone https://github.com/janowak/aquabeads-skill ~/.claude/skills/aquabeads
```

Needs [`uv`](https://docs.astral.sh/uv/); the scripts pull their own Python dependencies.

## Use the scripts directly

```bash
# preview the board while designing
uv run scripts/render_pattern.py examples/trex.json --png-only --png preview.png
# full PDF
uv run scripts/render_pattern.py examples/trex.json -o trex.pdf
# picture -> pattern JSON (then touch it up by hand)
uv run scripts/image_to_pattern.py cat.png -o cat.json --title "Kotek" --colors 8 --bg "#FFFFFF"
```

Pattern format and design tips: see [SKILL.md](SKILL.md).

## License

Code: MIT. Fonts in `assets/fonts` (Baloo 2, Nunito): SIL Open Font License, see the OFL files.
Aqua Beads is a trademark of its owner; this project is not affiliated with it.
