---
name: design-workspace
description: Navigate and work in the Design repo, Ruan's and Julia's workspace for SVG designs, laser and vinyl cutting on the xTool M1 Ultra, and 3D printing. Use for any design, cutting or printing request: find or create the project, load the right skill from skills/, keep the project's AGENTS.md current, deliver files in chat and push.
---

# Design workspace

One request = one project folder. Find it or create it, route to the right discipline,
work in its folders, deliver in chat, push.

## 1. Route the request

| The user wants | Kind | Projects in | Load skill |
|---|---|---|---|
| Illustration, icon, logo, poster art, animated SVG, PNG/PDF/video from SVG | `svg` | `2D-Design/svg-designs/` | `design:svg-studio` |
| Something the **laser** engraves or cuts: wood, MDF, acrylic, leather, card; tags, signs, ornaments, boxes, cards | `laser` | `2D-Design/laser-cutting/` | `design:xtool-m1-ultra` |
| Something the **blade** cuts: vinyl, HTV/T-shirt transfer, stickers, paper and card, pen and foil work | `vinyl` | `2D-Design/vinyl-cutting/` | `design:xtool-m1-ultra` |
| A 3D printed object or any 3D model: holder, part, ornament, scale model | `3d` | `3D-Design/3D-Printing/` | `design:sculta` |

The skills live in `skills/<name>/SKILL.md` and reach every chat and session through the
`design` plugin, as `design:svg-studio`, `design:xtool-m1-ultra` and `design:sculta`. If the
plugin is missing in a session, read `skills/<name>/SKILL.md` directly.

Paper cards sit on either side: blade cut → `vinyl`, laser cut or engraved → `laser`.
A job with both (foil + laser) lives where the final cut happens. Charts from data are
not design projects (dataviz skill).

## 2. Find or start the project
```bash
cli/design ls                        # every project, kind, status, last update
cli/design new laser xmas-tags-2026 --purpose "wooden gift tags, 3 mm MDF, family names"
```
- Resuming: read the project's `AGENTS.md` first, then look at its latest render.
- Before starting fresh, look in the discipline's `examples/` for a project to build from.

## 3. The loop (every discipline)
1. **Brief**: ask only what is missing, one round. Write purpose, usage, measurements and
   goals into the project's `AGENTS.md`. Put uploads in `reference-files/`.
2. **Draft** in `design-files/` (2–3 variations on the first draft for 2D work).
3. **Render** to `render-files/`, look at it yourself, fix, render again.
   `cli/design render <file>` picks the right renderer and writes to `render-files/`.
4. **Check**: `cli/design check <file>` (svg contract, xTool layers, or STL printability).
5. **Show** the render in chat, collect feedback, log decisions in `AGENTS.md`, repeat.
6. **Export**: final files to `export-files/` (`cli/design export <file>`), send them in chat
   with the run sheet or print notes, set `status: delivered`.
7. **Save**: `cli/design save -m "<project>: <what>"` after each step that matters. No
   approval needed (see `AGENTS.md`).

## 4. CLI
| Command | Does |
|---|---|
| `design new <kind> <name> [--purpose ...]` | project folder with the 4 subfolders and `AGENTS.md` |
| `design ls [kind]` | projects with status, last update, number of exports |
| `design path <name>` | the project's folder |
| `design render <file> [-o out] [--strip] [--stl]` | `.svg` → PNG (svg-studio renderer, or svgkit preview for laser/vinyl); `.sculta` → 4-view PNG (+ STL with `--stl`) |
| `design check <file> [--dest D] [--mode M]` | `.svg` → svg-studio validator (`--dest browser/img/office/video/print`) or xTool validator (`--mode laser/blade/pen/foil/inkjet`); `.stl` → printcheck |
| `design export <file>... [--to name]` | copy into the project's `export-files/` |
| `design save [-m msg]` | git add, commit, merge origin/main, push the branch and `main` |
| `design doctor [--install]` | tool check, install what is missing |

`cli/design` runs from anywhere in the repo (`python3 cli/design ...` if not executable).

## 5. Where knowledge lives
- **Project facts** (sizes, names, choices, what failed): the project's `AGENTS.md`.
- **House rules and lessons for a craft** (fits, fonts, settings that worked): House lessons
  in that skill's `skills/<name>/SKILL.md`.
- **Workspace rules** (git, delivery, layout): `AGENTS.md`.
- **Good past work to build from**: the discipline's `examples/`.
