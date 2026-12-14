from ai_clip_qc.audio import WindowLevel
from ai_clip_qc.checks import evaluate, verdict

INFO = {
    "duration_s": 12.0, "width": 1080, "height": 1920, "fps": 30,
    "video_codec": "h264", "has_audio": True, "audio_codec": "aac",
    "audio_channels": 2, "audio_sample_rate": 48000,
}
SCAN = {"black_segments": [], "freeze_segments": []}


def test_clean_clip_passes():
    windows = [WindowLevel(0, 0.5, -18.0, -6.0), WindowLevel(0.5, 1.0, -20.0, -8.0)]
    checks = evaluate(INFO, windows, [], SCAN)
    assert verdict(checks) == "pass"


def test_missing_audio_fails_unless_allowed():
    info = {**INFO, "has_audio": False, "audio_codec": None}
    assert verdict(evaluate(info, [], [], SCAN)) == "fail"
    assert verdict(evaluate(info, [], [], SCAN, expect_audio=False)) == "pass"


def test_mid_clip_silence_and_black_warn():
    windows = [WindowLevel(0, 0.5, -18.0, -6.0)]
    silence = [{"start_s": 4.0, "end_s": 7.0, "duration_s": 3.0}]
    scan = {"black_segments": [{"start_s": 0.0, "end_s": 0.8, "duration_s": 0.8}],
            "freeze_segments": []}
    checks = evaluate(INFO, windows, silence, scan)
    assert verdict(checks) == "warn"
    by_name = {c["name"]: c["status"] for c in checks}
    assert by_name["silence"] == "warn"
    assert by_name["black_frames"] == "warn"
