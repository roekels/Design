# Design skills: rules for Claude

This repository holds skills only: `skills/` is the `design` plugin, the repo root is its
marketplace (`roekels-design`). No design projects or files are stored here.

## Editing a skill
- Each skill is self-contained in `skills/<name>/`: `SKILL.md`, `scripts/`, `references/`, assets.
  Nothing in `skills/` may point outside its own folder.
- Bump `version` in `skills/.claude-plugin/plugin.json` on every change (patch for wording and
  lessons, minor for new scripts or sections) so installs pick it up.
- Check: `claude plugin validate .` must pass.
- Lessons that apply beyond one project go into the skill's **House lessons**, dated, one line each.

## Public repo
- No personal data: no names, addresses, emails, private paths, hostnames, keys or tokens.
- Only add third-party files whose licence allows redistribution, and keep their licence file
  next to them. `skills/sculta/` is GPL-3.0; the rest is MIT (see `LICENSE`).
- Changes go through a pull request.
