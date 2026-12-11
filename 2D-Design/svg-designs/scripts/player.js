/* CodeAudio player. Decodes the <metadata id="av-export-audio"> block (MDCT cosine
   coefficients + noise bands) to a waveform and keeps the SVG's CSS/SMIL animations
   on the audio clock. Click the picture to (re)start with sound. */
(() => {
  "use strict";
  const NS = "urn:audio-mdct";
  const BAND_HZ = [0, 150, 300, 500, 800, 1200, 1800, 2500, 3500, 4700, 6200];
  const me = document.currentScript;
  const svg = (me && (me.ownerSVGElement || (me.closest && me.closest("svg")))) || document.documentElement;
  const meta = svg.querySelector('metadata[id="av-export-audio"]');
  if (!meta) return;

  function decode(text) {
    const doc = new DOMParser().parseFromString(text, "image/svg+xml");
    const track = doc.getElementsByTagNameNS(NS, "audio")[0];
    if (!track) throw new Error("CodeAudio: no audio block");
    const rate = Number(track.getAttribute("rate"));
    const length = Number(track.getAttribute("samples"));
    const hop = Number((/-h(\d+)-/.exec(track.getAttribute("profile") || "") || [])[1]);
    const noiseGain = Number(track.getAttribute("noiseGain"));
    const peak = Number(track.getAttribute("peak"));
    if (!(rate > 0 && length > 0 && hop > 0)) throw new Error("CodeAudio: bad header");
    const frames = Math.ceil(length / hop) + 1;
    const frameOf = s => Math.round(parseFloat(s) * rate / hop);
    const coeff = new Int8Array(frames * hop);
    const gainDb = new Float64Array(frames);
    const [main, background] = track.children;
    for (const block of main.children) {
      const base = Number(block.getAttribute("gainDb"));
      for (const row of block.children) {
        const t = frameOf(row.getAttribute("at"));
        gainDb[t] = base + Number(row.getAttribute("gainOffsetDb"));
        for (const run of row.getAttribute("bins").split(" ")) {
          const [first, values] = run.split(":");
          values.split(",").forEach((v, i) => { coeff[t * hop + Number(first) + i] = Number(v); });
        }
      }
    }
    const edges = BAND_HZ.concat(rate / 2).map(hz => Math.max(0, Math.min(hop, Math.ceil(hz * 2 * hop / rate - 0.5))));
    const envelopes = Array.from(background.children, band => {
      const knots = band.getAttribute("knots").split(" ").map(k => { const [a, d] = k.split(":"); return [frameOf(a), Number(d)]; });
      const env = new Float64Array(frames);
      let i = 0;
      for (let t = 0; t < frames; t++) {
        while (i < knots.length - 2 && t > knots[i + 1][0]) i++;
        const [t0, d0] = knots[i], [t1, d1] = knots[Math.min(i + 1, knots.length - 1)];
        env[t] = t1 === t0 ? d0 : d0 + (d1 - d0) * (t - t0) / (t1 - t0);
      }
      return env;
    });
    // windowed cosine table: basis[k][j] = sin(pi(j+.5)/2N) cos(pi/N (j+.5+N/2)(k+.5))
    const width = 2 * hop;
    const basis = new Float32Array(hop * width);
    for (let k = 0; k < hop; k++) {
      const w = Math.PI * (k + 0.5) / hop;
      for (let j = 0; j < width; j++) {
        basis[k * width + j] = Math.sin(Math.PI * (j + 0.5) / width) * Math.cos(w * (j + 0.5 + hop / 2));
      }
    }
    const mix = new Float32Array(length + 3 * hop);
    const amp = new Float64Array(hop);
    let seed = 73421;
    for (let t = 0; t < frames; t++) {
      const scale = Math.pow(10, gainDb[t] / 20);
      for (let k = 0; k < hop; k++) {
        const q = coeff[t * hop + k];
        amp[k] = Math.sign(q) * scale * (q * q) / 81;
      }
      for (let b = 0; b < envelopes.length; b++) {
        const d = envelopes[b][t];
        const level = d <= -100 ? 0 : noiseGain * Math.pow(10, d / 20) * Math.sqrt(3);
        for (let k = edges[b]; k < edges[b + 1]; k++) {
          if (coeff[t * hop + k]) continue;
          seed ^= seed << 13; seed ^= seed >>> 17; seed ^= seed << 5;
          amp[k] = level * ((seed >>> 0) / 2147483648 - 1);
        }
      }
      const at = t * hop;
      for (let k = 0; k < hop; k++) {
        const a = amp[k];
        if (!a) continue;
        const row = k * width;
        for (let j = 0; j < width; j++) mix[at + j] += a * basis[row + j];
      }
    }
    const samples = mix.slice(hop, hop + length);
    let top = 0;
    for (let i = 0; i < length; i++) top = Math.max(top, Math.abs(samples[i]));
    if (peak && top > peak) for (let i = 0; i < length; i++) samples[i] *= peak / top;
    return { samples, rate, duration: length / rate };
  }

  function start() {
    let audio;
    try { audio = decode(meta.textContent); } catch (err) { console.error(err); return; }
    svg.codeAudio = audio;
    const loop = meta.getAttribute("data-loop") === "true";
    const animations = svg.getAnimations ? svg.getAnimations({ subtree: true }) : [];
    let total = audio.duration;
    for (const a of animations) {
      a.pause();
      const end = a.effect && a.effect.getComputedTiming().endTime;
      if (Number.isFinite(end)) total = Math.max(total, end / 1000);
    }
    if (svg.pauseAnimations) svg.pauseAnimations();

    let context, buffer, source = null, audioT0 = 0, wallT0 = performance.now(), raf = 0, hint = null;

    function seek(t) {
      if (svg.setCurrentTime) svg.setCurrentTime(t);
      for (const a of animations) a.currentTime = t * 1000;
      svg.setAttribute("data-playback-time", t.toFixed(3));
    }
    function tick() {
      const t = source ? context.currentTime - audioT0 : (performance.now() - wallT0) / 1000;
      if (t >= total) {
        seek(total);
        if (loop) play(Boolean(context && context.state === "running"));
        return;
      }
      seek(t);
      raf = requestAnimationFrame(tick);
    }
    function stopSource() {
      if (!source) return;
      source.onended = null;
      try { source.stop(); } catch (e) { /* already stopped */ }
      source = null;
    }
    function play(withSound) {
      cancelAnimationFrame(raf);
      stopSource();
      wallT0 = performance.now();
      if (withSound) {
        buffer = buffer || (() => { const b = context.createBuffer(1, audio.samples.length, audio.rate); b.copyToChannel(audio.samples, 0); return b; })();
        source = context.createBufferSource();
        source.buffer = buffer;
        source.connect(context.destination);
        const mine = source;
        source.onended = () => { if (source === mine) { source = null; wallT0 = performance.now() - audio.duration * 1000; } };
        audioT0 = context.currentTime;
        source.start();
        if (hint) { hint.remove(); hint = null; }
      }
      seek(0);
      raf = requestAnimationFrame(tick);
    }
    async function withSound() {
      try {
        const Ctx = window.AudioContext || window.webkitAudioContext;
        context = context || new Ctx();
        if (context.state !== "running") {
          await Promise.race([context.resume(), new Promise((_, no) => setTimeout(() => no(new Error("blocked")), 700))]);
        }
        return context.state === "running";
      } catch (e) { return false; }
    }
    function showHint() {
      if (hint || meta.getAttribute("data-hint") === "false") return;
      const box = svg.viewBox && svg.viewBox.baseVal && svg.viewBox.baseVal.width ? svg.viewBox.baseVal : { x: 0, y: 0, width: 512, height: 288 };
      const size = Math.max(box.height * 0.04, 6);
      hint = document.createElementNS("http://www.w3.org/2000/svg", "text");
      hint.setAttribute("id", "codeaudio-hint");
      hint.setAttribute("x", box.x + box.width - size * 0.6);
      hint.setAttribute("y", box.y + size * 1.4);
      hint.setAttribute("text-anchor", "end");
      hint.setAttribute("font-family", "sans-serif");
      hint.setAttribute("font-size", size);
      hint.setAttribute("fill", "#fff");
      hint.setAttribute("stroke", "#000");
      hint.setAttribute("stroke-opacity", "0.55");
      hint.setAttribute("stroke-width", size * 0.18);
      hint.setAttribute("paint-order", "stroke");
      hint.setAttribute("pointer-events", "none");
      hint.textContent = "▶ click for sound";
      svg.appendChild(hint);
    }

    svg.style.cursor = "pointer";
    svg.addEventListener("click", async () => play(await withSound()));
    play(false);                       // picture starts at once, silent
    withSound().then(ok => { if (ok) play(true); else showHint(); });
  }

  if (document.readyState === "complete") start();
  else window.addEventListener("load", start);
})();
