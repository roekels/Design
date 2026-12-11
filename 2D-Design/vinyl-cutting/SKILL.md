---
name: vinyl-cutting
description: Blade, pen and foil projects on the xTool M1 Ultra in the Design workspace - vinyl decals, HTV T-shirt transfers, sticker sheets (print-then-cut), paper and card cutting, pen-drawn and gold-foiled cards, laminated labels. Produces Studio-ready SVGs on the colour layers with a run sheet. Laser work goes to laser-cutting.
---

# Vinyl, blade, pen and foil (xTool M1 Ultra)

**Read `../_shared/xtool/xtool-m1-ultra.md` first**: machine, colour layers, workflow,
svgkit API, sizes, welding, single-line font. This file adds what is specific to blade
work and the workspace.

## In this workspace
- Projects: `2D-Design/vinyl-cutting/<project>/` (`cli/design new vinyl <name>`).
- Build with svgkit from a generator script in `design-files/` (e.g. `build.py`):
  ```python
  import sys; from pathlib import Path
  sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "_shared/xtool/scripts"))
  from svgkit import Design, CARD_SIZES
  ```
- `cli/design check file.svg` validates with `--mode blade`; pass `--mode pen`, `foil`,
  `cutting-blade` or `inkjet` for those passes. `cli/design render file.svg` previews into
  `render-files/`.
- One SVG per module/pass (e.g. `card-foil.svg` + `card-blade.svg`), same canvas, blue frame;
  `svgkit.py stack` must pass before export.

## Blade specifics
- **HTV is mirrored** (`save(..., mirror=True)`), shiny carrier side down, LightGrip mat.
  Say "mirrored" in the run sheet and the file name: `shirt-final-htv-MIRRORED.svg`.
- Vinyl decals and stickers: weld everything (`weld_path`), no cut over cut, keep weeding
  in mind: no islands under ~2 mm, add a weeding box (red rectangle 3 mm around) for decals.
- Paper and card: electrostatic mat, ≥ 2 mm bridges, ≥ 1 mm details, purple score for folds.
- Pen and foil: single-line text (`singleline_text`), strokes only, no fills (hatch instead).
- Print-then-cut stickers: artwork on the `print` layer inside 285 × 280 mm, red contour.
- Cutting blade (thicker card, leather) has a 295 × 295 mm work area.
- Pass order: foil / pen / print first, cut last. Plan head swaps to a minimum.

## Delivery
Machine SVG(s) + preview PNG + run sheet (mode, mat, pass order, layer mapping, mirror,
material prep such as taping foil on all four sides).

## House lessons
Dated, one line each. Add as projects teach them.
