#!/usr/bin/env python3
"""Turn text into SVG glyph outlines, one <path> per character, so lettering no longer
depends on installed fonts and each letter can be styled, moved or animated.

  text_to_path.py "Hello" --font "DM Sans" --size 64 -o hello.svg       complete SVG
  text_to_path.py "Zeile 1\\nZeile 2" --font path/to/font.ttf --fragment   just the <g>, to paste into a scene
  text_to_path.py --list [filter]                                         installed font families

Options: --x --y (baseline of the first line), --anchor start|middle|end, --tracking (extra space,
in font-size units, e.g. 0.05), --line-height 1.2, --fill, --weight (name fragment such as Bold).
Limits: no kerning, ligatures or complex shaping, so use it for Latin/Greek/Cyrillic/CJK display text;
for Arabic, Indic scripts or long body text keep <text>. Needs fontTools; font lookup by name needs fc-match.
"""
import argparse, os, re, shutil, subprocess, sys


def find_font(name, weight=None):
    if os.path.exists(name):
        return name, 0
    if not shutil.which("fc-match"):
        sys.exit("error: give --font as a file path (fc-match is not available to look up names)")
    pattern = name + (f":style={weight}" if weight else "")
    out = subprocess.run(["fc-match", "-f", "%{file}|%{index}|%{family}", pattern], capture_output=True, text=True).stdout
    path, index, family = (out.split("|") + ["", "", ""])[:3]
    if not path:
        sys.exit(f"error: no font found for {name!r}")
    if name.lower() not in family.lower():
        print(f"warning: {name!r} is not installed; fontconfig substituted {family!r}", file=sys.stderr)
    return path, int(index or 0)


def num(v):
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("text", nargs="?")
    ap.add_argument("--list", nargs="?", const="", metavar="FILTER")
    ap.add_argument("--font", default="DejaVu Sans")
    ap.add_argument("--weight")
    ap.add_argument("--size", type=float, default=48)
    ap.add_argument("--x", type=float)
    ap.add_argument("--y", type=float)
    ap.add_argument("--anchor", default="start", choices=["start", "middle", "end"])
    ap.add_argument("--tracking", type=float, default=0.0)
    ap.add_argument("--line-height", type=float, default=1.2)
    ap.add_argument("--fill", default="#111111")
    ap.add_argument("--id", default="g-lettering")
    ap.add_argument("--fragment", action="store_true", help="print only the <g> group")
    ap.add_argument("-o", "--output")
    a = ap.parse_args()

    if a.list is not None:
        out = subprocess.run(["fc-list", ":", "family"], capture_output=True, text=True).stdout
        fams = sorted({f.split(",")[0].strip() for f in out.splitlines() if f.strip()})
        print("\n".join(f for f in fams if a.list.lower() in f.lower()))
        return 0
    if not a.text:
        ap.error("text is required")
    try:
        from fontTools.ttLib import TTFont
        from fontTools.pens.svgPathPen import SVGPathPen
        from fontTools.pens.transformPen import TransformPen
    except ImportError:
        sys.exit("error: fontTools is needed (pip install fonttools)")

    path, index = find_font(a.font, a.weight)
    font = TTFont(path, fontNumber=index)
    if "fvar" in font and a.weight:
        # variable font: pin the weight axis (name such as Bold, or a number such as 650)
        names = {"thin": 100, "extralight": 200, "light": 300, "regular": 400, "medium": 500, "semibold": 600,
                 "bold": 700, "extrabold": 800, "black": 900}
        key = a.weight.lower().replace(" ", "").replace("-", "")
        wght = names.get(key) or (float(a.weight) if re.fullmatch(r"[\d.]+", a.weight) else None)
        axis = next((x for x in font["fvar"].axes if x.axisTag == "wght"), None)
        if wght and axis:
            from fontTools.varLib import instancer
            font = instancer.instantiateVariableFont(font, {"wght": max(axis.minValue, min(axis.maxValue, wght))})
    cmap, glyphs, hmtx = font.getBestCmap(), font.getGlyphSet(), font["hmtx"]
    upem = font["head"].unitsPerEm
    k = a.size / upem
    ascent = font["hhea"].ascent * k
    lines = a.text.replace("\\n", "\n").split("\n")
    missing = sorted({c for line in lines for c in line if ord(c) not in cmap and not c.isspace()})
    if missing:
        print("warning: font has no glyph for: " + " ".join(missing), file=sys.stderr)

    def advance(c):
        g = cmap.get(ord(c))
        return (hmtx[g][0] if g else upem * 0.3) * k + a.tracking * a.size

    widths = [sum(advance(c) for c in line) - (a.tracking * a.size if line else 0) for line in lines]
    block_w = max(widths) if widths else 0
    pad = a.size * 0.25
    x0 = a.x if a.x is not None else (pad if a.anchor == "start" else pad + block_w / 2 if a.anchor == "middle" else pad + block_w)
    y0 = a.y if a.y is not None else pad + ascent
    parts = []
    for li, line in enumerate(lines):
        x = x0 - (0 if a.anchor == "start" else widths[li] / 2 if a.anchor == "middle" else widths[li])
        y = y0 + li * a.size * a.line_height
        for ci, c in enumerate(line):
            g = cmap.get(ord(c))
            if g and not c.isspace():
                pen = SVGPathPen(glyphs, ntos=num)
                glyphs[g].draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
                d = pen.getCommands()
                if d:
                    ch = c.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
                    parts.append(f'<path data-char="{ch}" data-line="{li}" data-index="{ci}" d="{d}"/>')
            x += advance(c)
    label = " / ".join(lines).replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
    group = f'<g id="{a.id}" data-role="lettering" data-text="{label}" fill="{a.fill}">\n  ' + "\n  ".join(parts) + "\n</g>"
    if a.fragment:
        out = group
    else:
        W = block_w + 2 * pad
        H = ascent + (len(lines) - 1) * a.size * a.line_height + a.size * 0.35 + 2 * pad
        out = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {num(W)} {num(H)}" width="{num(W)}" height="{num(H)}">\n'
               f'{group}\n</svg>\n')
    if a.output:
        with open(a.output, "w", encoding="utf8") as f:
            f.write(out)
        print(f"{a.output}: {len(parts)} glyph paths from {os.path.basename(path)}, {num(block_w)} wide")
    else:
        print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
