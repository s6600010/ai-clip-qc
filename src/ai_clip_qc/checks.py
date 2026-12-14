"""Pass/warn/fail checks over probe + audio + scan results."""

from __future__ import annotations

from .audio import WindowLevel


def _check(name: str, status: str, detail: str) -> dict:
    return {"name": name, "status": status, "detail": detail}


def evaluate(
    info: dict,
    windows: list[WindowLevel],
    silence: list[dict],
    scan: dict,
    *,
    min_duration_s: float = 1.0,
    max_duration_s: float | None = None,
    max_silence_s: float = 2.0,
    expect_audio: bool = True,
) -> list[dict]:
    checks: list[dict] = []
    dur = info.get("duration_s") or 0

    if dur < min_duration_s:
        checks.append(_check("duration", "fail", f"{dur:.2f}s < minimum {min_duration_s:.2f}s"))
    elif max_duration_s and dur > max_duration_s:
        checks.append(_check("duration", "warn", f"{dur:.2f}s > target max {max_duration_s:.2f}s"))
    else:
        checks.append(_check("duration", "pass", f"{dur:.2f}s"))

    w, h = info.get("width"), info.get("height")
    if not w or not h:
        checks.append(_check("resolution", "fail", "no video stream dimensions"))
    elif min(w, h) < 480:
        checks.append(_check("resolution", "warn", f"{w}x{h} is below 480p on the short side"))
    else:
        checks.append(_check("resolution", "pass", f"{w}x{h} @ {info.get('fps')} fps"))

    if expect_audio and not info.get("has_audio"):
        checks.append(_check("audio_present", "fail", "no audio stream"))
    elif info.get("has_audio"):
        checks.append(_check("audio_present", "pass",
                             f"{info.get('audio_codec')} {info.get('audio_channels')}ch "
                             f"{info.get('audio_sample_rate')}Hz"))
    else:
        checks.append(_check("audio_present", "pass", "no audio (not expected)"))

    if windows:
        peak = max(x.peak_dbfs for x in windows)
        loudest_rms = max(x.rms_dbfs for x in windows)
        if peak >= -0.1:
            checks.append(_check("clipping", "warn", f"peak {peak:.1f} dBFS — at/near clipping"))
        else:
            checks.append(_check("clipping", "pass", f"peak {peak:.1f} dBFS"))
        if loudest_rms < -35:
            checks.append(_check("loudness", "warn",
                                 f"loudest window RMS {loudest_rms:.1f} dBFS — very quiet overall"))
        else:
            checks.append(_check("loudness", "pass", f"loudest window RMS {loudest_rms:.1f} dBFS"))

        long_silence = [s for s in silence if s["duration_s"] > max_silence_s]
        # Leading/trailing silence is usually a trim issue, mid-clip is worse.
        mid = [s for s in long_silence if s["start_s"] > 0.5 and s["end_s"] < dur - 0.5]
        if mid:
            checks.append(_check("silence", "warn",
                                 f"{len(mid)} mid-clip silence gap(s) > {max_silence_s:.1f}s: "
                                 + ", ".join(f"{s['start_s']:.1f}-{s['end_s']:.1f}s" for s in mid)))
        elif long_silence:
            checks.append(_check("silence", "warn",
                                 "long leading/trailing silence — consider trimming"))
        else:
            checks.append(_check("silence", "pass", f"no silence gap > {max_silence_s:.1f}s"))

    black = scan.get("black_segments", [])
    if black:
        checks.append(_check("black_frames", "warn",
                             f"{len(black)} black segment(s): "
                             + ", ".join(f"{s['start_s']:.1f}-{s['end_s']:.1f}s" for s in black)))
    else:
        checks.append(_check("black_frames", "pass", "none detected"))

    freeze = scan.get("freeze_segments", [])
    if freeze:
        checks.append(_check("freeze_frames", "warn",
                             f"{len(freeze)} frozen segment(s) >= 1.5s: "
                             + ", ".join(f"{s['start_s']:.1f}-{s['end_s']:.1f}s" for s in freeze)))
    else:
        checks.append(_check("freeze_frames", "pass", "none detected"))

    return checks


def verdict(checks: list[dict]) -> str:
    statuses = {c["status"] for c in checks}
    if "fail" in statuses:
        return "fail"
    if "warn" in statuses:
        return "warn"
    return "pass"
