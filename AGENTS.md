# Design workspace: rules for Claude

This repository is Ruan's and Julia's design workspace: 2D designs (SVG, laser, vinyl)
and 3D prints. Collaboration happens in Claude chat sessions; the repo is where the work
lives between sessions. Read `SKILL.md` for how to navigate, then the discipline skill.

## Git: always commit and push
This is a working space, not a code base. **No approval is needed to commit or push.**
- Commit and push after every meaningful step: new project, a render the user will see,
  an export, an update to a project's `AGENTS.md`. Use `cli/design save -m "<project>: <what>"`.
- Work on the branch the session is on. Never rewrite history or force-push.
- If a push is rejected because the remote moved: `git pull --no-rebase` (merge), then push again.
- No pull requests unless asked.
- Commit messages: `<project>: <what changed>`, e.g. `xmas-tags: variation B refined, export`.

## Delivering to the user
The user receives files **in the chat**, not from GitHub. Every preview and every final
file is sent with the file-sending tool (SendUserFile, `display: render` for PNG/SVG
previews, `attach` for STL/3MF/machine SVGs). Then commit and push so the next session has it.

## Layout
```
SKILL.md, AGENTS.md          workspace skill and rules (this file)
cli/design                   workspace CLI (new, ls, render, check, export, save, doctor)
2D-Design/svg-designs/       illustrations, icons, logos, animated SVG     -> SKILL.md
2D-Design/laser-cutting/     xTool M1 Ultra laser: wood, acrylic, card     -> SKILL.md
2D-Design/vinyl-cutting/     xTool M1 Ultra blade: vinyl, HTV, stickers    -> SKILL.md
2D-Design/_shared/xtool/     machine reference, svgkit.py, single-line font (shared by laser + vinyl)
3D-Design/3D-Printing/       Bambu prints modelled in Sculta               -> SKILL.md
<discipline>/examples/       finished, high-quality projects to learn from
<discipline>/<project>/      one folder per project (below)
```

Every project has the same shape (`cli/design new <kind> <name>` creates it):
```
<project>/AGENTS.md          purpose, usage, measurements, goals, decisions, pitfalls, status
<project>/reference-files/   uploads, photos, guides, references
<project>/design-files/      working sources: .svg, .sculta, generator scripts
<project>/render-files/      previews for collaboration (what the user is shown)
<project>/export-files/      final files the user receives
```

## Working rules
- **Project memory is the project's `AGENTS.md`.** Read it first when resuming. Update it as
  you go: measurements, decisions (dated), pitfalls, status, delivered files. Bump `updated:`.
- **Uploads go to `reference-files/`** right away, with a one-line note in the project's
  `AGENTS.md` on what each file is.
- **Sources stay editable**: keep the generator (Python, .sculta) next to its SVG/STL in
  `design-files/`, so a change is a re-run, not a redraw.
- **Look before you send**: render, open the PNG, fix, render again. Never send a first render
  you have not looked at.
- **Exports are final only**: `export-files/` holds what the user can use as-is. Drafts and
  variations stay in `design-files/` and `render-files/`.
- **Examples**: when a project turns out well and the user is happy, copy it (sources, final
  render, AGENTS.md) into that discipline's `examples/` and say so.
- **Lessons**: a lesson that applies beyond one project goes into the discipline `SKILL.md`
  (house rules), not only into the project file.
- **Names**: project folders are lowercase-hyphen (`xmas-tags-2026`). Files say what they are:
  `tag-A-serif.svg`, `tag-B-render.png`, `tag-final-laser.svg`.
- **Privacy**: no personal data of others (addresses, phone numbers) in committed files
  beyond what the design itself shows.
- Julia writes in German: answer her in German; project files can stay in English.

## Tools
`cli/design doctor` shows what is installed; `--install` adds the Python packages
(fonttools, playwright, skia-pathops, shapely, cairosvg) and Sculta (`npm i -g sculta-3d`).
Rendering uses Playwright with the preinstalled Chromium.
