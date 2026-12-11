#!/usr/bin/env python3
"""CodeAudio: sound stored as readable code inside an SVG.

Format (Qwen-SVG "mdct-r<rate>-h<hop>-q9-legacybg" profile, verified against
the decoder shipped in Qwen's published sample):

  <audio xmlns="urn:audio-mdct" profile=... rate=... samples=... duration=... noiseGain=... peak=...>
    <g id="mdct-main">
      <g at="0s" gainDb="-32">                       block of 16 frames, base gain in dB
        <cosine at="0.032s" gainOffsetDb="3" bins="18:-7 37:-6,-8"/>   one MDCT frame
    <g id="stochastic-background">
      <band lo="0" hi="10" knots="0s:-57 0.864s:-62 ..."/>            11 noise envelopes

Subcommands:
  encode  IN.(wav|mp3|...) -o audio.xml      waveform -> audio block
  decode  IN.(svg|xml)     -o out.wav        audio block -> waveform
  attach  scene.svg audio.xml -o out.svg     embed audio + player into a scene
  poster  audio.xml -o out.svg               standalone playable waveform SVG
  check   IN.(svg|xml)                       strict format check + stats
  envelope IN.(svg|xml) [--fps 15]           loudness per animation frame, for lip-sync and timing
"""
import argparse, math, os, re, shutil, subprocess, sys, tempfile, wave
from fractions import Fraction
import xml.etree.ElementTree as ET
import numpy as np

SVG_NS = "http://www.w3.org/2000/svg"
NS = "urn:audio-mdct"
HOPS = {128, 192, 256, 384, 512, 576, 768, 1024, 1152, 1536}
RATES = {16000, 24000}
BAND_HZ = [0, 150, 300, 500, 800, 1200, 1800, 2500, 3500, 4700, 6200]
META_ID = "av-export-audio"
HERE = os.path.dirname(os.path.abspath(__file__))


class FormatError(ValueError):
    pass


# ---------------------------------------------------------------- helpers
def band_edges(rate, hop):
    return [max(0, min(hop, math.ceil(hz * 2 * hop / rate - 0.5))) for hz in BAND_HZ + [rate / 2]]


def run_limits(hop):
    return [hop // 16, hop // 4, hop // 2, hop]


_BASIS = {}


def basis(hop):
    """2*hop x hop matrix of sine-windowed MDCT cosines (paper Eq. 2)."""
    if hop not in _BASIS:
        j = np.arange(2 * hop)[:, None]
        k = np.arange(hop)[None, :]
        w = np.sin(np.pi * (j + 0.5) / (2 * hop))
        _BASIS[hop] = w * np.cos(np.pi / hop * (j + 0.5 + hop / 2) * (k + 0.5))
    return _BASIS[hop]


def fmt_time(samples, rate):
    f = Fraction(samples, rate)
    scaled = f * 10**7
    if scaled.denominator != 1:
        raise FormatError(f"{samples}/{rate} s is not a finite decimal; pick a hop that gives whole milliseconds")
    s = f"{scaled.numerator // 10**7}.{scaled.numerator % 10**7:07d}".rstrip("0").rstrip(".")
    return s + "s"


def parse_time(value, rate, hop, frame_count):
    if not re.fullmatch(r"(?:0|[1-9]\d*)(?:\.\d{1,7})?s", value or ""):
        raise FormatError(f"bad timestamp {value!r}")
    num = Fraction(value[:-1]) * rate
    frame = num / hop
    if frame.denominator != 1 or frame >= frame_count:
        raise FormatError(f"timestamp {value} is off the {hop}-sample hop grid or past the end")
    return int(frame)


def integer(value, lo, hi, what):
    if value is None or not re.fullmatch(r"-?(?:0|[1-9]\d*)", value) or not lo <= int(value) <= hi:
        raise FormatError(f"{what}: {value!r} is not an integer in [{lo},{hi}]")
    return int(value)


def find_audio_source(text):
    """Return the audio document: bare block, or the CDATA inside <metadata id=av-export-audio>."""
    m = re.search(r'<metadata\b[^>]*\bid="%s"[^>]*>\s*<!\[CDATA\[(.*?)\]\]>\s*</metadata>' % META_ID, text, re.S)
    if m:
        return m.group(1)
    if f'xmlns="{NS}"' in text:
        return text
    return None


# ---------------------------------------------------------------- decode
def parse(source):
    """Strictly parse an audio block. Mirrors every check the reference decoder makes."""
    try:
        root = ET.fromstring(source)
    except ET.ParseError as e:
        raise FormatError(f"not well-formed XML: {e}")
    if root.tag != f"{{{SVG_NS}}}svg":
        raise FormatError("audio block must be wrapped in an <svg> root")
    tracks = list(root.iter(f"{{{NS}}}audio"))
    if len(tracks) != 1:
        raise FormatError(f"expected exactly one <audio xmlns='{NS}'>, found {len(tracks)}")
    a = tracks[0]
    rate = integer(a.get("rate"), 16000, 24000, "rate")
    length = integer(a.get("samples"), 1, 1_440_000, "samples")
    profile = a.get("profile") or ""
    m = re.fullmatch(r"mdct-r(16000|24000)-h(\d+)-q9-legacybg", profile)
    if not m or int(m.group(1)) != rate or rate not in RATES or int(m.group(2)) not in HOPS:
        raise FormatError(f"unsupported profile {profile!r} for rate {rate}")
    hop = int(m.group(2))
    dur = a.get("duration") or ""
    if not re.fullmatch(r"(?:0|[1-9]\d*)(?:\.\d+)?s", dur) or abs(float(dur[:-1]) * rate - length) > 0.002:
        raise FormatError(f"duration {dur!r} does not match samples/rate")
    try:
        noise_gain = float(a.get("noiseGain"))
        peak = float(a.get("peak"))
    except (TypeError, ValueError):
        raise FormatError("noiseGain and peak are required numbers")
    if not 0 <= noise_gain <= 2 or peak not in (0, 0.99):
        raise FormatError("noiseGain must be 0..2 and peak must be 0 or 0.99")
    kids = list(a)
    if len(kids) != 2 or kids[0].get("id") != "mdct-main" or kids[1].get("id") != "stochastic-background":
        raise FormatError("audio needs exactly two layers: g#mdct-main then g#stochastic-background")
    fc = math.ceil(length / hop) + 1
    bins = np.zeros((fc, hop), dtype=np.int16)
    gains = np.zeros(fc, dtype=np.int32)
    limits = run_limits(hop)
    prior_block, prior_frame = -1, -1
    for seg in kids[0]:
        start = parse_time(seg.get("at"), rate, hop, fc)
        base = integer(seg.get("gainDb"), -200, 60, "gainDb")
        if seg.tag != f"{{{NS}}}g" or start % 16 or start <= prior_block:
            raise FormatError(f"block at {seg.get('at')} must start on a 16-frame boundary, in order")
        prior_block = start
        for row in seg:
            t = parse_time(row.get("at"), rate, hop, fc)
            g = base + integer(row.get("gainOffsetDb"), -260, 260, "gainOffsetDb")
            if row.tag != f"{{{NS}}}cosine" or not start <= t < start + 16 or t <= prior_frame or not -200 <= g <= 60:
                raise FormatError(f"cosine at {row.get('at')} is outside its block, out of order, or gain out of range")
            prior_frame = t
            gains[t] = g
            nxt = 0
            for chunk in (row.get("bins") or "").split(" "):
                if not re.fullmatch(r"\d+:-?\d+(?:,-?\d+)*", chunk):
                    raise FormatError(f"bad bin run {chunk!r} at {row.get('at')}")
                idx, enc = chunk.split(":")
                first = integer(idx, nxt, hop - 1, "bin index")
                vals = enc.split(",")
                nxt = first + len(vals)
                if len(vals) > 16 or nxt > next(e for e in limits if e > first):
                    raise FormatError(f"run {chunk!r} at {row.get('at')} is longer than 16 or crosses a run boundary {limits}")
                for o, v in enumerate(vals):
                    bins[t, first + o] = integer(v, -9, 9, "coefficient")
    edges = band_edges(rate, hop)
    bands = list(kids[1])
    if len(bands) != len(edges) - 1:
        raise FormatError(f"expected {len(edges) - 1} bands, found {len(bands)}")
    noise = np.zeros((len(bands), fc))
    for i, b in enumerate(bands):
        if b.tag != f"{{{NS}}}band" or integer(b.get("lo"), 0, hop, "lo") != edges[i] or integer(b.get("hi"), 0, hop, "hi") != edges[i + 1]:
            raise FormatError(f"band {i} must be lo={edges[i]} hi={edges[i + 1]}")
        knots = []
        for pair in (b.get("knots") or "").split(" "):
            parts = pair.split(":")
            if len(parts) != 2:
                raise FormatError(f"bad knot {pair!r}")
            knots.append((parse_time(parts[0], rate, hop, fc), integer(parts[1], -120, 10, "knot dB")))
        if knots[0][0] != 0 or knots[-1][0] != fc - 1 or any(knots[n][0] <= knots[n - 1][0] for n in range(1, len(knots))):
            raise FormatError(f"band {i} knots must run from 0s to the last frame, strictly increasing")
        noise[i] = np.interp(np.arange(fc), [k[0] for k in knots], [k[1] for k in knots])
    return dict(rate=rate, length=length, hop=hop, fc=fc, bins=bins, gains=gains, edges=edges,
                noise=noise, noise_gain=noise_gain, peak=peak)


def synthesize(p, with_noise=True):
    hop, fc, bins = p["hop"], p["fc"], p["bins"]
    B = basis(hop)
    mix = np.zeros(p["length"] + 3 * hop)
    seed, M = 73421, 0xFFFFFFFF
    edges = p["edges"]
    for t in range(fc):
        q = bins[t].astype(float)
        amp = np.sign(q) * 10 ** (p["gains"][t] / 20) * (np.abs(q) / 9) ** 2
        for b in range(len(edges) - 1):
            g = p["noise"][b, t]
            a = 0.0 if g <= -100 else p["noise_gain"] * 10 ** (g / 20) * math.sqrt(3)
            for k in range(edges[b], edges[b + 1]):
                if bins[t, k]:
                    continue
                seed ^= (seed << 13) & M
                seed ^= seed >> 17
                seed ^= (seed << 5) & M
                if with_noise:
                    amp[k] = a * (seed / 2147483648 - 1)
        mix[t * hop:t * hop + 2 * hop] += B @ amp
    y = mix[hop:hop + p["length"]]
    pk = np.abs(y).max() if len(y) else 0
    if p["peak"] and pk > p["peak"]:
        y = y * (p["peak"] / pk)
    return y


def decode(source, with_noise=True):
    p = parse(source)
    return synthesize(p, with_noise), p["rate"]


# ---------------------------------------------------------------- wav io
def read_audio(path, rate):
    """Read any audio file as mono float at `rate`. Uses ffmpeg when present."""
    if shutil.which("ffmpeg"):
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            out = tmp.name
        try:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-ac", "1", "-ar", str(rate),
                            "-acodec", "pcm_s16le", out], check=True)
            return _read_wav(out)[0]
        finally:
            os.unlink(out)
    x, r = _read_wav(path)
    if r != rate:
        n = int(round(len(x) * rate / r))
        x = np.interp(np.arange(n) * r / rate, np.arange(len(x)), x)
        print(f"note: no ffmpeg, resampled {r} -> {rate} Hz by linear interpolation", file=sys.stderr)
    return x


def _read_wav(path):
    with wave.open(path, "rb") as w:
        n, ch, sw, r = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
        raw = w.readframes(n)
    if sw == 1:
        x = (np.frombuffer(raw, np.uint8).astype(float) - 128) / 128
    elif sw == 2:
        x = np.frombuffer(raw, "<i2").astype(float) / 32768
    elif sw == 3:
        b = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(np.int32)
        x = ((b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)) << 8 >> 8).astype(float) / 8388608
    else:
        x = np.frombuffer(raw, "<i4").astype(float) / 2147483648
    return x.reshape(-1, ch).mean(axis=1), r


def write_wav(path, y, rate):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())


# ---------------------------------------------------------------- encode
def _simplify(values, tol):
    """Piecewise-linear knots (index, int dB) within `tol` dB of the per-frame envelope."""
    n = len(values)
    keep = np.zeros(n, bool)
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        xs = np.arange(a + 1, b)
        line = values[a] + (values[b] - values[a]) * (xs - a) / (b - a)
        d = np.abs(values[a + 1:b] - line)
        i = int(d.argmax())
        if d[i] > tol:
            m = a + 1 + i
            keep[m] = True
            stack += [(a, m), (m, b)]
    return [(int(i), int(values[i])) for i in np.nonzero(keep)[0]]


def encode(x, rate=16000, hop=512, density=10, reach_db=22.0, floor_db=-46.0, noise_gain=0.5, knot_tol=6.0):
    """Waveform -> audio block.

    density   max coefficients kept per frame (the paper's sample averages ~7)
    reach_db  keep coefficients within this many dB of the frame's loudest one
    floor_db  frames quieter than this (relative to the loudest frame) get no <cosine> row
    """
    if rate not in RATES or hop not in HOPS:
        raise FormatError(f"rate must be one of {sorted(RATES)} and hop one of {sorted(HOPS)}")
    fmt_time(hop, rate)  # raises unless the hop is a whole decimal duration
    x = np.asarray(x, float)
    length = max(hop, math.ceil(len(x) / hop) * hop)
    if length > 1_440_000:
        raise FormatError(f"too long: {length / rate:.1f}s; the format allows at most {1_440_000 / rate:.0f}s at {rate} Hz")
    fc = length // hop + 1
    xp = np.concatenate([np.zeros(hop), x, np.zeros(length - len(x) + 2 * hop)])
    B = basis(hop)
    C = np.stack([(2 / hop) * (B.T @ xp[t * hop:t * hop + 2 * hop]) for t in range(fc)])
    mag = np.abs(C)
    top = mag.max()
    if top <= 0:
        raise FormatError("input is silent")
    Q = np.zeros((fc, hop), np.int16)
    gains = {}
    for t in range(fc):
        pk = mag[t].max()
        if pk < top * 10 ** (floor_db / 20):
            continue
        order = np.argsort(-mag[t])[:density]
        sel = order[mag[t, order] >= pk * 10 ** (-reach_db / 20)]
        g0 = math.ceil(20 * math.log10(pk))
        best = None
        for g in range(g0 - 1, g0 + 4):
            G = 10 ** (g / 20)
            q = np.round(9 * np.sqrt(np.minimum(mag[t, sel] / G, 1.0)))
            err = float(((mag[t, sel] - G * (q / 9) ** 2) ** 2).sum())
            if best is None or err < best[0]:
                best = (err, g, q)
        _, g, q = best
        g = max(-200, min(60, g))
        q = (np.sign(C[t, sel]) * q).astype(np.int16)
        if not q.any():
            continue
        Q[t, sel] = q
        gains[t] = g
    edges = band_edges(rate, hop)
    limits = run_limits(hop)
    out = [f'<svg xmlns="{SVG_NS}" viewBox="0 0 600 160"><g id="audio-sound" data-language="und"><metadata>'
           f'<audio xmlns="{NS}" profile="mdct-r{rate}-h{hop}-q9-legacybg" rate="{rate}" samples="{length}" '
           f'duration="{fmt_time(length, rate)}" noiseGain="{noise_gain:g}" peak="0.99"><g id="mdct-main">']
    for start in range(0, fc, 16):
        rows = [t for t in range(start, min(start + 16, fc)) if t in gains]
        if not rows:
            continue
        base = int(round(sum(gains[t] for t in rows) / len(rows)))
        out.append(f'<g at="{fmt_time(start * hop, rate)}" gainDb="{base}">')
        for t in rows:
            runs, cur, first = [], [], 0
            for k in np.nonzero(Q[t])[0]:
                k = int(k)
                if cur:
                    gap = k - (first + len(cur))
                    limit = next(e for e in limits if e > first)
                    if gap <= 1 and len(cur) + gap + 1 <= 16 and k < limit:
                        cur += [0] * gap + [int(Q[t, k])]
                        continue
                    runs.append(f"{first}:{','.join(map(str, cur))}")
                first, cur = k, [int(Q[t, k])]
            runs.append(f"{first}:{','.join(map(str, cur))}")
            out.append(f'<cosine at="{fmt_time(t * hop, rate)}" gainOffsetDb="{gains[t] - base}" bins="{" ".join(runs)}"/>')
        out.append("</g>")
    out.append('</g><g id="stochastic-background">')
    resid = np.where(Q == 0, C, 0.0)
    for b in range(len(edges) - 1):
        lo, hi = edges[b], edges[b + 1]
        free = (Q[:, lo:hi] == 0).sum(axis=1)
        e = np.sqrt((resid[:, lo:hi] ** 2).sum(axis=1) / np.maximum(free, 1))
        db = np.where((free > 0) & (e > 0), 20 * np.log10(np.maximum(e, 1e-12)), -120.0)
        db = np.clip(np.round(db), -120, 10)
        knots = _simplify(db, knot_tol)
        out.append(f'<band lo="{lo}" hi="{hi}" knots="' +
                   " ".join(f"{fmt_time(i * hop, rate)}:{v}" for i, v in knots) + '"/>')
    out.append("</g></audio></metadata></g></svg>")
    return "".join(out)


def quality(x, y, rate, hop=512):
    """Rough fidelity numbers: waveform SNR and mean log-spectral distance (dB) per band-frame."""
    n = min(len(x), len(y))
    x, y = x[:n], y[:n]
    snr = 10 * math.log10((x ** 2).sum() / max(((x - y) ** 2).sum(), 1e-20))
    B = basis(hop)
    def spec(s):
        fr = [np.abs(B.T @ s[i:i + 2 * hop]) for i in range(0, n - 2 * hop, hop)]
        e = np.array(fr) ** 2
        ed = band_edges(rate, hop)
        return 10 * np.log10(np.stack([e[:, ed[i]:ed[i + 1]].sum(axis=1) for i in range(len(ed) - 1)]) + 1e-10)
    sx, sy = spec(x), spec(y)
    live = sx > sx.max() - 50
    return snr, float(np.abs(sx - sy)[live].mean())


# ---------------------------------------------------------------- embed
def player_js():
    with open(os.path.join(HERE, "player.js"), encoding="utf8") as f:
        return f.read()


def strip_audio(svg):
    svg = re.sub(r'\s*<metadata\b[^>]*\bid="%s".*?</metadata>' % META_ID, "", svg, flags=re.S)
    return re.sub(r'\s*<script\b[^>]*\bid="codeaudio-player".*?</script>', "", svg, flags=re.S)


def attach(scene, audio, loop=False, hint=True):
    parse(audio)
    scene = strip_audio(scene)
    i = scene.rfind("</svg>")
    if i < 0:
        raise FormatError("scene has no closing </svg>")
    opts = f' data-loop="{"true" if loop else "false"}" data-hint="{"true" if hint else "false"}"'
    block = (f'\n<metadata id="{META_ID}"{opts}><![CDATA[{audio}]]></metadata>\n'
             f'<script id="codeaudio-player"><![CDATA[\n{player_js()}\n]]></script>\n')
    return scene[:i] + block + scene[i:]


def poster(audio, title=""):
    """Standalone playable SVG: the decoded waveform drawn as a path, with a moving playhead."""
    y, rate = decode(audio)
    dur = len(y) / rate
    W, H, cols = 600, 160, 280
    step = max(1, len(y) // cols)
    env = [(y[i:i + step].min(), y[i:i + step].max()) for i in range(0, len(y) - step + 1, step)]
    sx = (W - 40) / max(len(env) - 1, 1)
    up = " ".join(f"L{20 + i * sx:.1f} {80 - hi * 60:.1f}" for i, (lo, hi) in enumerate(env))
    down = " ".join(f"L{20 + i * sx:.1f} {80 - lo * 60:.1f}" for i, (lo, hi) in reversed(list(enumerate(env))))
    esc = title.replace("&", "&amp;").replace("<", "&lt;")
    scene = (f'<svg xmlns="{SVG_NS}" viewBox="0 0 {W} {H}" width="{W}" height="{H}">'
             f'<style>.playhead{{animation:kf_playhead {dur:g}s linear 1 both}}'
             f'@keyframes kf_playhead{{from{{transform:translate(0px,0px)}}to{{transform:translate({W - 40}px,0px)}}}}</style>'
             f'<g id="g-backdrop"><rect width="{W}" height="{H}" rx="12" fill="#14181f"/></g>'
             f'<g id="g-waveform"><path d="M20 80 {up} {down} Z" fill="#7fd1c7"/></g>'
             f'<g id="g-playhead"><path class="playhead" d="M20 14V146" stroke="#ffd166" stroke-width="2"/></g>'
             f'<g id="g-caption"><text x="20" y="152" font-family="sans-serif" font-size="11" fill="#8a93a3">{esc}</text></g>'
             f'</svg>')
    return attach(scene, audio)


# ---------------------------------------------------------------- cli
def _load_audio_doc(path):
    with open(path, encoding="utf8") as f:
        src = find_audio_source(f.read())
    if src is None:
        raise FormatError(f"{path}: no CodeAudio block found")
    return src


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("encode", help="audio file -> CodeAudio block")
    e.add_argument("input"); e.add_argument("-o", "--output", required=True)
    e.add_argument("--rate", type=int, default=16000, choices=sorted(RATES))
    e.add_argument("--hop", type=int, default=None, help="default 512 at 16 kHz, 768 at 24 kHz (32 ms)")
    e.add_argument("--density", type=int, default=10, help="max coefficients per frame (lean 6, default 10, rich 24)")
    e.add_argument("--reach", type=float, default=22.0, help="keep coefficients within this many dB of the frame peak")
    e.add_argument("--noise-gain", type=float, default=0.5)
    d = sub.add_parser("decode", help="CodeAudio block or SVG -> wav")
    d.add_argument("input"); d.add_argument("-o", "--output", required=True)
    a = sub.add_parser("attach", help="embed audio + player into a scene SVG")
    a.add_argument("scene"); a.add_argument("audio"); a.add_argument("-o", "--output", required=True)
    a.add_argument("--loop", action="store_true"); a.add_argument("--no-hint", action="store_true")
    p = sub.add_parser("poster", help="standalone playable waveform SVG")
    p.add_argument("audio"); p.add_argument("-o", "--output", required=True); p.add_argument("--title", default="")
    c = sub.add_parser("check", help="strict format check + stats")
    c.add_argument("input")
    v = sub.add_parser("envelope", help="loudness per animation frame (0-9), for lip-sync")
    v.add_argument("input"); v.add_argument("--fps", type=float, default=15)
    args = ap.parse_args(argv)
    try:
        if args.cmd == "encode":
            hop = args.hop or (512 if args.rate == 16000 else 768)
            x = read_audio(args.input, args.rate)
            doc = encode(x, args.rate, hop, args.density, args.reach, noise_gain=args.noise_gain)
            y, _ = decode(doc)
            snr, lsd = quality(np.pad(x, (0, max(0, len(y) - len(x)))), y, args.rate, hop)
            with open(args.output, "w", encoding="utf8") as f:
                f.write(doc)
            secs = len(y) / args.rate
            print(f"{args.output}: {secs:.2f}s, {doc.count('<cosine')} rows, {len(doc)} chars "
                  f"({len(doc) / secs:.0f}/s), SNR {snr:.1f} dB, band error {lsd:.1f} dB")
        elif args.cmd == "decode":
            y, rate = decode(_load_audio_doc(args.input))
            write_wav(args.output, y, rate)
            print(f"{args.output}: {len(y) / rate:.2f}s at {rate} Hz")
        elif args.cmd == "attach":
            with open(args.scene, encoding="utf8") as f:
                scene = f.read()
            out = attach(scene, _load_audio_doc(args.audio), args.loop, not args.no_hint)
            with open(args.output, "w", encoding="utf8") as f:
                f.write(out)
            print(f"{args.output}: {len(out)} chars")
        elif args.cmd == "poster":
            out = poster(_load_audio_doc(args.audio), args.title)
            with open(args.output, "w", encoding="utf8") as f:
                f.write(out)
            print(f"{args.output}: {len(out)} chars")
        elif args.cmd == "envelope":
            y, rate = decode(_load_audio_doc(args.input))
            n = max(1, int(round(rate / args.fps)))
            rms = np.array([np.sqrt((y[i:i + n] ** 2).mean()) for i in range(0, len(y), n)])
            lvl = np.clip(np.round(9 + 20 * np.log10(np.maximum(rms, 1e-9) / rms.max()) / 4), 0, 9).astype(int)
            total = len(y) / rate
            print(f"# {total:.3f}s, one digit per 1/{args.fps:g}s; 9 = loudest, 0 = 36+ dB quieter (treat 0-2 as silence)")
            for i in range(0, len(lvl), int(args.fps)):
                print(f"{i / args.fps:6.2f}s  " + "".join(map(str, lvl[i:i + int(args.fps)])))
            loud = lvl >= 3
            spans, start = [], None
            for i, on in enumerate(list(loud) + [False]):
                if on and start is None:
                    start = i
                elif not on and start is not None:
                    spans.append((start / args.fps, i / args.fps)); start = None
            print("# sounding spans: " + ", ".join(f"{a:.2f}-{b:.2f}s ({a / total * 100:.2f}%-{b / total * 100:.2f}%)" for a, b in spans))
        elif args.cmd == "check":
            src = _load_audio_doc(args.input)
            p = parse(src)
            nz = int((p["bins"] != 0).sum())
            rows = int((p["bins"] != 0).any(axis=1).sum())
            secs = p["length"] / p["rate"]
            print(f"ok: {secs:.3f}s at {p['rate']} Hz, hop {p['hop']}, {rows} cosine rows, {nz} coefficients "
                  f"({nz / max(rows, 1):.1f}/row), {len(src)} chars ({len(src) / secs:.0f}/s)")
    except FormatError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
