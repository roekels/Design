#!/usr/bin/env python3
"""Check an SVG against the authoring contract and against where it is going.

  validate.py file.svg [--dest browser|img|office|video|print]

Errors (exit 1) are things that break the file or the destination. Warnings are worth a look.
Destinations:
  browser  opened directly or inlined in a page: everything works
  img      <img>, CSS background, README, most CMS: animation runs, scripts and external files do not
  office   PowerPoint / Word / Keynote import: static shapes with plain attributes only
  video    will be rendered to MP4/WebM/frames by render.py
  print    will become PDF/PNG
"""
import argparse, os, re, sys
import xml.etree.ElementTree as ET

SVG = "{http://www.w3.org/2000/svg}"
XLINK = "{http://www.w3.org/1999/xlink}href"
GENERIC = {"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "ui-sans-serif", "ui-serif",
           "ui-monospace", "ui-rounded", "inherit"}
SHAPES = {"path", "rect", "circle", "ellipse", "line", "polyline", "polygon", "text", "use", "image"}
SMIL = {"animate", "animateTransform", "animateMotion", "set"}


def local(tag):
    return tag.split("}", 1)[-1] if isinstance(tag, str) else ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("svg")
    ap.add_argument("--dest", default="browser", choices=["browser", "img", "office", "video", "print"])
    a = ap.parse_args()
    with open(a.svg, encoding="utf8") as f:
        raw = f.read()
    errors, warns, notes = [], [], []

    try:
        root = ET.fromstring(raw)
    except ET.ParseError as e:
        print(f"ERROR  not well-formed XML: {e}")
        return 1
    if root.tag != SVG + "svg":
        errors.append('root must be <svg xmlns="http://www.w3.org/2000/svg">; without the namespace a standalone file shows as plain text')
    vb = root.get("viewBox")
    if not vb or len(re.split(r"[\s,]+", vb.strip())) != 4:
        errors.append("no valid viewBox on the root; without it the picture cannot scale")

    # the audio block is a document inside CDATA, so ET never walks into it
    elements = list(root.iter())
    css = "\n".join((e.text or "") for e in elements if local(e.tag) == "style")
    css_nc = re.sub(r"/\*.*?\*/", "", css, flags=re.S)

    ids = {}
    for e in elements:
        i = e.get("id")
        if i:
            ids[i] = ids.get(i, 0) + 1
    dup = sorted(i for i, n in ids.items() if n > 1)
    if dup:
        errors.append("duplicate ids: " + ", ".join(dup[:8]))

    refs = set(re.findall(r"url\(\s*['\"]?#([^)'\"\s]+)", raw))
    for e in elements:
        for key in ("href", XLINK):
            v = e.get(key)
            if v and v.startswith("#"):
                refs.add(v[1:])
    missing = sorted(r for r in refs if r not in ids)
    if missing:
        errors.append("references to ids that do not exist: " + ", ".join(missing[:8]))

    external = []
    for e in elements:
        for key in ("href", XLINK, "src"):
            v = e.get(key) or ""
            if re.match(r"(?:https?:)?//", v) or (local(e.tag) == "image" and not v.startswith("data:") and v):
                external.append(v[:60])
    external += re.findall(r"@import\s+[^;]+|url\(\s*['\"]?(?:https?:)?//[^)]+", css_nc)
    images = [e for e in elements if local(e.tag) == "image"]
    scripts = [e for e in elements if local(e.tag) == "script"]
    has_audio = 'xmlns="urn:audio-mdct"' in raw
    smil = [e for e in elements if local(e.tag) in SMIL]
    css_anim = bool(re.search(r"@keyframes", css_nc))
    animated = bool(smil) or css_anim
    texts = [e for e in elements if local(e.tag) == "text"]

    # keyframes: defined vs used
    defined = set(re.findall(r"@keyframes\s+([\w-]+)", css_nc))
    inline_styles = " ".join(e.get("style") or "" for e in elements)
    body = re.sub(r"@keyframes\s+[\w-]+\s*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", css_nc) + " " + inline_styles
    used = set()
    for decl in re.findall(r"animation(?:-name)?\s*:\s*([^;}]+)", body):
        for part in decl.split(","):
            for tok in part.split():
                if tok in defined:
                    used.add(tok)
                elif re.fullmatch(r"kf_[\w-]+", tok):
                    errors.append(f"animation uses @keyframes {tok}, which is not defined")
    unused = sorted(defined - used)
    if unused:
        warns.append("@keyframes defined but never used: " + ", ".join(unused[:8]))

    # contract
    top = [e for e in root if local(e.tag) in SHAPES]
    if top:
        warns.append(f"{len(top)} shapes sit directly under <svg>; put each object in a named <g id=\"g-…\"> so it can be found and edited")
    groups = [e for e in elements if local(e.tag) == "g"]
    named = [g for g in groups if g.get("id")]
    if groups and len(named) < max(1, len(groups) // 3) and len(elements) > 12:
        warns.append(f"only {len(named)} of {len(groups)} groups have an id; name the objects")
    if animated and re.search(r"transform\s*:\s*(?:rotate|scale)", css_nc) and "transform-box" not in css_nc:
        warns.append("CSS rotate/scale without transform-box: the pivot defaults differ between browsers; set transform-box:view-box (or fill-box) with transform-origin")
    if re.search(r"\bd\s*:\s*path\(", css_nc):
        warns.append(
            "CSS d:path() morphing is used; Safari does not animate it. Fine for video export or Chrome/Firefox; otherwise swap shapes with opacity or use SMIL <animate attributeName=\"d\">")
    geometry = re.sub(r"<!\[CDATA\[.*?\]\]>|<style\b.*?</style>", "", raw, flags=re.S)
    long_num = len(re.findall(r"\d\.\d{4,}", geometry))
    if long_num > 40:
        warns.append(f"{long_num} numbers carry 4+ decimals; round coordinates to 1 or 2 decimals to keep the file readable")
    if images:
        warns.append(f"{len(images)} <image> element(s): raster inside the SVG defeats editability; redraw as shapes unless a photo is really needed")
    if any(local(e.tag) == "foreignObject" for e in elements):
        warns.append("<foreignObject> only works in browsers; it is dropped in img, office and most converters")
    fonts = set()
    for e in elements:
        fam = e.get("font-family") or ""
        m = re.search(r"font-family\s*:\s*([^;]+)", e.get("style") or "")
        for f in (fam + "," + (m.group(1) if m else "")).split(","):
            f = f.strip().strip("'\"")
            if f:
                fonts.add(f)
    for decl in re.findall(r"font-family\s*:\s*([^;}]+)", css_nc):
        fonts.update(f.strip().strip("'\"") for f in decl.split(",") if f.strip())
    named_fonts = sorted(f for f in fonts if f.lower() not in GENERIC)
    if texts and named_fonts and "@font-face" not in css_nc:
        generic_ok = any(f.lower() in GENERIC for f in fonts)
        (notes if generic_ok else warns).append("text uses named fonts (" + ", ".join(named_fonts[:5]) + "); widths shift where they are not installed" + ("" if generic_ok else "; end each font-family with a generic fallback such as sans-serif"))
    if texts and not fonts:
        warns.append("<text> without font-family renders in each viewer's default font; set one with a generic fallback")
    if scripts and not has_audio:
        warns.append("<script> present without a CodeAudio block; scripts limit where the file works, prefer CSS/SMIL")
    if has_audio:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        try:
            import codeaudio
            p = codeaudio.parse(codeaudio.find_audio_source(raw))
            notes.append(f"audio: {p['length'] / p['rate']:.2f}s at {p['rate']} Hz, format ok")
            if not any(s.get("id") == "codeaudio-player" for s in scripts) and not scripts:
                warns.append("audio block has no player script; add it with codeaudio.py attach")
        except Exception as e:  # noqa: BLE001
            errors.append(f"audio block invalid: {e}")

    # destination rules
    d = a.dest
    if external:
        (errors if d in ("img", "office") else warns).append("external resources (blocked in img/office, fragile elsewhere): " + ", ".join(external[:4]))
    if d == "img":
        if scripts:
            errors.append("scripts do not run inside <img>/background-image, so the sound will not play and nothing script-driven moves; embed inline or link to the file instead")
        if named_fonts:
            warns.append("as an image the SVG cannot load web fonts; only fonts installed on the viewer's device apply")
    if d == "office":
        if animated:
            errors.append("Office imports a still picture: animations are dropped (export a GIF/MP4 with render.py instead)")
        if scripts or has_audio:
            errors.append("Office ignores scripts and audio")
        if css.strip() or any(e.get("class") for e in elements):
            errors.append("Office does not apply <style> rules or classes; write fill/stroke/font as attributes on the elements")
        risky = sorted({local(e.tag) for e in elements} & {"filter", "mask", "pattern", "foreignObject", "symbol", "textPath"})
        if risky:
            warns.append("features Office renders unreliably: " + ", ".join(risky))
        if texts:
            notes.append("Office substitutes fonts it does not have; outline display lettering with text_to_path.py")
    if d == "print":
        if animated:
            warns.append("print captures one moment; choose it with render.py --at")
        if texts:
            notes.append("use render.py --pdf (fonts are embedded) or outline lettering with text_to_path.py")
    if d == "video" and not animated and not has_audio:
        warns.append("nothing is animated; render.py --video needs --duration for a still")

    kinds = {}
    for e in elements:
        kinds[local(e.tag)] = kinds.get(local(e.tag), 0) + 1
    summary = (f"{len(raw):,} bytes, {len(elements)} elements ({kinds.get('g', 0)} groups, {kinds.get('path', 0)} paths, "
               f"{len(texts)} text), {len(defined)} keyframes, {len(smil)} SMIL, dest={d}")
    for m in errors:
        print("ERROR ", m)
    for m in warns:
        print("WARN  ", m)
    for m in notes:
        print("NOTE  ", m)
    print(("FAIL  " if errors else "OK    ") + summary)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
