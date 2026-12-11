# Design workspace: rules for Claude

This repository is Ruan's and Julia's design workspace: 2D designs (SVG, laser, vinyl)
and 3D prints. Collaboration happens in Claude chat sessions; the repo is where the work
lives between sessions. Read `SKILL.md` for how to navigate, then load the skill for the job from `skills/`.

## Git: always commit and push
This is a working space, not a code base. **No approval is needed to commit or push.**
- **`main` is the trunk**: every commit ends up on `main`. If the session runs on another
  branch (cloud sessions get a `claude/...` branch), push that branch and `main`.
  `cli/design save -m "<project>: <what>"` does it all: add, commit, merge `origin/main`, push both.
- Commit and push after every meaningful step: new project, a render the user will see,
  an export, an update to a project's `AGENTS.md` or a skill's House lessons.
- Never rewrite history or force-push. If the merge with `origin/main` conflicts, resolve it
  (keep both sides' project files), commit, save again.
- No pull requests unless asked.
- Commit messages: `<project>: <what changed>`, e.g. `xmas-tags: variation B refined, export`.

## Delivering to the user
The user receives files **in the chat**, not from GitHub. Every preview and every final
file is sent with the file-sending tool (SendUserFile, `display: render` for PNG/SVG
previews, `attach` for STL/3MF/machine SVGs). Then commit and push so the next session has it.

## Layout
```
SKILL.md, AGENTS.md          workspace skill and rules (this file); CLAUDE.md loads both
cli/design                   workspace CLI (new, ls, render, check, export, save, doctor)
skills/svg-studio/           SVG craft: contract, references, render/validate/audio scripts
skills/xtool-m1-ultra/       laser, blade, pen, foil on the xTool: layers, svgkit.py, fonts
skills/sculta/               3D modelling and printing: house print rules + Sculta engine guide
.claude-plugin/              marketplace roekels-design: skills/ is the `design` plugin
.claude/skills/              link to the workspace skill (root SKILL.md) only
2D-Design/svg-designs/       SVG projects            (skill: svg-studio)
2D-Design/laser-cutting/     laser projects          (skill: xtool-m1-ultra)
2D-Design/vinyl-cutting/     blade/vinyl projects    (skill: xtool-m1-ultra)
3D-Design/3D-Printing/       3D print projects       (skill: sculta)
<discipline>/SKILL.md        short guide: what goes here and which skill to load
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
- **Lessons**: a lesson that applies beyond one project goes into House lessons in the
  skill's `skills/<name>/SKILL.md`, not only into the project file.
- **Skills are edited here**: this repo is the source of truth for svg-studio, xtool-m1-ultra
  and sculta. Improve them in `skills/`, commit and push like any other change.
- **Names**: project folders are lowercase-hyphen (`xmas-tags-2026`). Files say what they are:
  `tag-A-serif.svg`, `tag-B-render.png`, `tag-final-laser.svg`.
- **Privacy**: no personal data of others (addresses, phone numbers) in committed files
  beyond what the design itself shows.
- Julia writes in German: answer her in German; project files can stay in English.

## The skills are also a plugin
`skills/` is the **`design` plugin** (`skills/.claude-plugin/plugin.json`), listed in the repo's
marketplace (`.claude-plugin/marketplace.json`, name `roekels-design`). Installed, it gives every
chat and session `design:svg-studio`, `design:xtool-m1-ultra` and `design:sculta`.
- When you change a skill, **bump `version` in `skills/.claude-plugin/plugin.json`** (patch for
  wording and lessons, minor for new scripts or sections) so installs pick up the update.
- Keep the plugin self-contained: nothing in `skills/` may point outside it except the
  "In the Design workspace" sections, which only apply when this repo is checked out.
- Check after edits: `claude plugin validate .` (must pass).
- The plugin is installed on the claude.ai account (2026-12-11), so the skills load as
  `design:*` everywhere. Don't add copies or links of them in `.claude/skills/`.

## Tools
`cli/design doctor` shows what is installed; `--install` adds the Python packages
(fonttools, playwright, skia-pathops, shapely, cairosvg). Sculta is bundled in `skills/sculta/vendor/` and only needs Node.
Rendering uses Playwright with the preinstalled Chromium.
