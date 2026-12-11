#!/usr/bin/env python3
"""Render an SVG the way a browser shows it, so you can look before you hand it over.

  render.py in.svg -o out.png [--at 1.5]        one frame (static, or an animation frozen at a time)
  render.py in.svg --strip strip.png [--frames 6]   contact sheet of evenly spaced frames, time-labelled
  render.py in.svg --video out.mp4              .mp4 | .webm | .mov | .gif | a folder (PNG sequence)
  render.py in.svg --pdf out.pdf                vector PDF with fonts embedded (print)
  render.py in.svg --info                       size, timeline length, text-overflow check

Options: --scale 2 (pixel density), --transparent (keep alpha; .webm, .mov, PNG), --fps 30, --duration S.
The file's own <script> is removed for rendering; animation time is set from outside, frame by frame.
An embedded CodeAudio block is decoded and muxed into video output.
Needs Chrome/Chromium + playwright; video needs ffmpeg. Falls back to rsvg-convert for a plain static PNG.
"""
import argparse, json, math, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CHROME_PATHS = [os.environ.get("CHROME", ""), "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
                "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Chromium.app/Contents/MacOS/Chromium"]

SETUP_JS = """([w, h]) => {
  const s = document.documentElement;
  s.setAttribute('width', w); s.setAttribute('height', h);
  s.style.background = 'transparent';
}"""

INFO_JS = """() => {
  const s = document.documentElement, out = {end: 0, infinite: 0, css: 0, smil: 0, overflow: []};
  for (const a of document.getAnimations()) {
    out.css++;
    const t = a.effect.getComputedTiming();
    if (Number.isFinite(t.endTime)) out.end = Math.max(out.end, t.endTime / 1000);
    else { out.infinite++; out.end = Math.max(out.end, ((t.delay || 0) + (Number(t.duration) || 0)) / 1000); }
  }
  const clock = v => { if (!v) return NaN; const m = /^([\\d.]+)(ms|s|min|h)?$/.exec(v.trim()); if (!m) return NaN;
    return parseFloat(m[1]) * ({ms: .001, s: 1, min: 60, h: 3600}[m[2] || 's']); };
  for (const el of s.querySelectorAll('animate,animateTransform,animateMotion,set')) {
    out.smil++;
    const d = clock(el.getAttribute('dur')), b = clock((el.getAttribute('begin') || '0').split(';')[0]);
    if (el.getAttribute('repeatCount') === 'indefinite') out.infinite++;
    if (Number.isFinite(d)) out.end = Math.max(out.end, (Number.isFinite(b) ? b : 0) + d);
  }
  const box = s.getBoundingClientRect();
  for (const t of s.querySelectorAll('text')) {
    if (t.id === 'codeaudio-hint') continue;
    const r = t.getBoundingClientRect();
    if (r.width && (r.left < box.left - 1 || r.right > box.right + 1 || r.top < box.top - 1 || r.bottom > box.bottom + 1))
      out.overflow.push((t.textContent || '').trim().slice(0, 40));
  }
  return out;
}"""

SEEK_JS = """async t => {
  const s = document.documentElement;
  if (s.pauseAnimations) { s.pauseAnimations(); s.setCurrentTime(t); }
  for (const a of document.getAnimations()) { a.pause(); a.currentTime = t * 1000; }
  await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
}"""


def view_size(svg):
    m = re.search(r'<svg\b[^>]*?\bviewBox="\s*[-\d.eE]+[\s,]+[-\d.eE]+[\s,]+([\d.eE]+)[\s,]+([\d.eE]+)', svg, re.S)
    if m:
        return float(m.group(1)), float(m.group(2))
    w = re.search(r'<svg\b[^>]*?\bwidth="([\d.]+)', svg, re.S)
    h = re.search(r'<svg\b[^>]*?\bheight="([\d.]+)', svg, re.S)
    if w and h:
        return float(w.group(1)), float(h.group(1))
    sys.exit("error: the SVG has no viewBox (and no width/height); add viewBox before rendering")


def audio_seconds(svg):
    m = re.search(r'<audio\b[^>]*\bxmlns="urn:audio-mdct"[^>]*\bduration="([\d.]+)s"', svg)
    return float(m.group(1)) if m else 0.0


def launch(p):
    for path in CHROME_PATHS:
        if path and os.path.exists(path):
            return p.chromium.launch(executable_path=path, args=["--no-sandbox"])
    return p.chromium.launch(args=["--no-sandbox"])


def label(png_bytes, text):
    from PIL import Image, ImageDraw
    import io
    im = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    bg.alpha_composite(im)
    d = ImageDraw.Draw(bg)
    d.rectangle([0, 0, 8 + 7 * len(text), 16], fill=(0, 0, 0, 255))
    d.text((4, 2), text, fill=(255, 255, 255, 255))
    return bg.convert("RGB")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("svg")
    ap.add_argument("-o", "--output", help="PNG of one frame")
    ap.add_argument("--at", type=float, default=0.0, help="time in seconds for -o / --pdf")
    ap.add_argument("--strip", help="contact-sheet PNG of evenly spaced frames")
    ap.add_argument("--frames", type=int, default=6)
    ap.add_argument("--times", help="comma-separated seconds for --strip, instead of --frames")
    ap.add_argument("--video", help="out.mp4 | .webm | .mov | .gif | folder/")
    ap.add_argument("--pdf")
    ap.add_argument("--info", action="store_true")
    ap.add_argument("--fps", type=float, default=30)
    ap.add_argument("--duration", type=float, help="override the detected timeline length")
    ap.add_argument("--scale", type=float, default=2.0)
    ap.add_argument("--transparent", action="store_true")
    a = ap.parse_args()

    with open(a.svg, encoding="utf8") as f:
        raw = f.read()
    w, h = view_size(raw)
    clean = re.sub(r"<script\b.*?</script>", "", raw, flags=re.S)
    aud = audio_seconds(raw)

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        if a.output and shutil.which("rsvg-convert") and not (a.strip or a.video or a.pdf):
            subprocess.run(["rsvg-convert", "-z", str(a.scale), "-o", a.output, a.svg], check=True)
            print(f"{a.output}: static render via rsvg-convert (no playwright: animations, CSS d: and timing not applied)")
            return 0
        sys.exit("error: playwright + Chrome are needed for this render (pip install playwright)")

    tmpdir = tempfile.mkdtemp(prefix="svgrender")
    page_file = os.path.join(tmpdir, "scene.svg")
    with open(page_file, "w", encoding="utf8") as f:
        f.write(clean)
    try:
        with sync_playwright() as p:
            browser = launch(p)
            # viewport in whole CSS px; scale carries the pixel density
            vw, vh = max(1, round(w)), max(1, round(h))
            page = browser.new_page(viewport={"width": vw, "height": vh}, device_scale_factor=a.scale)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto("file://" + page_file)
            page.evaluate(SETUP_JS, [vw, vh])
            info = page.evaluate(INFO_JS)
            duration = a.duration if a.duration else max(info["end"], aud)
            report = {"viewBox": [w, h], "pixels": [round(vw * a.scale), round(vh * a.scale)],
                      "timeline_s": round(duration, 3), "audio_s": aud, "css_animations": info["css"],
                      "smil_animations": info["smil"], "looping": info["infinite"],
                      "text_outside_canvas": info["overflow"], "page_errors": errors}
            print(json.dumps(report, ensure_ascii=False))
            if info["overflow"]:
                print("warning: text runs outside the canvas: " + "; ".join(info["overflow"]), file=sys.stderr)
            if aud and info["end"] and abs(info["end"] - aud) > 0.25:
                print(f"warning: animation ends at {info['end']:.2f}s but audio lasts {aud:.2f}s", file=sys.stderr)

            def shot(t):
                page.evaluate(SEEK_JS, t)
                return page.screenshot(omit_background=a.transparent, type="png")

            if a.output:
                with open(a.output, "wb") as f:
                    f.write(shot(a.at))
                print(f"{a.output}: frame at {a.at:g}s")
            if a.pdf:
                page.evaluate(SEEK_JS, a.at)
                page.pdf(path=a.pdf, width=f"{vw}px", height=f"{vh}px", print_background=True, page_ranges="1")
                print(f"{a.pdf}: vector PDF, {vw}x{vh}px page")
            if a.strip:
                from PIL import Image
                if a.times:
                    times = [float(t) for t in a.times.split(",")]
                else:
                    n = max(2, a.frames)
                    times = [duration * i / (n - 1) for i in range(n)] if duration else [0.0]
                tiles = [label(shot(t), f"{t:.2f}s") for t in times]
                cols = min(len(tiles), 3 if len(tiles) > 4 else len(tiles))
                rows = math.ceil(len(tiles) / cols)
                tw, th = tiles[0].size
                k = min(1.0, 640 / tw)
                tw, th = round(tw * k), round(th * k)
                sheet = Image.new("RGB", (cols * tw + (cols + 1) * 6, rows * th + (rows + 1) * 6), (40, 40, 40))
                for i, t in enumerate(tiles):
                    sheet.paste(t.resize((tw, th)), (6 + (i % cols) * (tw + 6), 6 + (i // cols) * (th + 6)))
                sheet.save(a.strip)
                print(f"{a.strip}: {len(tiles)} frames at " + ", ".join(f"{t:.2f}s" for t in times))
            if a.video:
                if duration <= 0:
                    sys.exit("error: nothing moves and there is no audio; pass --duration to export a still as video")
                n = max(1, math.ceil(duration * a.fps))
                ext = os.path.splitext(a.video)[1].lower()
                if ext == "":
                    os.makedirs(a.video, exist_ok=True)
                    for i in range(n):
                        with open(os.path.join(a.video, f"frame_{i:05d}.png"), "wb") as f:
                            f.write(shot(i / a.fps))
                    print(f"{a.video}/: {n} PNG frames at {a.fps:g} fps")
                else:
                    if not shutil.which("ffmpeg"):
                        sys.exit("error: ffmpeg is needed for video output")
                    wav = None
                    if aud and ext != ".gif":
                        sys.path.insert(0, HERE)
                        import codeaudio
                        y, rate = codeaudio.decode(codeaudio.find_audio_source(raw))
                        wav = os.path.join(tmpdir, "audio.wav")
                        codeaudio.write_wav(wav, y, rate)
                    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", f"{a.fps:g}", "-c:v", "png", "-i", "-"]
                    if wav:
                        cmd += ["-i", wav]
                    even = "pad=ceil(iw/2)*2:ceil(ih/2)*2"
                    if ext == ".mp4":
                        cmd += ["-vf", even, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-movflags", "+faststart"]
                        cmd += ["-c:a", "aac", "-b:a", "128k"] if wav else []
                    elif ext == ".webm":
                        cmd += ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p" if a.transparent else "yuv420p", "-b:v", "0", "-crf", "28"]
                        cmd += ["-c:a", "libopus"] if wav else []
                    elif ext == ".mov":
                        cmd += ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le"]
                        cmd += ["-c:a", "pcm_s16le"] if wav else []
                    elif ext == ".gif":
                        cmd += ["-vf", "split[a][b];[a]palettegen[p];[b][p]paletteuse"]
                    else:
                        sys.exit(f"error: unknown video type {ext}; use .mp4, .webm, .mov, .gif or a folder")
                    cmd += [a.video]
                    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
                    for i in range(n):
                        proc.stdin.write(shot(i / a.fps))
                    proc.stdin.close()
                    if proc.wait():
                        sys.exit("error: ffmpeg failed")
                    print(f"{a.video}: {n} frames, {duration:.2f}s at {a.fps:g} fps" + (", with sound" if wav else "")
                          + (", alpha kept" if a.transparent and ext in (".webm", ".mov") else ""))
            browser.close()
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
