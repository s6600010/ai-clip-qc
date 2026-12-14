"""ffprobe/ffmpeg wrappers: metadata, frame extraction, black/freeze scan."""

from __future__ import annotations

import json
import os
import re
import subprocess


class ToolError(RuntimeError):
    pass


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    except FileNotFoundError as exc:
        raise ToolError(f"required tool not found: {cmd[0]} (install ffmpeg)") from exc


def probe(path: str) -> dict:
    proc = _run(
        [
            "ffprobe", "-v", "quiet", "-print_format", "json",
            "-show_format", "-show_streams", path,
        ]
    )
    if proc.returncode != 0:
        raise ToolError(f"ffprobe failed for {path}: {proc.stderr.strip()[:400]}")
    data = json.loads(proc.stdout)
    fmt = data.get("format", {})
    video = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    audio = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    fps = None
    rate = video.get("avg_frame_rate") or video.get("r_frame_rate")
    if rate and "/" in rate:
        num, den = rate.split("/", 1)
        if float(den):
            fps = round(float(num) / float(den), 3)
    return {
        "path": path,
        "duration_s": round(float(fmt.get("duration", 0) or 0), 3),
        "size_bytes": int(fmt.get("size", 0) or 0),
        "width": video.get("width"),
        "height": video.get("height"),
        "fps": fps,
        "video_codec": video.get("codec_name"),
        "has_audio": audio is not None,
        "audio_codec": audio.get("codec_name") if audio else None,
        "audio_channels": audio.get("channels") if audio else None,
        "audio_sample_rate": int(audio["sample_rate"]) if audio and audio.get("sample_rate") else None,
    }


def decode_audio_wav(path: str, out_wav: str) -> str:
    proc = _run(
        ["ffmpeg", "-y", "-v", "error", "-i", path, "-vn",
         "-acodec", "pcm_s16le", "-ar", "16000", out_wav]
    )
    if proc.returncode != 0 or not os.path.exists(out_wav):
        raise ToolError(f"audio decode failed: {proc.stderr.strip()[:400]}")
    return out_wav


def extract_frames(path: str, out_dir: str, count: int, duration_s: float) -> list[str]:
    """Extract `count` evenly spaced frames plus a tiled contact sheet."""
    os.makedirs(out_dir, exist_ok=True)
    if count < 1 or duration_s <= 0:
        return []
    frames: list[str] = []
    for i in range(count):
        # Sample the middle of each slice so first/last frames are representative.
        t = duration_s * (i + 0.5) / count
        out = os.path.join(out_dir, f"frame_{i:02d}_{t:06.2f}s.jpg")
        proc = _run(
            ["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", path,
             "-frames:v", "1", "-q:v", "3", out]
        )
        if proc.returncode == 0 and os.path.exists(out):
            frames.append(out)
    if frames:
        cols = min(4, len(frames))
        rows = (len(frames) + cols - 1) // cols
        sheet = os.path.join(out_dir, "contact_sheet.jpg")
        proc = _run(
            ["ffmpeg", "-y", "-v", "error", "-i", path,
             "-vf", f"fps={count}/{duration_s:.3f},scale=320:-1,tile={cols}x{rows}",
             "-frames:v", "1", "-q:v", "3", sheet]
        )
        if proc.returncode == 0 and os.path.exists(sheet):
            frames.append(sheet)
    return frames


_BLACK_RE = re.compile(r"black_start:([\d.]+) black_end:([\d.]+) black_duration:([\d.]+)")
_FREEZE_RE = re.compile(r"freeze_start: ([\d.]+).*?freeze_end: ([\d.]+)", re.S)


def scan_black_freeze(path: str) -> dict:
    """Detect black segments and frozen segments with ffmpeg filters."""
    proc = _run(
        ["ffmpeg", "-v", "info", "-i", path,
         "-vf", "blackdetect=d=0.4:pix_th=0.10,freezedetect=n=-60dB:d=1.5",
         "-an", "-f", "null", "-"]
    )
    log = proc.stderr
    black = [
        {"start_s": float(a), "end_s": float(b), "duration_s": float(c)}
        for a, b, c in _BLACK_RE.findall(log)
    ]
    freeze = [
        {"start_s": float(a), "end_s": float(b),
         "duration_s": round(float(b) - float(a), 3)}
        for a, b in _FREEZE_RE.findall(log)
    ]
    return {"black_segments": black, "freeze_segments": freeze}
