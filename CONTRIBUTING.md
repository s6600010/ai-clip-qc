# Contributing

Issues and pull requests are welcome.

- Bug reports: include the `report.json` (or the failing check line), your
  ffmpeg version, and if possible a short sample clip that reproduces it.
- New checks should come with a unit test. Core logic in `audio.py` and
  `checks.py` is stdlib-only; keep it that way so tests stay fast and
  ffmpeg-free.
- Run `pytest` before opening a PR.
