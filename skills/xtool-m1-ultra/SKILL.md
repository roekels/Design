---
name: xtool-m1-ultra
description: Design projects for the xTool M1 Ultra end to end, from idea (birthday card, tag, sticker, t-shirt transfer, sign, ornament, slot-together box) to a Studio-ready SVG with red cut / black line-engrave / light-grey fill-engrave / gold foil / purple fold / blue guide layers, multi-file stacks registered 1:1, overlaps welded. Use for any laser, blade, pen, foil, inkjet, vinyl or heat-transfer project on the M1 Ultra or xTool Studio.
---

# xTool M1 Ultra: idea → Studio-ready SVG

## In the Design workspace (roekels/Design)
Only when the session has the Design repo checked out (it has `cli/design` and a root
`AGENTS.md`). In any other chat skip this section and use the scripts in this skill directly,
handing files over in the chat.
- Laser projects (wood, MDF, acrylic, leather, laser-cut card) live in
  `2D-Design/laser-cutting/<project>/` (`cli/design new laser <name>`); blade, pen, foil, vinyl,
  HTV, sticker and paper projects in `2D-Design/vinyl-cutting/<project>/` (`cli/design new vinyl <name>`).
  A job with both lives where the final cut happens. Repo rules: root `AGENTS.md`.
- Each project: generator script in `design-files/` (e.g. `build.py`, so every change is a re-run),
  previews and variation sheets in `render-files/`, machine SVGs and run sheet in `export-files/`,
  uploads in `reference-files/`, decisions and measurements in the project's `AGENTS.md`.
- Import svgkit from a generator in `design-files/`:
  ```python
  import sys; from pathlib import Path
  sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "skills/xtool-m1-ultra/scripts"))
  from svgkit import Design, CARD_SIZES
  ```
- Shortcuts: `cli/design check file.svg [--mode M]` (laser projects default to `laser`, vinyl
  projects to `blade`) and `cli/design render file.svg` (preview into `render-files/`).
- Paths below (`scripts/`, `fonts/`) are relative to `skills/xtool-m1-ultra/`.
- Finished projects the user liked go into that discipline's `examples/`.

Goal: hand back an SVG that imports into **xTool Studio** at true size, with every
object already on the right colour layer, plus a short run sheet (modes, order,
material prep). The person should only have to pick material settings and press go.

## The machine (what's available)

| Module / tool | Does | Work area |
|---|---|---|
| Laser, **20 W diode** | Engrave, cut, score | 300 × 300 mm |
| Blade, fine-point | Paper, cardstock, vinyl, HTV, up to ~1.5 mm | 300 × 300 mm |
| Blade, cutting blade | Thicker card, leather, up to ~2.5 mm | **295 × 295 mm** |
| Rotary blade | Fabric | ~295 × 295 mm |
| Pen | Draw / write with pens | 300 × 300 mm |
| Foil transfer tip / hot foil pen | Traces lines through foil sheet | 300 × 300 mm |
| Inkjet module | Full-colour print (print-then-cut) | **296 × 286 mm** |

Mats: LightGrip mat (blade, foil) and the **electrostatic mat** (paper/card cutting).
Also in the kit: heat-transfer film workflow (blade cut → heat press) and a laminator
(off-machine finishing step).

**Design limit:** keep artwork inside **290 × 290 mm** (5 mm margin on the 300 mm bed),
and inside 285 × 280 mm for inkjet jobs.

## Colour convention (non-negotiable)

Six colours; the chosen **mode** decides what they mean.

| Colour | Hex | Laser | Blade | Pen | Foil |
|---|---|---|---|---|---|
| Red | `#FF0000` | Cut | Cut | — | — |
| Black | `#000000` | **Line** engrave (strokes) | — | Draw | — |
| Light grey | `#999999` | **Fill** engrave (fills) | — | — | — |
| Gold | `#C9A227` | — | — | — | **Foil** (strokes only) |
| Purple | `#800080` | Fold: low-power score | Fold: light-pressure score | — | — |
| Blue | `#0000FF` | Guide, not processed | Guide | Guide | Guide |

- Red = always **stroke only**, no fill, 0.1 mm hairline, **closed paths**.
- Black = **line** engraving and pen: strokes only, no fill.
- Light grey `#999999` = **filled** engraving: fills only, no stroke. Separate colours mean
  line and fill jobs never get selected together by accident in Studio; give each its own
  settings (fill = scan/raster, line = vector). `engrave_path(fill=True)`, filled text and
  `circle(fill=True)` write light grey automatically; the validator rejects black fills.
- Pen and foil only follow lines, so they never get light-grey fills (hatch instead).
- Gold = foil, stroke only (`foil` layer, `singleline_text()` defaults to it). Gold makes
  foil paths instantly recognisable in Studio, separate from black engraving/pen.
- Purple = fold lines, stroke only. Assign a score setting in Studio (laser at low power,
  or blade with light pressure) so it creases without cutting through.
- Blue = card outline, centre marks, bleed, registration. Set the blue layer to
  **Ignore / don't output** in Studio, or delete it before running.
- Inkjet artwork is the only exception: any colours, in its own `print` layer, with a red
  cut contour around it for print-then-cut.

## Workflow

### 1. Brief (ask only what's missing; one round of questions max)
Use the multiple-choice question tool when available. Always cover:
- **What and for whom**: occasion, names, date, text exactly as it should read.
- **Material** (always ask; it changes the design, not just the settings):
  - *Paper / cardstock*: floppy, tears, small parts get lost. Keep ≥ 2 mm bridges,
    avoid long thin strips and tiny islands, use the electrostatic mat, blade or
    low-power laser. Folds need a purple score line.
  - *3 mm plywood / wood*: rigid, so fine detail and thin strips survive. Allow for
    kerf on anything that slots together (see **Slot & tab fits** below for measured
    values); char marks on edges;
    engraving reads darker. Laser only.
  - *Acrylic*: laser cut and engrave (engraving shows white); no blade.
  - *Vinyl / HTV / laminated*: blade only, never laser; HTV mirrored.
  - Material also decides tool changes (e.g. foil then blade = swap heads mid-job), so
    plan the pass order around as few swaps as possible.
- **Outline, filled or mixed**: do they want outline (line) shapes, filled shapes,
  or a mix? It can be changed in Studio later, but it steers the look and how welding is set up.
- **Size / format** (default: standard card sizes below) and **style**.

### 2. Pick the process plan
Choose the cheapest set of passes that gives the look. Typical recipes:

| Project | Passes (in order) |
|---|---|
| Folded birthday card, foiled title | Foil (black) → blade cut outline (red) on electrostatic mat; score the purple fold line |
| Wood/acrylic tag or ornament | Laser engrave (black) → laser cut (red) |
| Pen-written place cards | Pen (black) → blade cut (red) |
| Printed sticker sheet | Inkjet print → blade kiss/through cut (red contour) |
| T-shirt transfer (HTV) | Blade cut (red), **mirrored**, on LightGrip mat → weed → heat press |
| Laminated label/bookmark | Design + print → laminate off-machine → **blade** cut (red) |
| Layered paper art | One SVG per paper colour, red cuts, blue registration marks |

Order rule: **engrave / draw / foil / print first, cut last** (cutting frees the part
and it can shift).

### 3. Design: always 2–3 variations on the first draft
- On the first draft, always build **at least 2, ideally 3 variations** so the user can
  choose, e.g. layout, motif or outline vs filled. When text is involved, a good default set is
  **cursive / serif / sans-serif** treatments of the same layout.
- Give each variation its own SVG (`design-A.svg`, `-B`, `-C`), preview each, and combine
  them with `svgkit.py sheet` into one labelled image so the user picks at a glance.
- After the user picks, refine only that one.

### 3b. Design rules
- Work in **millimetres**, origin top-left, 1 SVG unit = 1 mm.
- Keep minimum feature sizes: blade on paper ≥ 1 mm details, ≥ 2 mm gaps; laser text
  ≥ 2 mm cap height for engrave, ≥ 4 mm for cut-out text; foil/pen lines get one
  pass only, so use outlines/strokes rather than filled shapes.
- To cut a line *through* (ECG line, swirl, border), use `cut_stroke(points)`: a
  **1 mm rounded channel** by default (closed window, round ends). An open red line would only slit the card.
  Keep ≥ 2 mm card bridges between separate windows.
- Cut-out text and stencils need bridges for counters (O, A, e…) or a stencil font.
- Convert **all text to paths** (custom fonts won't exist on the Studio machine).
- **Foil and pen text: use single-line text**, `d.singleline_text("TEXT", x, y, cap_height=3)`
  (bundled OFL font *Relief SingleLine*, in `fonts/`). Normal fonts come out as hollow
  double-line letters because the tip only traces outlines. All caps with
  `letter_spacing≈0.3×cap` looks classic in gold.
- **One SVG per module/pass** (e.g. `design-laser.svg` + `design-foil.svg`): each file
  holds only that module's paths. For the user preview, build one extra
  `design-preview.svg` with everything stacked (not a machine file).

### 4. Build the SVG with the helper
`scripts/svgkit.py` (Python stdlib; fontTools optional for text-to-path):

```python
import sys; sys.path.insert(0, "<skill dir>/scripts")
from svgkit import Design, CARD_SIZES

d = Design(*CARD_SIZES["A6-fold-landscape"])   # flat size of a folded card
d.fold_line(d.w/2, 0, d.w/2, d.h)               # purple fold/score line
d.cut_rect(0, 0, d.w, d.h, r=3)                 # outline, 3 mm corners
d.text_path("Happy Birthday!", font="fonts/MyScript.ttf", size=14,
            x=d.w*0.75, y=60, anchor="middle", layer="engrave", fill=False,
            max_width=d.w/2 - 16)                # front panel, 8 mm margins; auto-welded
d.weld_path([d_heart, d_star], layer="cut")      # merge any overlapping cut shapes
d.engrave_path("M 10 10 C ...", fill=False)     # stroke path for foil/pen
d.cut_stroke([(x1, y1), (x2, y2), ...])           # LINE cut-out: 1 mm rounded channel
d.save("out/birthday-card.svg", mirror=False)   # mirror=True for HTV
```

Layers written as `<g id="cut">`, `<g id="fold">`, `<g id="engrave">`, `<g id="guide">`, `<g id="print">`.
`save()` prints any `RUN-SHEET NOTE:` lines; copy them into the run sheet.
Arbitrary SVG path data, circles, rects and polylines are supported; hand-written SVG
is fine too as long as it passes validation.

### 5. Validate (always)
```
python scripts/svgkit.py validate out/birthday-card.svg --mode blade
```
Checks: mm units and matching viewBox, size vs. the mode's work area, only the four
colours outside `print`, red/purple = stroke-only, no `<text>`, no raster in cut/engrave
layers, no clip-paths/masks/filters, open red paths, and **crossing cut lines**
(ERROR) or crossing pen/foil lines (WARN). Fix every ERROR before handing over.

### 6. Preview, inspect, redo
Render a PNG of every variation and **look at it yourself** before the user sees it:
`python scripts/svgkit.py preview out/design-A.svg`
(uses cairosvg, rsvg-convert, ImageMagick, Inkscape or headless Chromium, whichever exists).
Check: text inside its panel (the script only warns about the outer edge), spacing and
balance, nothing cramped or colliding, text mirrored only for HTV, cut lines closed,
bridges ≥ 2 mm on paper, fold lines in the right place.
**If it doesn't look presentable, fix and re-render before sending.** Never hand over a
first render you wouldn't show a client. Then:
`python scripts/svgkit.py sheet out/variations.png out/design-A.png out/design-B.png out/design-C.png --labels "A · Cursive" "B · Serif" "C · Sans"`

### 7. Deliver
Send the SVG (and preview) with a short **run sheet**:
- Mode(s) to select in Studio and the pass order
- Mat (electrostatic / LightGrip) and material placement
- Layer → process mapping (red: cut, black: line engrave/draw, light grey: fill engrave, gold: foil, purple: score, blue: ignore)
- For multi-file jobs: "snap the blue frames together" and the `stack` check result
- Any RUN-SHEET NOTE from the script (e.g. "weld in Studio")
- Anything special: mirror for HTV, laminate before cutting, framing first

## Slot & tab fits (measured on Ruan's M1 Ultra, 3 mm MDF)
The 20 W diode removes more than expected: on a fit-test comb (2026-11-15) a slot drawn at
**2.80 mm was still slightly loose** for 3 mm MDF. So draw slots and mortises *narrower*
than the sheet, never wider:

| Joint | Draw slot / mortise as | 3 mm MDF |
|---|---|---|
| **Press fit** (permanent, holds without glue: cross-halving, tabs into a base) | thickness − 0.25 mm, **at most** thickness − 0.25 | **2.75 mm** |
| **Slip fit** (long parts that slide in and out, take-apart) | thickness − 0.20 mm | **2.80 mm** |

- Draw the slot width exactly; do not add a separate kerf offset on top (the values above
  already include the kerf).
- Different material, thickness or a new batch of MDF: cut a quick **fit-test comb** first
  (open slots + closed mortises in 0.05 mm steps, each width engraved under it, plus a
  test key with the real tab) and use the narrowest slot that still presses in by hand.
- Cross-halving joints: each half-slot runs ~0.2 mm past the middle so the plates sit flush.
- Tabs into a base plate: tab depth = sheet thickness, so it ends flush underneath.

## Multi-file projects: registration frame (stack 1:1)
Studio staggers files dropped in together, so their true position is lost. Fix:
- `Design(...)` writes a **blue full-canvas frame** (`id="frame"`) by default. Every file of
  one project uses the **same canvas size**, so the frames match exactly.
- In Studio: import all files, snap the frames onto each other (or align them), and the
  laser, foil, pen and cut paths line up perfectly. Blue is ignored when processing.
- Always run `python scripts/svgkit.py stack design-laser.svg design-foil.svg ...` before
  delivering; it fails if canvas, viewBox or frame differ. Never crop a file to its content.

## xTool Studio import checklist
- Settings → File / Import Setting: **Keep its size** (or "Ask me every time"), so it never
  auto-scales. Auto-detect units **on**.
- SVG import DPI only matters for px-based files; ours are in mm, so size is exact.
  If a file still comes in wrong, check the DPI setting (96 vs 72).
- Studio V1.9+ may auto-merge same-style objects on import; that's fine, since our layers
  are already split by colour.
- After import, assign per colour: red → Cut, black → Line engrave / Draw,
  light grey → Fill engrave, gold → Foil,
  purple → Score, blue → ignore.

## Safety and material rules
- **Never laser PVC, vinyl, HTV or laminating pouches** (chlorine fumes, damages the machine).
  These are blade-only. Laminated items are blade-cut.
- Laser only on materials Studio lists or the person confirms (wood, paper, card,
  leather, acrylic). Cardstock with foil/plastic coating: blade.
- HTV: design **mirrored**, shiny carrier side down.
- Foil: foil sheet taped on all four sides, matte/soft paper underneath works best.

## Standard sizes (flat, in mm)
| Key | Size | Notes |
|---|---|---|
| A6 | 105 × 148 | Postcard / flat card |
| A6-fold-landscape | 210 × 148 | Folds to A6 portrait (purple fold at x = 105) |
| A6-fold-portrait | 105 × 296 | Folds to A6 landscape (purple fold at y = 148) |
| A5 | 148 × 210 | Flat card / invitation |
| A5-fold | 296 × 210 | Folds to A5 portrait. Laser / fine-point blade only; 1 mm too wide for the cutting blade, and inside the 5 mm margin, so place it carefully |
| DL | 99 × 210 | Flat; DL-fold 198 × 210 |
| Square-140 | 140 × 140 | Flat; Square-140-fold 280 × 140 |
| C6 envelope | 114 × 162 | Fits A6 cards |
| Gift tag | 50 × 90 | Hole Ø 5 mm, 8 mm from top |
| Bookmark | 50 × 180 | |
| A4 sheet | 210 × 297 | Max standard sheet on the bed |

All are in `CARD_SIZES` in the script. An A4 sheet fits; anything bigger than
290 × 290 mm must be tiled or rethought.

## Welding overlaps (no cut over cut)
Overlapping shapes make the blade, laser, pen or foil go over the same spot twice:
sticker sheets tear, foil doubles up, pen lines blot. Ruan's fix in Studio is a
**0.01 mm outline around the whole shape**, which merges everything into one single line.
The script does the same before export:
- `text_path(...)` welds automatically on the cut layer and for stroked (pen/foil/line)
  text; script fonts with touching or overlapping letters come out as one outline.
- `weld_path([d1, d2, ...], layer=...)` merges any overlapping shapes (heart over a
  circle, connected lettering, etc.).
- Engine: `skia-pathops` (exact, keeps curves) → `shapely` (adds the 0.01 mm outline) →
  if neither is installed, it keeps the shapes unwelded and prints a RUN-SHEET NOTE
  to weld in Studio. Install one first: `pip install skia-pathops` (or `shapely`).
- The validator flags any remaining crossings, so nothing slips through.
- Filled laser engraving doesn't need welding (overlapping fills engrave once).

## Fonts
Font choice is flexible; any font file works. Ask which font if it matters, look for
the file in the person's font folders or attachments, and outline it with
`text_path(font=...)`. Script fonts are fine for cutting, pen and foil because the text
is welded. If no font file is available, say so rather than substituting silently.

## Laser specifics
- Material is the first question: it decides kerf, detail size and whether laser is allowed at all.
- Pass order: engrave (black line, light-grey fill) → score (purple) → cut (red) last.
- Engraving on wood reads darker than the preview and edges char: say so in the run sheet.
- Acrylic engraves white; plan the contrast for that.
- New material or batch with slots: cut a fit-test comb first and record the result in the
  project's `AGENTS.md` and in House lessons below.

## Blade, vinyl, pen and foil specifics
- HTV: mirrored (`save(..., mirror=True)`), and say so in the file name:
  `shirt-final-htv-MIRRORED.svg`.
- Vinyl decals and stickers: weld everything, no islands under ~2 mm, add a weeding box
  (red rectangle 3 mm around the design).
- Paper and card: electrostatic mat, ≥ 2 mm bridges, ≥ 1 mm details, purple score for folds.
- Print-then-cut stickers: artwork on the `print` layer inside 285 × 280 mm, red contour.

## House lessons
Dated, one line each. Add as projects teach them.
- 2026-11-15: 3 mm MDF, a slot drawn at 2.80 mm is slightly loose; 2.75 mm for a press fit.
