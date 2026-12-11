#!/usr/bin/env python3
"""svgkit: build and validate xTool Studio-ready SVGs for the xTool M1 Ultra.

Conventions: 1 SVG unit = 1 mm, origin top-left.
Layers: cut (#FF0000 stroke), line engrave/draw (#000000 stroke), fill engrave (#999999 fill), foil (#C9A227), fold (#800080 stroke),
guide (#0000FF), print (anything). Overlapping cut/draw shapes get welded.

CLI:
  python svgkit.py validate FILE.svg [--mode laser|blade|cutting-blade|pen|foil|inkjet]
  python svgkit.py template SIZE_KEY OUT.svg [--fold v|h] [--radius 3]
  python svgkit.py preview FILE.svg [--out FILE.png] [--width 1200]
  python svgkit.py sheet OUT.png A.png B.png [C.png] [--labels A B C]
  python svgkit.py stack A-laser.svg A-foil.svg ...   (check files stack 1:1)
  python svgkit.py sizes
"""
from __future__ import annotations

import argparse
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

RED, BLACK, BLUE, PURPLE, GOLD = "#FF0000", "#000000", "#0000FF", "#800080", "#C9A227"
GREY = "#999999"  # light grey = FILLED engrave (black = line engrave only)
WELD_OUTLINE = 0.01  # mm, Ruan's outline trick for merging overlapping shapes
HAIRLINE = 0.1  # mm

# Flat (unfolded) sizes in mm, (width, height)
CARD_SIZES = {
    "A6": (105, 148),
    "A6-landscape": (148, 105),
    "A6-fold-landscape": (210, 148),
    "A6-fold-portrait": (105, 296),
    "A5": (148, 210),
    "A5-landscape": (210, 148),
    "A5-fold": (296, 210),
    "DL": (99, 210),
    "DL-fold": (198, 210),
    "Square-140": (140, 140),
    "Square-140-fold": (280, 140),
    "C6-envelope": (114, 162),
    "Gift-tag": (50, 90),
    "Bookmark": (50, 180),
    "A4": (210, 297),
}

# Usable work area per mode (mm) and the safe design area we aim for.
WORK_AREA = {
    "laser": (300, 300),
    "blade": (300, 300),
    "cutting-blade": (295, 295),
    "pen": (300, 300),
    "foil": (300, 300),
    "inkjet": (296, 286),
}
SAFE_MARGIN = 5

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)


def _f(v: float) -> str:
    return f"{v:.3f}".rstrip("0").rstrip(".")


class Design:
    """Collect elements per layer and write one mm-based SVG."""

    def __init__(self, w: float, h: float, title: str = "xTool design", frame: bool = True):
        """frame=True (default) writes a blue full-canvas registration frame (id="frame").
        Every SVG of one project shares the same canvas + frame, so the files stack 1:1 in
        Studio: drop them in, snap the frames together, and everything is in place."""
        self.w, self.h, self.title, self.frame = w, h, title, frame
        self.layers: dict[str, list[str]] = {"guide": [], "print": [], "engrave": [], "foil": [],
                                             "fold": [], "cut": []}
        self.notes: list[str] = []  # things the run sheet must mention

    # ---- low level -------------------------------------------------
    def add(self, layer: str, element: str) -> None:
        self.layers.setdefault(layer, []).append(element)

    @staticmethod
    def _style(layer: str, fill: bool, stroke_w: float | None) -> str:
        if layer == "cut":
            return f'fill="none" stroke="{RED}" stroke-width="{_f(HAIRLINE)}"'
        if layer == "fold":
            return f'fill="none" stroke="{PURPLE}" stroke-width="{_f(HAIRLINE)}"'
        if layer == "foil":
            return f'fill="none" stroke="{GOLD}" stroke-width="{_f(stroke_w or 0.4)}"'
        if layer == "guide":
            return f'fill="none" stroke="{BLUE}" stroke-width="{_f(stroke_w or 0.2)}"'
        if layer == "engrave":
            if fill:
                return f'fill="{GREY}" stroke="none"'
            return f'fill="none" stroke="{BLACK}" stroke-width="{_f(stroke_w or 0.3)}"'
        raise ValueError("use add() for the print layer")

    # ---- shapes ----------------------------------------------------
    def path(self, d: str, layer: str = "engrave", fill: bool = True, stroke_w: float | None = None):
        self.add(layer, f'<path d="{d}" {self._style(layer, fill, stroke_w)}/>')

    def rect(self, x, y, w, h, r=0.0, layer="cut", fill=False, stroke_w=None):
        rr = f' rx="{_f(r)}" ry="{_f(r)}"' if r else ""
        self.add(layer, f'<rect x="{_f(x)}" y="{_f(y)}" width="{_f(w)}" height="{_f(h)}"{rr} '
                        f'{self._style(layer, fill, stroke_w)}/>')

    def circle(self, cx, cy, r, layer="cut", fill=False, stroke_w=None):
        self.add(layer, f'<circle cx="{_f(cx)}" cy="{_f(cy)}" r="{_f(r)}" '
                        f'{self._style(layer, fill, stroke_w)}/>')

    def line(self, x1, y1, x2, y2, layer="guide", stroke_w=None, dash: str | None = None):
        if layer == "cut" and not dash:
            raise ValueError("an open line on the cut layer cuts through; pass dash= for a perforation or use guide")
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(layer, f'<line x1="{_f(x1)}" y1="{_f(y1)}" x2="{_f(x2)}" y2="{_f(y2)}" '
                        f'{self._style(layer, False, stroke_w)}{da}/>')

    # convenience
    def cut_rect(self, x, y, w, h, r=0.0):
        self.rect(x, y, w, h, r, layer="cut")

    def cut_circle(self, cx, cy, r):
        self.circle(cx, cy, r, layer="cut")

    def cut_path(self, d):
        self.path(d, layer="cut", fill=False)

    def engrave_path(self, d, fill=True, stroke_w=None):
        self.path(d, layer="engrave", fill=fill, stroke_w=stroke_w)

    def guide_rect(self, x, y, w, h):
        self.rect(x, y, w, h, layer="guide")

    def fold_line(self, x1, y1, x2, y2):
        """Purple fold/score line (scored, not cut through)."""
        self.add("fold", f'<line x1="{_f(x1)}" y1="{_f(y1)}" x2="{_f(x2)}" y2="{_f(y2)}" '
                         f'{self._style("fold", False, None)}/>')

    def weld_path(self, ds: list[str], layer: str = "cut", fill: bool = False, stroke_w=None) -> bool:
        """Merge overlapping SVG paths into one outline (no cut-over-cut). Returns True if welded."""
        merged = weld(ds)
        if merged is None:
            for d in ds:
                self.path(d, layer=layer, fill=fill, stroke_w=stroke_w)
            self.notes.append(f"{layer}: shapes NOT welded (no geometry lib); "
                              f"weld in Studio with a {WELD_OUTLINE} mm outline")
            return False
        self.path(merged, layer=layer, fill=fill, stroke_w=stroke_w)
        return True

    def cut_stroke(self, pts: list[tuple[float, float]], width: float = 1.0, miter_limit: float = 4.0):
        """Cut a polyline OUT as a rounded channel, default 1 mm (closed outline, round ends),
        instead of slitting it. Keep separate cut_strokes ≥ 2 mm apart so card bridges hold."""
        self.add("cut", f'<path d="{stroke_outline_d(pts, width, miter_limit)}" '
                        f'{self._style("cut", False, None)}/>')

    def guide_line(self, x1, y1, x2, y2):
        self.line(x1, y1, x2, y2, layer="guide", dash="2 1.5")

    def print_svg(self, raw: str):
        """Raw SVG markup for the inkjet layer (any colours, images allowed)."""
        self.add("print", raw)

    # ---- text ------------------------------------------------------
    def text_path(self, text: str, font: str, size: float, x: float, y: float,
                  anchor: str = "start", layer: str = "engrave", fill: bool = True,
                  stroke_w: float | None = None, letter_spacing: float = 0.0,
                  max_width: float | None = None, weld_text: bool | None = None) -> tuple[float, float]:
        """Outline text with fontTools. size = font size in mm (≈ em height).
        y is the baseline. max_width shrinks the size until the text fits.
        weld_text merges overlapping letters/strokes into one outline so the blade,
        pen or foil never goes over the same spot twice. Default: on for cut and
        stroke (line) layers, off for filled laser engraving.
        Returns (width, size) actually used, in mm."""
        d, width = text_to_path_d(text, font, size, letter_spacing)
        if max_width and width > max_width:
            size = size * max_width / width
            d, width = text_to_path_d(text, font, size, letter_spacing)
        left = x - (width / 2 if anchor == "middle" else width if anchor == "end" else 0)
        if left < 0 or left + width > self.w:
            print(f"WARNING: text {text!r} ({width:.1f} mm wide) runs outside the "
                  f"{self.w:.0f} mm design; pass max_width= or reduce size", file=sys.stderr)
        if anchor == "middle":
            x -= width / 2
        elif anchor == "end":
            x -= width
        if weld_text is None:
            weld_text = layer == "cut" or not fill
        if weld_text:
            merged = weld([d])
            if merged is None:
                self.notes.append(f"text {text!r} NOT welded (no geometry lib); "
                                  f"weld in Studio with a {WELD_OUTLINE} mm outline")
            else:
                d = merged
        style = self._style(layer, fill, stroke_w)
        self.add(layer, f'<path transform="translate({_f(x)} {_f(y)})" d="{d}" {style}/>')
        return width, size

    def singleline_text(self, text: str, x: float, y: float, size: float | None = None,
                        cap_height: float | None = None, anchor: str = "start",
                        layer: str = "foil", stroke_w: float = 0.4, letter_spacing: float = 0.0,
                        font: str | None = None, max_width: float | None = None):
        """Single-line text for pen / foil (and fine laser line engraving). y = baseline."""
        d, width = singleline_d(text, size or 5, font, letter_spacing, cap_height)
        if max_width and width > max_width:
            f = max_width / width
            d, width = singleline_d(text, (size or 5) * f if not cap_height else None, font,
                                    letter_spacing * f, cap_height * f if cap_height else None)
        x -= width / 2 if anchor == "middle" else width if anchor == "end" else 0
        if x < 0 or x + width > self.w:
            print(f"WARNING: text {text!r} runs outside the design", file=sys.stderr)
        self.add(layer, f'<path transform="translate({_f(x)} {_f(y)})" d="{d}" '
                        f'{self._style(layer, False, stroke_w)} stroke-linecap="round" stroke-linejoin="round"/>')
        return width

    # ---- output ----------------------------------------------------
    def to_svg(self, mirror: bool = False) -> str:
        groups = []
        for name in ("guide", "print", "engrave", "foil", "fold", "cut"):
            items = list(self.layers.get(name) or [])
            if name == "guide" and self.frame:
                items.insert(0, f'<rect id="frame" x="0" y="0" width="{_f(self.w)}" height="{_f(self.h)}" '
                                f'fill="none" stroke="{BLUE}" stroke-width="0.2"/>')
            if not items:
                continue
            groups.append(f'  <g id="{name}" inkscape:label="{name}" inkscape:groupmode="layer">\n    '
                          + "\n    ".join(items) + "\n  </g>")
        body = "\n".join(groups)
        if mirror:
            body = f'  <g id="mirror" transform="translate({_f(self.w)} 0) scale(-1 1)">\n{body}\n  </g>'
        return (f'<?xml version="1.0" encoding="UTF-8"?>\n'
                f'<svg xmlns="{SVG_NS}" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
                f'width="{_f(self.w)}mm" height="{_f(self.h)}mm" viewBox="0 0 {_f(self.w)} {_f(self.h)}">\n'
                f'  <title>{self.title}</title>\n{body}\n</svg>\n')

    def save(self, path: str, mirror: bool = False) -> Path:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(self.to_svg(mirror), encoding="utf-8")
        for n in self.notes:
            print(f"RUN-SHEET NOTE: {n}", file=sys.stderr)
        return p


# ---- text outlining ----------------------------------------------------
def text_to_path_d(text: str, font_file: str, size: float, letter_spacing: float = 0.0):
    try:
        from fontTools.ttLib import TTFont
        from fontTools.pens.svgPathPen import SVGPathPen
        from fontTools.pens.transformPen import TransformPen
    except ImportError as e:  # pragma: no cover
        raise RuntimeError("pip install fonttools to outline text") from e

    font = TTFont(font_file)
    gs = font.getGlyphSet()
    cmap = font.getBestCmap()
    upm = font["head"].unitsPerEm
    scale = size / upm
    hmtx = font["hmtx"]
    pen = SVGPathPen(gs)
    cursor = 0.0
    missing = []
    for ch in text:
        gname = cmap.get(ord(ch))
        if gname is None:
            missing.append(ch)
            gname = ".notdef"
        # flip y (font units are y-up), scale to mm, advance cursor
        tpen = TransformPen(pen, (scale, 0, 0, -scale, cursor, 0))
        gs[gname].draw(tpen)
        cursor += hmtx[gname][0] * scale + letter_spacing
    if missing:
        print(f"WARNING: font lacks glyphs for {''.join(sorted(set(missing)))!r}", file=sys.stderr)
    d = pen.getCommands()
    # SVGPathPen emits numbers with lots of precision; tidy them
    d = re.sub(r"-?\d+\.\d+", lambda m: _f(float(m.group())), d)
    return d, cursor - letter_spacing


# ---- single-line (stroke) fonts for pen / foil ---------------------------
DEFAULT_SINGLELINE = str(Path(__file__).resolve().parent.parent / "fonts" / "ReliefSingleLineSVG-Regular.svg")
_SL_CACHE: dict = {}


def _load_svg_font(path: str):
    if path in _SL_CACHE:
        return _SL_CACHE[path]
    root = ET.parse(path).getroot()
    font = next(el for el in root.iter() if _local(el.tag) == "font")
    face = next(el for el in root.iter() if _local(el.tag) == "font-face")
    default_adv = float(font.get("horiz-adv-x", 500))
    glyphs = {}
    for g in root.iter():
        if _local(g.tag) == "glyph" and g.get("unicode"):
            glyphs[g.get("unicode")] = (float(g.get("horiz-adv-x", default_adv)), g.get("d", ""))
    data = (glyphs, float(face.get("units-per-em", 1000)), float(face.get("cap-height", 700)))
    _SL_CACHE[path] = data
    return data


def singleline_d(text: str, size: float, font: str | None = None, letter_spacing: float = 0.0,
                 cap_height: float | None = None):
    """Single-stroke text (pen plotter style) → (path d, width mm). size = em size in mm,
    or pass cap_height (mm) to size by capital height. Foil and pen trace it as one clean line."""
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.svgLib.path import parse_path

    glyphs, upm, cap = _load_svg_font(font or DEFAULT_SINGLELINE)
    if cap_height:
        size = cap_height * upm / cap
    scale = size / upm
    pen = SVGPathPen(None)
    cursor, missing = 0.0, []
    for ch in text:
        adv, d = glyphs.get(ch, glyphs.get(" ", (upm * 0.3, "")))
        if ch not in glyphs:
            missing.append(ch)
        if d:
            parse_path(d, TransformPen(pen, (scale, 0, 0, -scale, cursor, 0)))
        cursor += adv * scale + letter_spacing
    if missing:
        print(f"WARNING: single-line font lacks {''.join(sorted(set(missing)))!r}", file=sys.stderr)
    d = re.sub(r"-?\d+\.\d+", lambda m: _f(float(m.group())), pen.getCommands())
    return d, cursor - letter_spacing


# ---- geometry: stroke outline -------------------------------------------
def stroke_outline_d(pts, width: float, miter_limit: float = 4.0) -> str:
    """Closed outline around a polyline: miter joins (bevel past miter_limit on the
    outer side), round caps. Pure Python, no geometry library needed."""
    h = width / 2
    pts = [(float(x), float(y)) for x, y in pts]
    if len(pts) < 2:
        raise ValueError("need at least 2 points")
    normals = []
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        dx, dy = x2 - x1, y2 - y1
        ln = math.hypot(dx, dy)
        normals.append((-dy / ln, dx / ln))

    def side(sign):
        out = [(pts[0][0] + sign * h * normals[0][0], pts[0][1] + sign * h * normals[0][1])]
        for k in range(1, len(pts) - 1):
            n0, n1 = normals[k - 1], normals[k]
            mx, my = n0[0] + n1[0], n0[1] + n1[1]
            ml = math.hypot(mx, my)
            px, py = pts[k]
            if ml < 1e-9:  # 180° turn
                out.append((px + sign * h * n0[0], py + sign * h * n0[1]))
                continue
            mx, my = mx / ml, my / ml
            cos_half = mx * n1[0] + my * n1[1]
            length = h / max(cos_half, 1e-9)
            # outer side of the turn = the side the segments bend away from
            cross = n0[0] * n1[1] - n0[1] * n1[0]
            outer = (cross > 0) == (sign < 0)
            if outer and length > miter_limit * h:
                out.append((px + sign * h * n0[0], py + sign * h * n0[1]))
                out.append((px + sign * h * n1[0], py + sign * h * n1[1]))
            else:
                out.append((px + sign * length * mx, py + sign * length * my))
        out.append((pts[-1][0] + sign * h * normals[-1][0], pts[-1][1] + sign * h * normals[-1][1]))
        return out

    left, right = side(1), side(-1)
    P = lambda p: f"{_f(p[0])} {_f(p[1])}"
    d = "M " + " L ".join(P(p) for p in left)
    d += f" A {_f(h)} {_f(h)} 0 0 0 {P(right[-1])}"
    d += " L " + " L ".join(P(p) for p in reversed(right))
    d += f" A {_f(h)} {_f(h)} 0 0 0 {P(left[0])} Z"
    return d


# ---- geometry: flatten, weld, overlap detection ------------------------
def _flatten_d(d: str, steps: int = 16) -> list[list[tuple[float, float]]]:
    """SVG path data → list of polylines (curves sampled). Needs only fontTools."""
    from fontTools.pens.basePen import BasePen
    from fontTools.svgLib.path import parse_path

    contours: list[list[tuple[float, float]]] = []

    class FlattenPen(BasePen):
        def __init__(self):
            super().__init__(None)
            self.cur: list[tuple[float, float]] = []

        def _moveTo(self, pt):
            if len(self.cur) > 1:
                contours.append(self.cur)
            self.cur = [pt]

        def _lineTo(self, pt):
            self.cur.append(pt)

        def _curveToOne(self, p1, p2, p3):
            p0 = self.cur[-1]
            for i in range(1, steps + 1):
                t = i / steps
                mt = 1 - t
                self.cur.append((mt**3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t**3 * p3[0],
                                 mt**3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t**3 * p3[1]))

        def _qCurveToOne(self, p1, p2):
            p0 = self.cur[-1]
            for i in range(1, steps + 1):
                t = i / steps
                mt = 1 - t
                self.cur.append((mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0],
                                 mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]))

        def _closePath(self):
            if self.cur and self.cur[0] != self.cur[-1]:
                self.cur.append(self.cur[0])
            self._endPath()

        def _endPath(self):
            if len(self.cur) > 1:
                contours.append(self.cur)
            self.cur = []

    pen = FlattenPen()
    parse_path(d, pen)
    pen._endPath()
    return contours


def _area(c):
    return sum(c[i][0] * c[i + 1][1] - c[i + 1][0] * c[i][1] for i in range(len(c) - 1)) / 2


def _poly_to_d(geom) -> str:
    parts = []
    polys = getattr(geom, "geoms", [geom])
    for poly in polys:
        for ring in [poly.exterior, *poly.interiors]:
            pts = list(ring.coords)
            parts.append("M " + " L ".join(f"{_f(x)} {_f(y)}" for x, y in pts[:-1]) + " Z")
    return " ".join(parts)


def weld(ds: list[str]) -> str | None:
    """Union overlapping shapes (letters, strokes) into one clean outline, the
    scripted version of Ruan's '0.01 mm outline' trick in Studio.
    skia-pathops (keeps curves) → shapely (0.01 mm buffer) → None if neither exists."""
    try:
        import pathops  # type: ignore
        from fontTools.pens.svgPathPen import SVGPathPen
        from fontTools.svgLib.path import parse_path

        p = pathops.Path()
        pen = p.getPen()
        for d in ds:
            parse_path(d, pen)
        p.simplify(fix_winding=True)  # nonzero union of all overlaps
        out = SVGPathPen(None)
        p.draw(out)
        return re.sub(r"-?\d+\.\d+", lambda m: _f(float(m.group())), out.getCommands())
    except ImportError:
        pass
    try:
        from shapely.geometry import Polygon  # type: ignore
        from shapely.ops import unary_union  # type: ignore

        outers, holes = [], []
        for d in ds:
            cs = [c for c in _flatten_d(d) if len(c) >= 4]
            if not cs:
                continue
            main_sign = math.copysign(1, _area(max(cs, key=lambda c: abs(_area(c)))))
            for c in cs:
                poly = Polygon(c).buffer(0)
                (outers if math.copysign(1, _area(c)) == main_sign else holes).append(poly)
        geom = unary_union(outers)
        if holes:
            geom = geom.difference(unary_union(holes))
        geom = geom.buffer(WELD_OUTLINE, join_style=1)  # the 0.01 mm outline
        return _poly_to_d(geom)
    except ImportError:
        return None


def _segments_cross(a1, a2, b1, b2) -> bool:
    def orient(p, q, r):
        v = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return 0 if abs(v) < 1e-9 else (1 if v > 0 else -1)
    o1, o2 = orient(a1, a2, b1), orient(a1, a2, b2)
    o3, o4 = orient(b1, b2, a1), orient(b1, b2, a2)
    return o1 * o2 < 0 and o3 * o4 < 0  # proper crossing only; touching is fine


def _bbox(c):
    xs, ys = [p[0] for p in c], [p[1] for p in c]
    return min(xs), min(ys), max(xs), max(ys)


def count_overlaps(contours: list[list[tuple[float, float]]], limit: int = 50) -> int:
    """Pairs of contours whose outlines cross each other (= cut/draw over cut/draw)."""
    boxes = [_bbox(c) for c in contours]
    hits = 0
    for i in range(len(contours)):
        for j in range(i + 1, len(contours)):
            a, b = boxes[i], boxes[j]
            if a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1]:
                continue
            ci, cj = contours[i], contours[j]
            if any(_segments_cross(ci[k], ci[k + 1], cj[m], cj[m + 1])
                   for k in range(len(ci) - 1) for m in range(len(cj) - 1)):
                hits += 1
                if hits >= limit:
                    return hits
    return hits


def _element_contours(el) -> list[list[tuple[float, float]]]:
    tag = _local(el.tag)
    f = lambda k: float(el.get(k, 0) or 0)
    if tag == "path":
        cs = _flatten_d(el.get("d", ""), steps=8)
    elif tag == "rect":
        x, y, w, h = f("x"), f("y"), f("width"), f("height")
        cs = [[(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]]
    elif tag == "circle":
        cx, cy, r = f("cx"), f("cy"), f("r")
        cs = [[(cx + r * math.cos(t * math.pi / 24), cy + r * math.sin(t * math.pi / 24)) for t in range(49)]]
    elif tag == "line":
        cs = [[(f("x1"), f("y1")), (f("x2"), f("y2"))]]
    else:
        return []
    m = re.search(r"translate\(\s*([-\d.]+)[ ,]+([-\d.]+)", el.get("transform", ""))
    if m:
        dx, dy = float(m.group(1)), float(m.group(2))
        cs = [[(x + dx, y + dy) for x, y in c] for c in cs]
    return cs


# ---- validation --------------------------------------------------------
def _local(tag: str) -> str:
    return tag.split("}")[-1]


def _norm_color(c: str | None) -> str | None:
    if c is None:
        return None
    c = c.strip().lower()
    names = {"red": "#ff0000", "black": "#000000", "blue": "#0000ff", "purple": "#800080", "gold": "#c9a227", "grey": "#999999", "none": "none"}
    if c in names:
        return names[c]
    if re.fullmatch(r"#[0-9a-f]{3}", c):
        c = "#" + "".join(ch * 2 for ch in c[1:])
    m = re.fullmatch(r"rgb\((\d+),\s*(\d+),\s*(\d+)\)", c)
    if m:
        c = "#%02x%02x%02x" % tuple(int(v) for v in m.groups())
    return c


def _paint(el, inherited):
    style = {}
    for part in (el.get("style") or "").split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            style[k.strip()] = v.strip()
    out = dict(inherited)
    for prop in ("fill", "stroke"):
        v = style.get(prop, el.get(prop))
        if v is not None:
            out[prop] = _norm_color(v)
    return out


def _parse_len_mm(v: str | None):
    if not v:
        return None, None
    m = re.fullmatch(r"\s*([\d.]+)\s*(mm|cm|in|px|pt)?\s*", v)
    if not m:
        return None, None
    num, unit = float(m.group(1)), m.group(2) or "px"
    factor = {"mm": 1, "cm": 10, "in": 25.4, "px": 25.4 / 96, "pt": 25.4 / 72}[unit]
    return num * factor, unit


def validate(path: str, mode: str = "laser") -> list[tuple[str, str]]:
    issues: list[tuple[str, str]] = []
    err = lambda m: issues.append(("ERROR", m))
    warn = lambda m: issues.append(("WARN", m))

    tree = ET.parse(path)
    root = tree.getroot()
    w_mm, wu = _parse_len_mm(root.get("width"))
    h_mm, hu = _parse_len_mm(root.get("height"))
    if wu != "mm" or hu != "mm":
        err(f"width/height should be in mm (got {root.get('width')!r} x {root.get('height')!r})")
    vb = root.get("viewBox")
    if not vb:
        err("missing viewBox")
    elif w_mm and h_mm:
        _, _, vw, vh = (float(x) for x in re.split(r"[ ,]+", vb.strip()))
        if abs(vw - w_mm) > 0.01 or abs(vh - h_mm) > 0.01:
            warn(f"viewBox {vw}x{vh} is not 1 unit = 1 mm for {w_mm:.1f}x{h_mm:.1f} mm")

    if w_mm and h_mm:
        aw, ah = WORK_AREA.get(mode, WORK_AREA["laser"])
        fits = (w_mm <= aw and h_mm <= ah) or (h_mm <= aw and w_mm <= ah)
        if not fits:
            err(f"{w_mm:.1f} x {h_mm:.1f} mm exceeds {mode} work area {aw} x {ah} mm")
        elif not ((w_mm <= aw - 2 * SAFE_MARGIN and h_mm <= ah - 2 * SAFE_MARGIN)
                  or (h_mm <= aw - 2 * SAFE_MARGIN and w_mm <= ah - 2 * SAFE_MARGIN)):
            warn(f"{w_mm:.1f} x {h_mm:.1f} mm leaves under {SAFE_MARGIN} mm margin on the bed")

    allowed = {"#ff0000", "#000000", "#999999", "#0000ff", "#800080", "#c9a227", "none", None}
    shapes = {"path", "rect", "circle", "ellipse", "line", "polyline", "polygon"}
    counts = {"red": 0, "black": 0, "grey": 0, "blue": 0, "purple": 0, "gold": 0}
    cut_contours: list = []
    draw_contours: list = []

    def walk(el, paint, in_print):
        tag = _local(el.tag)
        gid = (el.get("id") or "").lower()
        in_print = in_print or gid == "print"
        paint = _paint(el, paint)
        if tag in ("clipPath", "mask", "filter"):
            err(f"<{tag}> found; Studio may ignore it. Flatten it first")
            return
        if tag == "text":
            err("<text> element found; convert text to paths (fonts won't travel)")
        if tag == "image" and not in_print:
            err("raster <image> outside the print layer")
        if tag == "use":
            warn("<use> clone found; expand clones to real paths to be safe")
        if tag in shapes and not in_print:
            fill, stroke = paint.get("fill", "#000000"), paint.get("stroke")
            for kind, c in (("fill", fill), ("stroke", stroke)):
                if c not in allowed:
                    err(f"<{tag} id={el.get('id')}> {kind} {c} is not red/black/grey/gold/purple/blue")
            if stroke == "#ff0000":
                counts["red"] += 1
                cut_contours.extend(_element_contours(el))
                if fill not in ("none", None) and fill != "#ff0000":
                    err(f"<{tag}> red cut line also has fill {fill}; cut = stroke only")
                if fill == "#ff0000":
                    err(f"<{tag}> red is used as a fill; cut lines must be stroke only")
                if tag == "path":
                    d = el.get("d", "")
                    subpaths = [s for s in re.split(r"(?=[Mm])", d) if s.strip()]
                    open_ = [s for s in subpaths if not re.search(r"[Zz]\s*$", s.strip())]
                    if open_ and not el.get("stroke-dasharray"):
                        warn(f"cut path {el.get('id') or ''} has {len(open_)} open subpath(s); "
                             "intended? (open cut = slit)")
                if tag in ("line", "polyline") and not el.get("stroke-dasharray"):
                    warn(f"open <{tag}> on the cut layer will slit the material")
            elif fill == "#ff0000":
                err(f"<{tag}> red fill; cut lines must be stroke only")
            if fill == "#000000":
                err(f"<{tag} id={el.get('id')}> black FILL: filled engrave must be light grey #999999 "
                    "(black = line engrave only)")
            if fill == "#999999":
                counts["grey"] += 1
                if stroke not in ("none", None):
                    err(f"<{tag}> light-grey fill also has a stroke {stroke}; fill engrave = fill only")
            if stroke == "#999999":
                err(f"<{tag}> light-grey stroke: line engrave must be black #000000")
            if "#000000" in (fill, stroke):
                counts["black"] += 1
                if stroke == "#000000" and fill in ("none", None):
                    draw_contours.extend(_element_contours(el))
            if "#800080" in (fill, stroke):
                counts["purple"] += 1
                if fill == "#800080":
                    err(f"<{tag}> purple fill; fold lines must be stroke only")
            if "#c9a227" in (fill, stroke):
                counts["gold"] += 1
                if fill not in ("none", None):
                    err(f"<{tag}> gold fill; foil traces lines only, use strokes / single-line text")
                else:
                    draw_contours.extend(_element_contours(el))
            if stroke == "#0000ff" or fill == "#0000ff":
                counts["blue"] += 1
        for child in el:
            walk(child, paint, in_print)

    walk(root, {"fill": "#000000", "stroke": None}, False)

    if mode in ("pen", "foil"):
        # pen/foil trace centrelines: big black fills won't come out as solid areas
        for el in root.iter():
            if _local(el.tag) in shapes:
                if _norm_color(el.get("fill")) in ("#000000", "#999999"):
                    warn(f"filled shape <{_local(el.tag)}>: {mode} only traces outlines; "
                         "use strokes or add hatching")
                    break
    if mode in ("blade", "cutting-blade") and counts["black"]:
        warn("black objects present: blade mode can't engrave; swap to pen/foil or drop them")
    if counts["red"] == 0 and counts["gold"] == 0:
        warn("no red cut lines found")
    if not any(el.get("id") == "frame" for el in root.iter()):
        warn('no registration frame (id="frame"); multi-file projects won\'t stack 1:1')
    n = count_overlaps(cut_contours)
    if n:
        err(f"{n} place(s) where cut lines cross each other: the blade/laser cuts over its own cut "
            f"(tears sticker sheets). Weld them (weld()/weld_text or {WELD_OUTLINE} mm outline in Studio)")
    n = count_overlaps(draw_contours)
    if n:
        warn(f"{n} place(s) where black line work crosses itself: pen/foil goes over the same spot "
             f"twice. Weld if that's not intended")
    issues.append(("INFO", f"objects: red={counts['red']} black(line)={counts['black']} "
                           f"grey(fill)={counts['grey']} gold={counts['gold']} purple={counts['purple']} blue={counts['blue']}"))
    return issues


# ---- preview -----------------------------------------------------------
def preview(svg: str, png: str | None = None, width: int = 1200) -> Path:
    """Render a PNG with whatever is installed: cairosvg, rsvg-convert, ImageMagick, Inkscape."""
    import shutil
    import subprocess

    out = Path(png or Path(svg).with_suffix(".png"))
    try:
        import cairosvg  # type: ignore
        cairosvg.svg2png(url=svg, write_to=str(out), output_width=width, background_color="white")
        return out
    except ImportError:
        pass
    cmds = []
    if shutil.which("rsvg-convert"):
        cmds.append(["rsvg-convert", "-w", str(width), "-b", "white", "-o", str(out), svg])
    for im in ("magick", "convert"):
        if shutil.which(im):
            cmds.append([im, "-background", "white", "-density", "300", svg,
                         "-resize", f"{width}x", "-flatten", str(out)])
            break
    if shutil.which("inkscape"):
        cmds.append(["inkscape", svg, "--export-type=png", f"--export-filename={out}",
                     f"--export-width={width}", "--export-background=white"])
    for cmd in cmds:
        if subprocess.run(cmd, capture_output=True).returncode == 0 and out.exists():
            return out
    try:  # headless browser fallback
        from playwright.sync_api import sync_playwright  # type: ignore
        root = ET.parse(svg).getroot()
        vb = [float(x) for x in re.split(r"[ ,]+", root.get("viewBox", "0 0 100 100").strip())]
        height = max(1, round(width * vb[3] / vb[2]))
        src = Path(svg).read_text(encoding="utf-8")
        src = re.sub(r'(<svg[^>]*?)\swidth="[^"]*"', r"\1", src, count=1)
        src = re.sub(r'(<svg[^>]*?)\sheight="[^"]*"', r'\1 width="100%" height="100%"', src, count=1)
        src = re.sub(r"<\?xml[^>]*\?>", "", src)
        html = f"<html><body style='margin:0;background:#fff'>{src}</body></html>"
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(viewport={"width": width, "height": height})
            pg.set_content(html)
            pg.screenshot(path=str(out))
            b.close()
        return out
    except Exception:
        pass
    raise RuntimeError("no SVG renderer found (install cairosvg, librsvg, ImageMagick or Inkscape)")


# ---- variations sheet --------------------------------------------------
def contact_sheet(pngs: list[str], out: str, labels: list[str] | None = None,
                  cell_width: int = 900) -> Path:
    """Put 2-3 design previews side by side with labels (A, B, C...) for the user to pick."""
    from PIL import Image, ImageDraw, ImageFont  # type: ignore

    imgs = [Image.open(p).convert("RGB") for p in pngs]
    labels = labels or [chr(65 + i) for i in range(len(imgs))]
    imgs = [im.resize((cell_width, round(im.height * cell_width / im.width))) for im in imgs]
    pad, head = 40, 70
    H = max(im.height for im in imgs) + head + pad
    W = len(imgs) * (cell_width + pad) + pad
    sheet = Image.new("RGB", (W, H), "#f2f2f2")
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 36)
    except OSError:
        font = ImageFont.load_default()
    for i, (im, lab) in enumerate(zip(imgs, labels)):
        x = pad + i * (cell_width + pad)
        draw.text((x, 18), lab, fill="#222", font=font)
        sheet.paste(im, (x, head))
        draw.rectangle([x - 1, head - 1, x + im.width, head + im.height], outline="#bbb")
    outp = Path(out)
    sheet.save(outp)
    return outp


# ---- stacking check ------------------------------------------------------
def check_stack(paths: list[str]) -> list[tuple[str, str]]:
    """All files of one project must share canvas size, viewBox and the blue frame."""
    issues, ref = [], None
    for p in paths:
        root = ET.parse(p).getroot()
        fr = next((el for el in root.iter() if el.get("id") == "frame"), None)
        sig = (root.get("width"), root.get("height"), " ".join((root.get("viewBox") or "").split()),
               tuple(fr.get(k) for k in ("x", "y", "width", "height")) if fr is not None else None)
        if fr is None:
            issues.append(("ERROR", f"{p}: no registration frame"))
        if ref is None:
            ref = (p, sig)
        elif sig != ref[1]:
            issues.append(("ERROR", f"{p} does not match {ref[0]}: {sig} vs {ref[1]}"))
    if not issues:
        issues.append(("INFO", f"{len(paths)} files share canvas {ref[1][0]} x {ref[1][1]} and frame: stack 1:1"))
    return issues


# ---- CLI ---------------------------------------------------------------
def make_template(key: str, out: str, fold: str | None, radius: float):
    w, h = CARD_SIZES[key]
    d = Design(w, h, title=f"{key} template")
    d.guide_rect(0, 0, w, h)
    if fold == "v":
        d.fold_line(w / 2, 0, w / 2, h)
    elif fold == "h":
        d.fold_line(0, h / 2, w, h / 2)
    d.cut_rect(0, 0, w, h, r=radius)
    return d.save(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate")
    v.add_argument("file")
    v.add_argument("--mode", default="laser", choices=sorted(WORK_AREA))
    t = sub.add_parser("template")
    t.add_argument("size", choices=sorted(CARD_SIZES))
    t.add_argument("out")
    t.add_argument("--fold", choices=["v", "h"])
    t.add_argument("--radius", type=float, default=0.0)
    sub.add_parser("sizes")
    st = sub.add_parser("stack")
    st.add_argument("files", nargs="+")
    c = sub.add_parser("sheet")
    c.add_argument("out")
    c.add_argument("pngs", nargs="+")
    c.add_argument("--labels", nargs="+")
    p = sub.add_parser("preview")
    p.add_argument("file")
    p.add_argument("--out")
    p.add_argument("--width", type=int, default=1200)
    a = ap.parse_args(argv)

    if a.cmd == "stack":
        res = check_stack(a.files)
        for lvl, m in res:
            print(f"{lvl:5s} {m}")
        return 1 if any(l == "ERROR" for l, _ in res) else 0
    if a.cmd == "sheet":
        print(contact_sheet(a.pngs, a.out, a.labels))
        return 0
    if a.cmd == "preview":
        print(preview(a.file, a.out, a.width))
        return 0
    if a.cmd == "sizes":
        for k, (w, h) in CARD_SIZES.items():
            print(f"{k:20s} {w:>5} x {h:<5} mm")
        return 0
    if a.cmd == "template":
        print(make_template(a.size, a.out, a.fold, a.radius))
        return 0
    issues = validate(a.file, a.mode)
    for level, msg in issues:
        print(f"{level:5s} {msg}")
    errors = sum(1 for lvl, _ in issues if lvl == "ERROR")
    print("OK: ready for xTool Studio" if not errors else f"FAILED: {errors} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
