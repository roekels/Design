---
name: svg-studio
description: Write SVG as clean, editable code and check it by rendering before handing it over. Use for any SVG deliverable - illustrations, icons, logos, diagrams drawn as artwork, lettering and outlined text, animated SVGs (CSS keyframes or SMIL), animated scenes with subtitles, SVGs that carry their own sound (CodeAudio), and exports of an SVG to PNG, PDF, GIF, MP4 or transparent video overlays. Also use when asked to vectorize or redraw a picture as SVG, to animate or edit an existing SVG, or to make an SVG work in a specific place (website, README, PowerPoint, video editor, print). Not for laser or cutter files (use xtool-m1-ultra) and not for data charts (use dataviz).
---

# SVG Studio

## In the Design workspace (roekels/Design)
Only when the session has the Design repo checked out (it has `cli/design` and a root
`AGENTS.md`). In any other chat skip this section and use the scripts in this skill directly,
handing files over in the chat.
- Projects live in `2D-Design/svg-designs/<project>/` (`cli/design new svg <name>`): sources in
  `design-files/`, renders in `render-files/`, finals in `export-files/`, uploads in
  `reference-files/`. Keep the project's `AGENTS.md` current. Repo rules: root `AGENTS.md`.
- Scripts below are in `skills/svg-studio/scripts/`. Shortcuts: `cli/design check file.svg --dest D`
  and `cli/design render file.svg [--strip]` (writes into the project's `render-files/`).
- Finished projects the user liked go into `2D-Design/svg-designs/examples/`.
- Lessons from real projects go into **House lessons** at the end of this file.

An SVG is a program that draws. Written well, every object, motion, subtitle and sound in it can be found by name and changed with a one-line edit. Written badly, it is a pile of anonymous paths nobody can touch. This skill is the house style for writing it well, plus scripts that let you see and hear the result, because SVG mistakes (a wrong pivot, text running off the canvas, a layer hidden behind another) are invisible in the code and obvious in a render.

The conventions follow Qwen-SVG (Alibaba, Dec 2026), which showed that one code document can hold picture, motion, text and audio when each element has an explicit, named role.

## The loop

1. **Decide the mode and the destination** (tables below). The destination limits what you may use, so settle it before writing.
2. **Plan in words first**: list the objects back to front, the palette, where the light comes from; for animation, the timeline in seconds.
3. **Write the SVG** following the contract below. Read the reference file for the mode.
4. **Validate**: `python scripts/validate.py file.svg --dest <destination>`
5. **Render and look**: `python scripts/render.py file.svg -o check.png` (static) or `--strip check.png` (animation), then open the PNG with the Read tool and actually inspect it.
6. **Fix and repeat** until the render matches the plan. Expect two or three rounds; the first render is rarely right.
7. **Deliver** in the form the destination needs (see `references/destinations.md`).

Do not skip step 5. You cannot judge proportions, overlap or motion from coordinates alone.

## Modes

| Mode | What it is | Read |
|---|---|---|
| Static | Illustration, icon, logo, drawn diagram | `references/static.md` |
| Text | Typeset `<text>`, or lettering as glyph outlines | `references/text.md` |
| Animated | Objects that move, change or appear over time | `references/animation.md` |
| Audio | A scene or a waveform poster that plays sound | `references/audio.md` |

Modes stack: an animated scene with subtitles and a voice uses all four. Read each file you need, not all of them by default.

## Destinations

| Destination | What works | Deliver |
|---|---|---|
| `browser` (opened directly, or inline in a page or artifact) | Everything | the `.svg`, or a page with it inline |
| `img` (`<img>`, CSS background, README, CMS upload) | CSS and SMIL animation; no script, so no sound; no external files or web fonts | the `.svg` |
| `office` (PowerPoint, Word, Keynote) | Static shapes with plain attributes only | the `.svg`, plus a PNG fallback |
| `video` (CapCut, Premiere, social) | Anything; it is rendered to frames | `.mp4`, or `.mov`/`.webm`/PNG sequence with alpha for overlays |
| `print` | Static | `.pdf` from `render.py --pdf`, or PNG at high `--scale` |

If the request does not say where the SVG will live, assume `browser` for animated or sounding work and write static work so that it also passes `office` (attributes, no `<style>`), since static pictures get pasted everywhere.

## The contract

These rules apply in every mode. Each one exists so a later edit is easy.

- **Root**: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 W H" width="W" height="H">`. Pick round numbers (512x288 for 16:9, 512x512 square, 24x24 icons) and design in those units.
- **One object, one named group**: `<g id="g-teacup" data-role="object">`. Parts of an object are nested groups (`g-teacup-handle`, `data-role="part"`). Lighting, vignettes and overlays are `data-role="effect"`. Nothing but groups, `<defs>`, `<style>` and `<metadata>` sits directly under the root.
- **Document order is depth**: write background first, foreground last. If something is hidden, it is in the wrong place in the file.
- **Reusable paint lives in `<defs>`** with ids prefixed `r-` (`r-grad-wall`, `r-clip-window`), so resources never collide with objects.
- **Numbers are short**: integers where possible, at most one or two decimals. Long decimals come from tools, not from intent, and make the file unreadable.
- **Shapes say what they are**: use `<circle>`, `<rect>`, `<ellipse>` when the thing is one; `<path>` for everything else. Close filled paths with `Z`.
- **Motion is a class on a wrapper group**, never mixed into the group that positions the object. Keyframes are named for what they do: `kf_cup_lift`.
- **No raster, no external files**: no `<image>`, no linked fonts or stylesheets. The file must work alone.
- **Text that should stay text stays `<text>`** with a font stack ending in a generic family. Lettering that must look identical everywhere becomes outlines.

Minimal shape of a file:

```xml
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 288" width="512" height="288">
  <defs>
    <linearGradient id="r-grad-sky" x1="0" x2="0" y1="0" y2="1">
      <stop stop-color="#1d2b4f"/><stop offset="1" stop-color="#f2a65a"/>
    </linearGradient>
  </defs>
  <g id="g-sky" data-role="object"><path d="M0 0H512V288H0Z" fill="url(#r-grad-sky)"/></g>
  <g id="g-hill" data-role="object"><path d="M0 230Q256 170 512 240V288H0Z" fill="#23344a"/></g>
</svg>
```

`assets/example-scene.svg` is a complete worked example (static scene, motion, subtitle, sound) that follows every rule here.

## Scripts

All in `scripts/`. Run with `python`. They need Chrome or Chromium with the `playwright` Python package for rendering, `ffmpeg` for video and for reading non-WAV audio, `numpy` for audio, and `fontTools` for outlines. Each script says plainly what is missing if a dependency is absent; do the parts that still work and tell the user what was skipped.

| Script | Use |
|---|---|
| `validate.py file.svg --dest D` | Contract and destination check. Errors must be fixed; read the warnings. |
| `render.py file.svg -o out.png [--at S]` | One frame, as a browser shows it. Also prints timeline length and flags text outside the canvas. |
| `render.py file.svg --strip out.png [--frames 6]` | Time-labelled contact sheet of an animation. Use `--times 0,0.8,1.5` to inspect specific moments. |
| `render.py file.svg --video out.mp4` | Video with the embedded sound. `.mov`/`.webm` with `--transparent` keep alpha; a folder name gives a PNG sequence; `.gif` works too. |
| `render.py file.svg --pdf out.pdf` | Vector PDF with fonts embedded. |
| `text_to_path.py "Text" --font F --size N` | Glyph outlines, one path per character. `--list` shows installed fonts. |
| `codeaudio.py encode in.wav -o audio.xml` | Sound to code. See `references/audio.md`. |
| `codeaudio.py attach scene.svg audio.xml -o out.svg` | Embed sound and the player into a scene. |
| `codeaudio.py poster audio.xml -o out.svg` | Standalone playable waveform. |
| `codeaudio.py decode / check / envelope` | Back to WAV, strict format check, loudness per frame for lip-sync. |

## What to look for in the render

- Is every planned object visible, and is anything covering something it should not?
- Do proportions read correctly at a glance, and at thumbnail size?
- Is the light consistent (highlights and shadows on the same sides)?
- Does text fit, with margin, and is it legible against what is behind it?
- For animation: at each labelled frame, is each object where the timeline says? Do rotations pivot where they should? Does the last frame hold or loop cleanly?

When something is off, change the smallest thing that fixes it. Because objects and motions are named, that is usually one attribute.

## Handing off

- Laser, blade, foil or anything for the xTool: use the `xtool-m1-ultra` skill. It owns cut and engrave layers and 1:1 scale.
- Charts from data: use the dataviz skill.
- Known characters, logos and existing artworks: do not redraw them; offer an original design.

## House lessons
Dated, one line each. Add as projects teach them.
