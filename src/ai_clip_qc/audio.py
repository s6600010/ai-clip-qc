"""Audio level analysis on decoded WAV data (stdlib only)."""

from __future__ import annotations

import math
import struct
import wave
from dataclasses import dataclass


@dataclass
class WindowLevel:
    start_s: float
    end_s: float
    rms_dbfs: float
    peak_dbfs: float

    def to_dict(self) -> dict:
        return {
            "start_s": round(self.start_s, 3),
            "end_s": round(self.end_s, 3),
            "rms_dbfs": round(self.rms_dbfs, 2),
            "peak_dbfs": round(self.peak_dbfs, 2),
        }


def _dbfs(value: float) -> float:
    if value <= 0:
        return -120.0
    return 20.0 * math.log10(value)


def read_wav_windows(path: str, window_s: float = 0.5) -> list[WindowLevel]:
    """Return RMS/peak level per time window for a 16-bit PCM WAV file.

    Stereo is downmixed by averaging channels, which is what a listener
    roughly hears and keeps dialogue checks honest when one channel is dead.
    """
    if window_s <= 0:
        raise ValueError("window_s must be positive")
    with wave.open(path, "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        n_frames = wf.getnframes()
        if sampwidth != 2:
            raise ValueError(f"expected 16-bit PCM WAV, got sampwidth={sampwidth}")
        raw = wf.readframes(n_frames)

    samples = struct.unpack(f"<{len(raw) // 2}h", raw)
    # Downmix to mono float in [-1, 1).
    mono: list[float] = []
    for i in range(0, len(samples) - channels + 1, channels):
        mono.append(sum(samples[i : i + channels]) / channels / 32768.0)

    frames_per_window = max(1, int(round(framerate * window_s)))
    windows: list[WindowLevel] = []
    for start in range(0, len(mono), frames_per_window):
        chunk = mono[start : start + frames_per_window]
        if not chunk:
            continue
        rms = math.sqrt(sum(s * s for s in chunk) / len(chunk))
        peak = max(abs(s) for s in chunk)
        windows.append(
            WindowLevel(
                start_s=start / framerate,
                end_s=(start + len(chunk)) / framerate,
                rms_dbfs=_dbfs(rms),
                peak_dbfs=_dbfs(peak),
            )
        )
    return windows


def silence_segments(
    windows: list[WindowLevel], threshold_dbfs: float = -45.0
) -> list[dict]:
    """Merge consecutive below-threshold windows into silence segments."""
    segments: list[dict] = []
    current: dict | None = None
    for w in windows:
        if w.rms_dbfs < threshold_dbfs:
            if current is None:
                current = {"start_s": w.start_s, "end_s": w.end_s}
            else:
                current["end_s"] = w.end_s
        else:
            if current is not None:
                segments.append(current)
                current = None
    if current is not None:
        segments.append(current)
    for seg in segments:
        seg["duration_s"] = round(seg["end_s"] - seg["start_s"], 3)
        seg["start_s"] = round(seg["start_s"], 3)
        seg["end_s"] = round(seg["end_s"], 3)
    return segments


def speech_windows(
    windows: list[WindowLevel], threshold_dbfs: float = -45.0
) -> list[dict]:
    """Windows at or above the threshold — where voice/music actually is.

    Useful for multi-speaker clips: verify each speaker's line lands only
    inside its assigned time window and that a real silence gap separates
    lines, instead of trusting lip frames alone.
    """
    return [w.to_dict() for w in windows if w.rms_dbfs >= threshold_dbfs]
