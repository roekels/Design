# Design skills for Claude

Three skills for making things with Claude, packaged as the `design` plugin:

| Skill | For |
|---|---|
| `design:svg-studio` | Clean, editable SVG: illustrations, icons, logos, lettering, animated SVGs, SVGs with sound, PNG/PDF/GIF/MP4 export. Renders and checks before handing over. |
| `design:xtool-m1-ultra` | Laser, blade, pen, foil and print-then-cut files for the xTool M1 Ultra: Studio-ready SVGs on the right colour layers, welded outlines, a run sheet. |
| `design:sculta` | 3D modelling and 3D printing with [Sculta](https://github.com/wrong-nebula/sculta) (bundled as WASM, needs only Node.js 18+): STL/3MF, 4-view previews, print checks, house print defaults for a Bambu printer. |

Each skill folder carries its own scripts and a **House lessons** list that grows with real projects.

## Install

**Claude Code**
```
/plugin marketplace add roekels/design
/plugin install design@roekels-design
```

**claude.ai (Pro/Max):** Customize → Plugins → Add → Add marketplace → `roekels/design`, then install `design`.

**claude.ai (Team/Enterprise owner):** Admin settings → Plugins & skills → Add → Sync from GitHub → `roekels/design`.

## Tools the scripts use
Python 3 with `fonttools`, `skia-pathops`, `shapely`, `cairosvg`, `playwright` (Chromium) and `numpy`, depending on the skill. Sculta needs Node.js 18+. Each `SKILL.md` says what it needs.

## Licence
MIT (`LICENSE`), except `skills/sculta/` which is GPL-3.0-or-later because it bundles Sculta 0.4.6 by wrong-nebula ([source](https://github.com/wrong-nebula/sculta)) and adapts its guide, and the Relief SingleLine font in `skills/xtool-m1-ultra/fonts/` (SIL OFL 1.1).
