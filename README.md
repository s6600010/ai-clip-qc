# ai-clip-qc

Pre-publish quality control for AI-generated short videos.

AI video generators fail quietly: a frozen segment, a black flash, dialogue
that lands outside its time window, music that swallows the voice, a long
dead silence in the middle. `ai-clip-qc` checks a finished clip before you
publish it and gives you one report — frames to eyeball, audio levels per
half-second, silence gaps, black/freeze segments, and a pass / warn / fail
verdict per check.

No cloud, no API key, no dependencies beyond Python 3.10+ and `ffmpeg`.

## Quick start

```bash
pip install .
ai-clip-qc my-clip.mp4 --out qc/my-clip
```

That writes `qc/my-clip/report.md`, `report.json`, and `frames/` with evenly
spaced stills plus a tiled contact sheet, and prints the report.

```text
# QC report — my-clip.mp4

- Verdict: WARN
- Duration: 16.13s · 1080x1920 @ 30 fps · video h264 · audio aac

| Check | Result | Detail |
|---|---|---|
| duration | PASS | 16.13s |
| resolution | PASS | 1080x1920 @ 30 fps |
| audio_present | PASS | aac 2ch 48000Hz |
| clipping | PASS | peak -3.2 dBFS |
| loudness | PASS | loudest window RMS -14.1 dBFS |
| silence | WARN | 1 mid-clip silence gap(s) > 2.0s: 6.0-8.5s |
| black_frames | PASS | none detected |
| freeze_frames | PASS | none detected |
```

Exit code is `1` on FAIL, `0` otherwise, so it drops into a publishing
pipeline or a pre-upload hook.

## What it checks

- **Frames** — evenly spaced stills + contact sheet, so character drift,
  extra limbs, watermarks and stray text are visible at a glance.
- **Audio windows** — RMS and peak dBFS every 0.5s (configurable). The JSON
  report lists `speech_windows`: where sound actually is. For multi-speaker
  clips, verify each line lands only inside its assigned window and that a
  real silence gap separates speakers — measured from the audio track, not
  guessed from lip frames.
- **Silence gaps** — merged below-threshold segments; mid-clip gaps longer
  than `--max-silence` warn.
- **Clipping / loudness** — peak near 0 dBFS warns; a clip whose loudest
  window is still very quiet warns.
- **Black / freeze segments** — ffmpeg `blackdetect` + `freezedetect`.
- **Basics** — duration bounds, resolution floor, missing audio stream.

## Options

```text
ai-clip-qc INPUT [--out DIR] [--frames N] [--window SECONDS]
                 [--silence-db DBFS] [--min-duration S] [--max-duration S]
                 [--max-silence S] [--no-audio-ok] [--no-scan] [--json]
```

Run `ai-clip-qc --help` for details. `--json` prints the full machine-readable
report (including every audio window) for scripting.

## Why this exists

This tool grew out of a daily AI short-video workflow where every clip is
self-checked before publishing: extract frames and look at them, measure the
audio track window by window, and only ship when nothing is broken. Those
checks were a pile of one-off ffmpeg commands; this packages them into one
repeatable gate.

## Development

```bash
pip install -e . pytest
pytest
```

Core audio/check logic is stdlib-only and unit-tested with synthetic WAVs;
ffmpeg is only needed for probing, decoding and frame extraction.

## License

MIT — see [LICENSE](LICENSE).
