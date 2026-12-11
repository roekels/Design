---
name: laser-cutting
description: Laser projects on the xTool M1 Ultra (20 W diode) in the Design workspace - engraving and cutting wood, MDF, plywood, acrylic, leather and card; tags, signs, ornaments, slot-together boxes and models, engraved cards. Produces Studio-ready SVGs on the colour layers with a run sheet. Never for vinyl, HTV or PVC (blade only, see vinyl-cutting).
---

# Laser cutting (xTool M1 Ultra)

**Read `../_shared/xtool/xtool-m1-ultra.md` first**: machine, colour layers, workflow,
svgkit API, sizes, welding, fonts. This file adds what is specific to laser work and
the workspace.

## In this workspace
- Projects: `2D-Design/laser-cutting/<project>/` (`cli/design new laser <name>`).
- Build with svgkit from a generator script in `design-files/` (e.g. `build.py`), so every
  change is a re-run:
  ```python
  import sys; from pathlib import Path
  sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "_shared/xtool/scripts"))
  from svgkit import Design, CARD_SIZES
  ```
- `cli/design check file.svg` validates with `--mode laser`; `cli/design render file.svg`
  writes the preview into `render-files/`.
- Variation sheet (from the repo root): `python 2D-Design/_shared/xtool/scripts/svgkit.py sheet <project>/render-files/variations.png A.png B.png C.png --labels "A · Script" "B · Serif" "C · Sans"`
- Multi-file stacks: `svgkit.py stack` must pass before export.

## Laser specifics
- Material is the first question: it decides kerf, detail size and whether laser is allowed at all.
- **Never laser PVC, vinyl, HTV or laminating pouches** (chlorine). Those go to `vinyl-cutting`.
- Pass order: engrave (black line, light-grey fill) → score (purple) → cut (red) last.
- Slot and tab fits for 3 mm MDF (measured 2026-11-15): press fit **2.75 mm**, slip fit **2.80 mm**.
  Draw the slot exactly; no extra kerf offset. New material or batch: cut a fit-test comb first
  and record the result in the project's `AGENTS.md` **and** in House lessons below.
- Engraving on wood reads darker than the preview, edges char: say so in the run sheet.
- Acrylic engraves white; plan contrast accordingly.

## Delivery
Machine SVG(s) + preview PNG + run sheet (modes and pass order, material, layer mapping,
any RUN-SHEET NOTE from svgkit). Machine SVGs are sent as attachments, previews rendered.

## House lessons
Dated, one line each. Add as projects teach them.
- 2026-11-15: 3 mm MDF, a 2.80 mm slot is slightly loose; 2.75 mm for press fit.
