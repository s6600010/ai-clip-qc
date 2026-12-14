# Examples

Check a clip and keep the report + frames:

```bash
ai-clip-qc clip.mp4 --out qc/clip
```

Gate a publish pipeline on the verdict (exit code 1 = FAIL):

```bash
ai-clip-qc clip.mp4 --max-duration 60 --max-silence 1.5 || echo "fix the clip first"
```

Verify dialogue windows in a two-speaker clip from the JSON report —
`speech_windows` shows exactly where sound is, so you can confirm speaker
A's line ends before speaker B's begins, with a silence gap between:

```bash
ai-clip-qc dialogue.mp4 --window 0.25 --json | python3 -c \
  "import json,sys; r=json.load(sys.stdin); print(r['speech_windows']); print(r['silence_segments'])"
```
