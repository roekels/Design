---
name: 3d-printing
description: 3D print projects in the Design workspace - parts, holders, brackets, enclosures, ornaments, scale models for the Bambu printer, modelled in Sculta. House defaults, print rules and Sculta lessons; delivers STL, a 4-view preview and print notes.
---

# 3D printing (Bambu, modelled in Sculta)

Language reference for Sculta: `references/sculta.md` (or `sculta spec`, `sculta spec --topic <t>`).
This file holds the house defaults and lessons; they win over the generic Sculta guide.

## In this workspace
- Projects: `3D-Design/3D-Printing/<project>/` (`cli/design new 3d <name>`).
- Model source `design-files/<part>.sculta` (or a Python generator that writes it). Keep it:
  every change is a re-run.
- `cli/design render design-files/part.sculta --stl` runs strict eval + critique, writes
  the 4-view PNG to `render-files/` and the STL next to it. Look at the PNG.
- `cli/design check part.stl` runs printcheck (bed fit, overhang by height, volume, PLA weight).
- Final STL (or 3MF) goes to `export-files/` and is sent in chat with the preview and print notes.
- Measurements the user gives (what it must hold, fit sizes) go into the project's
  `AGENTS.md` table with their source; fits that worked or failed go into House lessons below.


## 1. Purpose decides the work
- Default purpose is a 3D PRINT on a Bambu printer: 0.4 mm nozzle, 0.2 mm layers, PLA, 256 mm bed (keep parts under 250 mm).
- Do not ask about purpose. Ask one short round only if something essential is missing: what it must hold or fit, or the overall size.
- Otherwise state the assumptions in one line and build.
- For a print only printability matters: no materials, colours, textures, UVs, GLB, STEP, blueprint or beauty renders unless asked.
- Deliver one STL (mm), Sculta's plain 4-view preview PNG and 3-5 lines of print notes. Keep the .sculta source; send it only if asked.
- A visual model (textured GLB, beauty shots) is a separate job, only on explicit request.

## 2. Print rules (0.4 mm nozzle)
- Start with units("mm"). Flat face on the bed at z=0 and a 0.6 mm chamfer on the bottom edge: bevel(bottom_rim, 0.6).
- No supports by design: overhangs <= 45 deg, chamfers (not fillets) under ledges, bridges under 10 mm, holes vertical where possible.
- Walls in multiples of 0.4: minimum 1.2, normally 1.6-3.2. Raised or engraved detail: >= 0.8 wide and 0.4-0.6 deep or high.
- Text: bold sans, cap height >= 4 mm, engraved 0.6 deep on an upward face.
- Fits: +0.2 mm per side snug, +0.4 loose. A pen or tool holder bore is the item's diameter + 2-3 mm.
- Thin free-standing struts break: model them as relief (>= 1 mm recess) unless asked. Leave bodies solid; infill is the slicer's job.
- A surface look (concrete, stone) comes from the slicer (fuzzy skin) and the filament, not from geometry. Say so in the notes.
- Scale model: state prototype size and scale, keep true proportions, exaggerate only details that would fall below 0.8 mm.

## 3. Sculta lessons (npm WASM build 0.4.x)
- Try an unfamiliar op in a 5-line trial script first (milliseconds). A detailed full model can take 15 s per eval.
- One eval gives one --out plus --render. Every extra format is a full re-run, so export only what is delivered.
- Use --render p.png --size 1024 and look at the PNG. --critique prints nothing when clean. `sculta inspect FILE` does not exist here.
- Long point lists: write a small Python generator that emits the .sculta file.
- revolve always fills the profile in to the axis (segs max 128). A profile off the axis still gives a solid, not a ring.
  Hollow parts: revolve the outer profile from the axis, then cut(revolve(inner)) with the inner cutter overshooting by 1 mm.
  Check a through bore with the genus in the eval output (g=1 per hole) and by looking at the top view of the render.
- pattern_radial(n, r=R) moves a centred part out to radius R and copies it round Z. With r=0 it copies a part already at its radius.
- Radial cutter: extrude2d([(-height, tangential), ...], -d, d) | rot(0,90,0) | pattern_radial(n, r=R) | move(0,0,z).
- text3d is a dot-matrix font lying flat in XY: unusable for small print text. Use real font outlines instead:
  fontTools glyph contours (flattened) -> extrude2d(outer, z0, z1, holes=[[...]]), one prism per contour with its holes.
- Engrave one cut() per glyph. Cutting a union of glyphs, or engraving into a big face that is joined later, fails --strict.
- Reliable label: engrave a small raised plate (box) first, keep pocket floors above the surface it joins, then add() the plate.
- Never leave coplanar faces between parts: overlap joins by >= 0.5 mm and let cutters overshoot by 1 mm.
- A strict error names the first line of a multi-line pipe. Isolate it by building the sub-parts in a trial script.
- features() wall_min also counts small proud details. Check real walls and bores with section(part, z).

## 4. Before delivering
- Run `cli/design check part.stl` (runs `scripts/printcheck.py`): size against the bed, overhang area by height, volume, PLA weight.
- Strict passed (WT=ok NM=0), preview looked at, and the notes say what was not verified (for example: not sliced).

## House lessons
Dated, one line each. Add as prints teach them (fits that worked, settings, failures).
