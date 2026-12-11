# Destinations

Run `validate.py --dest <name>` for the target. What follows is how to deliver for each.

## browser: opened directly, or inline in a web page or artifact

Everything works: CSS, SMIL, the audio player script.

- **As a file**: send the `.svg`. It opens in any browser by double-click.
- **Inside an HTML page or a published artifact**: paste the whole `<svg>…</svg>` inline into the page body. The player script finds its own `<svg>`, so several sounding SVGs can share a page. Do not reference it with `<img src>` if it has sound (see below).
- Browsers block sound until the user interacts. The player starts the picture silently, shows a small "click for sound" hint, and restarts with sound on click. Tell the user to click.
- CSS `d: path()` morphing does not work in Safari. If Safari matters, use opacity swaps or SMIL `<animate attributeName="d">`.

## img: `<img>`, CSS background, GitHub README, CMS or chat upload

The SVG runs in a locked-down mode: CSS and SMIL animations play, but scripts never run, external files never load, and web fonts are unavailable.

- No sound. If sound matters, deliver an MP4 next to the SVG, or link to the SVG file itself.
- Use system-safe font stacks or outlines.
- Looping animations suit this destination (`animation-iteration-count: infinite`), since there is no way to replay.
- `@media (prefers-color-scheme: dark)` inside the SVG's `<style>` still applies, so the picture can follow the viewer's light or dark system theme.

## office: PowerPoint, Word, Keynote

Office converts the SVG into its own shapes. It understands geometry and attributes, and little else.

- Static only. Attributes, not `<style>`/`class`. No filters, masks, patterns, `foreignObject`.
- Outline display text with `text_to_path.py`, or expect the font to be swapped.
- Always send a PNG as well (`render.py file.svg -o file.png --scale 3`) in case the import looks wrong.
- For motion on a slide, export a GIF or MP4 with `render.py --video`.
- For UNFCU-branded slides and documents, the UNFCU branding skill owns colours and templates; use this skill only for the artwork.

## video: CapCut, Premiere, social posts

```
python scripts/render.py scene.svg --video scene.mp4 --fps 30            # finished clip, with the embedded sound
python scripts/render.py overlay.svg --video overlay.mov --transparent   # ProRes 4444 with alpha, for editors
python scripts/render.py overlay.svg --video overlay.webm --transparent  # VP9 with alpha, for web
python scripts/render.py overlay.svg --video frames/ --transparent       # PNG sequence, works everywhere
```

- For overlays, leave the SVG background empty (no backdrop rectangle) and export with `--transparent`.
- Match the editor's frame size with the viewBox aspect ratio and `--scale` (a 512x288 viewBox at `--scale 3.75` is 1920x1080).
- Check which alpha format the user's editor imports before promising one; a PNG sequence is the safe fallback.
- Everything is allowed in the source SVG, including `d: path()`, because Chrome does the rendering.

## print

```
python scripts/render.py poster.svg --pdf poster.pdf      # vector, fonts embedded
python scripts/render.py poster.svg -o poster.png --scale 6
```

- The PDF page equals the viewBox in CSS pixels (96 per inch). For a physical size, set the viewBox in those units (A4 is 794x1123) or tell the user to scale on print.
- Colours are RGB. If a print shop needs CMYK or bleed, say that this is beyond what the skill produces.

## Laser and cutting

Not this skill. Use the xTool skill, which sets cut and engrave layers, welds overlaps and keeps 1:1 scale.
