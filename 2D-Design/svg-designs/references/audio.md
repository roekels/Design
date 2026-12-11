# Audio: sound written as code (CodeAudio)

CodeAudio stores sound as text inside the SVG. The waveform is cut into overlapping windows (64 ms long, one every 32 ms at the default settings). For each window, one line lists the strongest frequency components:

```xml
<cosine at="0.96s" gainOffsetDb="0" bins="21:6 44:9 66:6"/>
```

`21:6` means frequency bin 21 with strength 6 on a scale of -9 to 9. Eleven `<band>` lines describe the quieter, noise-like remainder as loudness curves over time. A small script in the SVG turns these numbers back into sound in the browser and keeps the animation in step with it.

The format is the one Qwen-SVG published (profile `mdct-r16000-h512-q9-legacybg`). `codeaudio.py` was checked against the decoder in Qwen's sample file in both directions: it decodes their file to the same samples, and their decoder accepts what it encodes.

## What to expect

- **Quality is lo-fi by design.** It sounds like a narrow-band voice call: intelligible speech, recognisable tones and effects, no hi-fi music. Say so before the user expects studio sound.
- **Size**: roughly 3,000 to 4,500 characters per second of sound.
- **Length limit**: 90 s at 16 kHz, 60 s at 24 kHz. Keep clips under about 15 s; the file grows fast.
- **Never write the coefficients by hand.** Sound always comes from a real waveform through the encoder. Hand edits are for small changes afterwards (see below).
- **Sound needs script, so it only plays in the `browser` destination.** For everything else, export a video with `render.py --video`.

## Workflow

1. **Get a waveform** (WAV, MP3, anything ffmpeg reads):
   - A file from the user.
   - Speech or sound effects from a connected generator such as ElevenLabs, if the session has one and its output can be downloaded into the workspace. If it cannot be reached, ask the user to attach the audio.
   - Simple tones, beeps, horns, bells, noise: synthesise with numpy and save with `codeaudio.write_wav(path, samples, 16000)`. Sum a few sine partials with an attack and decay envelope; that is enough for cartoon sound effects.
2. **Encode**:
   ```
   python scripts/codeaudio.py encode voice.mp3 -o audio.xml
   ```
   It prints the exact duration, the size, and two fidelity numbers. The duration is rounded up to a multiple of the hop (32 ms). **Use that printed duration as the animation length `T`.**
3. **Find the timing** for captions, lip-sync and reactions:
   ```
   python scripts/codeaudio.py envelope audio.xml --fps 15
   ```
   prints loudness per frame and the sounding spans in seconds and in percent of `T`, ready to paste into keyframes.
4. **Author the scene** to that timeline (`animation.md`). Captions are `<text>` switched with opacity steps at the span boundaries. For a talking character, switch between a closed and one or two open mouth shapes following the loudness digits (0-2 closed, 3-6 small, 7-9 wide).
5. **Attach**:
   ```
   python scripts/codeaudio.py attach scene.svg audio.xml -o final.svg     # add --loop to repeat
   ```
   Keep `scene.svg` (no audio) as the file you edit; re-attach after changes. `attach` replaces any earlier audio.
6. **Check**: `validate.py final.svg`, then `render.py final.svg --strip check.png` (it warns if animation and audio lengths differ) and `render.py final.svg --video final.mp4` to produce a file whose sound can be heard anywhere.

For sound alone, `python scripts/codeaudio.py poster audio.xml -o sound.svg --title "…"` makes a playable waveform picture.

## Encoder settings

| Setting | Default | Effect |
|---|---|---|
| `--density N` | 10 | Most components kept per window. 6 is lean (about what Qwen's sample uses), 24 is rich. More means clearer tone and a bigger file. |
| `--reach DB` | 22 | Components quieter than this, relative to the window's loudest, go to the noise bands instead. |
| `--rate` | 16000 | 24000 adds brightness (frequencies up to 12 kHz) and costs more characters for bright sounds. Use for effects and music-like sounds; 16000 is right for speech. |
| `--noise-gain` | 0.5 | Level of the noise layer. Lower if the result hisses, raise toward 1 if it sounds hollow. |

Measured on a 4.4 s speech clip at 16 kHz: density 6 gave roughly 3,300 characters per second, density 24 roughly 4,200. Start with the default; raise density only if the user finds it too rough.

## How playback behaves

- The picture starts immediately and silently. Browsers refuse sound before a click, so the player shows "click for sound" in the top right corner; a click restarts picture and sound together. Tell the user to click.
- While playing, the audio clock drives every CSS and SMIL animation in that SVG, so picture and sound cannot drift.
- The audio lives in `<metadata id="av-export-audio">`, the player in `<script id="codeaudio-player">`. Both sit at the end of the file. `attach --no-hint` hides the hint; `--loop` repeats.
- Inline in an HTML page it works the same; as `<img>` it is silent.

## Editing sound by hand

Small, deliberate edits are fine and are the point of the format:

- **Louder or quieter passage**: change `gainDb` on a block (16 windows, about half a second). 6 dB is twice the amplitude.
- **One window**: change its `gainOffsetDb`.
- **Remove a tone**: delete its `bin:value` entries. The centre frequency of bin `k` is `(k + 0.5) x rate / (2 x hop)`; at the defaults that is `(k + 0.5) x 15.625 Hz`.
- **Strength is quadratic**: amplitude follows `(value/9)^2`, so 3 to 6 is four times the amplitude.
- **Trim or cut silence**: do it on the waveform and re-encode. Timestamps must stay on the 32 ms grid, blocks must start every 16 windows, and the header's `samples` and `duration` must agree, so structural edits by hand usually break the file.

After any hand edit run `python scripts/codeaudio.py check final.svg`. It applies every rule of the format and says which line is wrong. `decode` writes a WAV for listening.

## Format rules the checker enforces

- `rate` 16000 or 24000; hop one of 128, 192, 256, 384, 512, 576, 768, 1024, 1152, 1536, giving a whole number of milliseconds.
- `<cosine at>` on the hop grid, in increasing order, inside the right 16-window block.
- A run lists at most 16 consecutive bins and may not cross the bin boundaries at hop/16, hop/4 and hop/2.
- Values are integers from -9 to 9; block gain plus offset stays between -200 and 60 dB.
- Exactly 11 bands with fixed edges (150, 300, 500, 800, 1200, 1800, 2500, 3500, 4700, 6200 Hz); each band's knots start at `0s`, end on the last window, and increase in time.
