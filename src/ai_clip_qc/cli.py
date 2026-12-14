"""ai-clip-qc command line: one clip in, a QC report out."""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile

from . import __version__
from .audio import read_wav_windows, silence_segments, speech_windows
from .checks import evaluate, verdict
from .probe import ToolError, decode_audio_wav, extract_frames, probe, scan_black_freeze

ICON = {"pass": "PASS", "warn": "WARN", "fail": "FAIL"}


def build_report(args: argparse.Namespace) -> dict:
    info = probe(args.input)
    windows = []
    silence: list[dict] = []
    if info["has_audio"]:
        with tempfile.TemporaryDirectory() as tmp:
            wav = decode_audio_wav(args.input, os.path.join(tmp, "audio.wav"))
            windows = read_wav_windows(wav, window_s=args.window)
        silence = silence_segments(windows, threshold_dbfs=args.silence_db)
    scan = {"black_segments": [], "freeze_segments": []} if args.no_scan else scan_black_freeze(args.input)
    checks = evaluate(
        info, windows, silence, scan,
        min_duration_s=args.min_duration,
        max_duration_s=args.max_duration,
        max_silence_s=args.max_silence,
        expect_audio=not args.no_audio_ok,
    )
    frames: list[str] = []
    if args.out:
        frames = extract_frames(args.input, os.path.join(args.out, "frames"),
                                args.frames, info["duration_s"])
    return {
        "tool": "ai-clip-qc",
        "version": __version__,
        "input": info,
        "verdict": verdict(checks),
        "checks": checks,
        "audio_windows": [w.to_dict() for w in windows],
        "silence_segments": silence,
        "speech_windows": speech_windows(windows, threshold_dbfs=args.silence_db),
        "black_segments": scan["black_segments"],
        "freeze_segments": scan["freeze_segments"],
        "frames": frames,
    }


def render_markdown(report: dict) -> str:
    info = report["input"]
    lines = [
        f"# QC report — {os.path.basename(info['path'])}",
        "",
        f"- Verdict: **{report['verdict'].upper()}**",
        f"- Duration: {info['duration_s']:.2f}s · {info['width']}x{info['height']} "
        f"@ {info['fps']} fps · video {info['video_codec']} · "
        f"audio {info['audio_codec'] or 'none'}",
        "",
        "| Check | Result | Detail |",
        "|---|---|---|",
    ]
    for c in report["checks"]:
        lines.append(f"| {c['name']} | {ICON[c['status']]} | {c['detail']} |")
    if report["silence_segments"]:
        lines += ["", "## Silence segments", ""]
        for s in report["silence_segments"]:
            lines.append(f"- {s['start_s']:.2f}s – {s['end_s']:.2f}s ({s['duration_s']:.2f}s)")
    if report["frames"]:
        lines += ["", "## Frames", ""]
        for f in report["frames"]:
            lines.append(f"- `{f}`")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ai-clip-qc",
        description="Pre-publish QC for AI-generated short videos: frame contact "
                    "sheet, per-window audio levels, silence gaps, black/freeze "
                    "segments, and a pass/warn/fail report.",
    )
    parser.add_argument("input", help="video file to check")
    parser.add_argument("--out", help="output directory for report + frames")
    parser.add_argument("--frames", type=int, default=8, help="frames to extract (default 8)")
    parser.add_argument("--window", type=float, default=0.5, help="audio window seconds (default 0.5)")
    parser.add_argument("--silence-db", type=float, default=-45.0,
                        help="silence threshold dBFS RMS (default -45)")
    parser.add_argument("--min-duration", type=float, default=1.0)
    parser.add_argument("--max-duration", type=float, default=None)
    parser.add_argument("--max-silence", type=float, default=2.0,
                        help="longest acceptable silence gap seconds (default 2)")
    parser.add_argument("--no-audio-ok", action="store_true",
                        help="do not fail when the clip has no audio")
    parser.add_argument("--no-scan", action="store_true",
                        help="skip black/freeze scan (faster)")
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    parser.add_argument("--version", action="version", version=f"ai-clip-qc {__version__}")
    args = parser.parse_args(argv)

    if not os.path.isfile(args.input):
        print(f"error: no such file: {args.input}", file=sys.stderr)
        return 2
    try:
        report = build_report(args)
    except ToolError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.out:
        os.makedirs(args.out, exist_ok=True)
        with open(os.path.join(args.out, "report.json"), "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=2)
        with open(os.path.join(args.out, "report.md"), "w", encoding="utf-8") as fh:
            fh.write(render_markdown(report))

    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json
          else render_markdown(report))
    return 1 if report["verdict"] == "fail" else 0


if __name__ == "__main__":
    raise SystemExit(main())
