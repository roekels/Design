# Text: typesetting and lettering

There are two ways to put words in an SVG. Choose per piece of text.

| | `<text>` | Glyph outlines (`<path>`) |
|---|---|---|
| Stays selectable, searchable, editable as words | yes | no (keep the words in `data-text`) |
| Looks identical on every device | only if the font is installed there | yes |
| Per-letter styling or animation | awkward | natural, one path per letter |
| Good for | subtitles, labels, body copy | titles, logos, display lettering, print, PowerPoint |

## `<text>`

```xml
<g id="g-caption" data-role="object">
  <text x="256" y="262" text-anchor="middle" font-family="'DM Sans', 'Helvetica Neue', Arial, sans-serif"
        font-size="18" font-weight="700" fill="#fff">Hello from the harbour</text>
</g>
```

- **Always end the font stack with a generic family** (`sans-serif`, `serif`, `monospace`). The viewer's machine may have none of the named fonts, and the fallback changes the width.
- **SVG text does not wrap.** Break lines yourself with one `<text>` per line, or `<tspan x="…" dy="1.2em">`. Keep lines short enough to fit with the widest plausible fallback font: leave 10% slack.
- `y` is the **baseline**, not the top. `text-anchor="middle"` centres on `x`.
- **Legibility over a picture**: give subtitles an outline that sits behind the fill: `stroke="#123" stroke-width="3" paint-order="stroke" stroke-linejoin="round"`.
- `render.py` reports any text whose box leaves the canvas. It measures with the fonts on the rendering machine, so slack still matters.
- Any language works in `<text>`, including right-to-left and complex scripts; the browser shapes it.

## Outlines

```
python scripts/text_to_path.py --list sans            # what is installed
python scripts/text_to_path.py "Grüß Gott" --font "DM Sans" --weight Bold --size 64 -o title.svg
python scripts/text_to_path.py "Line 1\nLine 2" --font Anton --size 40 --x 256 --y 120 --anchor middle --fragment
```

`--fragment` prints just the `<g>` to paste into a scene; `--x/--y` are the baseline of the first line in scene coordinates. Each letter is `<path data-char="G" data-index="0" …>`, so a letter can be recoloured or animated on its own (see the stagger pattern in `animation.md`).

Limits: no kerning, ligatures or complex shaping. That is fine for display text in Latin, Greek, Cyrillic and CJK; tighten with `--tracking -0.02` if a bold title looks loose. For Arabic, Indic scripts or paragraphs, keep `<text>`. If a named font is not installed the script says which font it substituted; tell the user rather than silently using a different face.

## Choosing type

Pick the face for the job, not the default: a geometric sans for clean UI-like labels, a serif italic for something literary, a heavy condensed face for posters. One family, two weights, is almost always enough. Set titles tight and large, captions small with generous letter spacing.
