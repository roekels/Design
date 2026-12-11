# Static: illustrations, icons, drawn diagrams

## Plan before drawing

Write the plan as a short list before any coordinates:

1. **Canvas**: viewBox size and what fills it edge to edge.
2. **Objects, back to front**: 4 to 12 named things. Each becomes one `<g id="g-…">`.
3. **Palette**: 5 to 8 colours. A background family, a subject family, one accent. Muted, related colours look drawn; pure `#ff0000`-style primaries look like a default.
4. **Light**: one direction. It decides which side of every object is lighter and where shadows fall.

Then block in big shapes for every object, render, and only then add detail. Detail on top of wrong proportions is wasted.

## Techniques that carry most of the quality

- **Gradients are light and material.** A `linearGradient` across a wall is a lit room; three stops across a curtain are folds; a `radialGradient` with transparent centre and dark edge is a vignette. Define them in `<defs>` as `r-grad-*`.
- **Opacity is glass, haze and light.** A pale shape at `opacity=".3"` over the floor is a patch of sunlight. Keep these in `data-role="effect"` groups, late in the file.
- **Shadows are shapes**, a darker tone of what they fall on, not black. A flat ellipse under an object grounds it. Avoid `filter` blur unless the destination is a browser; office and many converters drop filters.
- **Outline weight is a style decision**: pick one stroke width family (for example 1.5 for objects, 1 for inner detail) and one outline colour that is a dark version of the fill, not black. Set `stroke-linejoin="round" stroke-linecap="round"`.
- **Curves from few points.** A convincing organic outline is 4 to 8 cubic segments (`C`) or quadratics (`Q`). If a path needs 40 points it is probably two objects.
- **Repeat with `<use>`**: define a wheel, window or leaf once in `<defs>` and place it with `<use href="#r-shape-wheel" x="…" y="…"/>`.
- **Clip instead of trimming**: draw the street bigger than the window and clip it with `clip-path="url(#r-clip-window)"`. Later animation can then move things behind the opening.
- **Local coordinates for complex objects**: wrap the object in `<g transform="translate(265 170)">` and draw around 0,0. Moving the whole object is then one number.

## Converting a photo or image the user gives you

Look at the image, write the same plan (objects, palette sampled from the image, light), and draw it as shapes. This is interpretation, not tracing: aim for the recognisable structure in 50 to 150 elements, not every pixel. Do not embed the photo.

## Icons

- 24x24 viewBox, 2-unit stroke, 1 to 2 units of padding, `fill="none" stroke="currentColor"` so the icon takes the text colour of wherever it lands.
- A set shares stroke width, corner radius and optical size. Render the set side by side at 24 px and 48 px to check.

## Portability (so the file also survives PowerPoint and Word)

- Style with attributes (`fill`, `stroke`, `opacity`, `font-size`), not `<style>` or `class`.
- Avoid `filter`, `mask`, `pattern`, `foreignObject`, `textPath`.
- Gradients, `clipPath`, `<use>` and group transforms are fine.

## Review the render

Open the PNG. Check: the subject reads in one second; nothing important touches the edge; highlights and shadows agree on the light direction; no accidental gaps where the background shows through; overlapping order is right. Render once at `--scale 0.5` for anything that will be shown small.
