# Design

Ruan's and Julia's design workspace for Claude: SVG designs, laser and vinyl cutting
on the xTool M1 Ultra, and 3D printing. Work happens in Claude chat sessions; files are
delivered in chat and everything is pushed here between sessions.

- `SKILL.md`: how to navigate the workspace and route a request
- `AGENTS.md`: rules for Claude (git, delivery, layout, project memory)
- `cli/design`: workspace CLI (`new`, `ls`, `render`, `check`, `export`, `save`, `doctor`)
- `skills/`: svg-studio, xtool-m1-ultra (laser, blade, pen, foil) and sculta (3D modelling and printing)
- `2D-Design/` and `3D-Design/`: project folders per discipline, plus `examples/`

## Install the skills as a plugin
`skills/` is the `design` plugin, and this repo is its marketplace (`roekels-design`).

- **Claude app / claude.ai (organization):** Organization settings → Plugins → Add →
  Sync from GitHub → `roekels/Design`, then set the `design` plugin to "Installed by default".
- **Claude Code CLI:**
  ```
  /plugin marketplace add roekels/Design
  /plugin install design@roekels-design
  ```
