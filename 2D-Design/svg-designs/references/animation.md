# Animated SVG

Animation here means: the static scene is already good, and named groups now change over time. Get the still right first (render it), then add motion.

## 1. Write the timeline before the keyframes

Decide the total length `T` and list what happens when, in seconds:

```
T = 6.4 s
0.0-6.4  beam sweeps right and back        (continuous)
0.0-6.4  boat drifts 44 px, bobs every 1.6 s
1.0-2.2  foghorn: rings + caption on, lamp bright
3.4-4.6  foghorn again
5.2-6.1  buoy rocks, bell caption
```

Keyframe percentages are `seconds / T * 100`. Put the timeline as a comment at the top of the file so the next edit starts from it. If the scene has sound, `T` is the audio length (see `audio.md`).

## 2. Structure: placement outside, motion inside

```xml
<g id="g-boat" data-role="object">
  <g transform="translate(286 238)">        <!-- where it is: an attribute, never animated -->
    <g class="boat-drift joint">            <!-- motion 1 -->
      <g class="boat-bob joint">            <!-- motion 2, composes with 1 -->
        …shapes drawn around 0,0…
      </g>
    </g>
  </g>
</g>
```

- The placement group puts the object's **pivot** at its local origin. Draw the shapes around 0,0.
- Each independent motion gets its own wrapper group and its own class. Two motions on one element overwrite each other; two nested groups add up.
- Give every animated group the helper class
  `.joint{transform-origin:0px 0px;transform-box:view-box}`
  so rotation and scale turn around that local origin in every browser. This is why the pivot goes at 0,0: a lamp beam is placed at the lamp, a buoy at its waterline, an arm at the shoulder.
- To pivot around an element's own centre instead, use `transform-box:fill-box;transform-origin:center`.

## 3. Keyframes

```css
.boat-bob{animation:kf_boat_bob 1.6s ease-in-out 4 both}
@keyframes kf_boat_bob{0%,100%{transform:translate(0px,0px) rotate(-2.5deg)}50%{transform:translate(0px,-3px) rotate(2.5deg)}}
```

- Name keyframes `kf_<object>_<action>`. One class per motion, named for the motion.
- Always write units inside CSS transforms (`px`, `deg`); unitless values are invalid there.
- Keep the same transform functions in the same order in every keyframe of one animation, or the browser cannot interpolate between them.
- `both` holds the first keyframe before the start and the last one after the end. Use it everywhere so the first and last frames are defined.
- **One-shot scenes** (anything with sound, or a story): every animation's total run equals `T`. A cycle shorter than `T` repeats a whole number of times: `1.6s … 4` for T = 6.4. With a negative delay to offset the phase, subtract it: `1.6s -0.8s 4.5`. `render.py` warns when the animation end and the audio length disagree.
- **Loops** (decorations, icons, README art): `infinite`, and make the last keyframe equal the first so the loop has no jump. For drifting patterns (waves, clouds), translate by exactly one pattern period.
- **Stepped changes** (blinks, mouth shapes, captions, anything that appears): draw every state, stack them, and switch `opacity` with `steps(1,end)`. Set `opacity="0"` as an attribute on states that start hidden.

```css
.caption-horn{animation:kf_horn_on 6.4s steps(1,end) 1 both}
@keyframes kf_horn_on{0%{opacity:0}15.625%{opacity:1}34.375%{opacity:0}53.125%{opacity:1}71.875%,100%{opacity:0}}
```

- **Holds**: list two percentages for one state (`9%,14%{…}`) to keep a pose, then move to the next. Motion authored as poses on a coarse grid (15 per second is plenty) with short moves between reads as deliberate animation; smooth interpolation of everything reads as floaty.
- **Easing**: `linear` for constant drift and for stepped poses, `ease-in-out` for swings and bobs, `cubic-bezier(.2,.8,.2,1)` for things that arrive and settle.
- **Stagger** (letters, list items): same animation, increasing `animation-delay` per element, set inline: `style="animation-delay:.12s"`.

## 4. Shape changes

| Need | Use | Works in |
|---|---|---|
| A few distinct states (mouths, eyes, hand poses) | Stacked shapes + opacity steps | everywhere |
| Smooth morph, video is the output | CSS `d:path('…')` in keyframes | Chrome, Firefox; not Safari |
| Smooth morph, must run in Safari | SMIL `<animate attributeName="d" values="…;…" dur="…"/>` | everywhere |

For any morph, every path version needs the same commands in the same order with the same number of points. Write the rest shape, copy it, and only move coordinates.

## 5. CSS or SMIL

Use CSS keyframes by default: readable, named, easy to retime. Use SMIL (`<animate>`, `<animateTransform>`, `<animateMotion>`) when CSS cannot do it: morphing in Safari, motion along a path (`<animateMotion><mpath href="#r-path-route"/></animateMotion>`), or drawing a line on (`stroke-dashoffset` works in both). Both run inside `<img>`; neither needs script. Do not animate with JavaScript.

Line drawing: set `pathLength="1"` on the path, `stroke-dasharray="1"`, and animate `stroke-dashoffset` from 1 to 0.

## 6. Check it

```
python scripts/render.py scene.svg --strip check.png --frames 6
python scripts/render.py scene.svg --strip check.png --times 0,1.6,3.2,4,5.4,6.4
```

Open the strip. Each tile is labelled with its time. Compare tile by tile against the timeline: is each object where it should be, do rotations pivot at the joint, do captions appear in the right tiles, does the last tile hold the intended end pose (or match the first, for loops)? Pick `--times` in the middle of each event, not on its boundary.

Common faults and their causes:

- Object flies off or rotates around the canvas corner: the pivot is not at the local origin, or `.joint` is missing.
- Nothing moves: class name typo, or the keyframe name does not match (validate.py reports undefined and unused keyframes).
- A jump at the loop point: first and last keyframes differ, or the drift is not one full pattern period.
- A hidden state flashes at the start: it lacks `opacity="0"` as an attribute, or the animation lacks `both`.

## 7. Accessibility

For decorative loops on web pages add:

```css
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
```

and make sure the unanimated state is a complete picture.

`assets/example-scene.svg` shows all of the above in one file.
