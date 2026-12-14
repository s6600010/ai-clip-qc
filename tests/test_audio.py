import math
import struct
import wave

from ai_clip_qc.audio import read_wav_windows, silence_segments, speech_windows


def write_wav(path, segments, rate=16000):
    """segments: list of (seconds, amplitude 0..1 sine or 0 for silence)."""
    frames = []
    for seconds, amp in segments:
        n = int(rate * seconds)
        for i in range(n):
            value = int(amp * 32767 * math.sin(2 * math.pi * 440 * i / rate)) if amp else 0
            frames.append(struct.pack("<h", value))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(b"".join(frames))


def test_windows_and_silence(tmp_path):
    wav = tmp_path / "clip.wav"
    # 1s loud, 2s silence, 1s loud -> silence gap 1.0-3.0s
    write_wav(wav, [(1.0, 0.5), (2.0, 0.0), (1.0, 0.5)])
    windows = read_wav_windows(str(wav), window_s=0.5)
    assert len(windows) == 8
    assert windows[0].rms_dbfs > -20
    assert windows[3].rms_dbfs < -45

    silence = silence_segments(windows, threshold_dbfs=-45.0)
    assert len(silence) == 1
    assert silence[0]["start_s"] == 1.0
    assert silence[0]["end_s"] == 3.0
    assert silence[0]["duration_s"] == 2.0

    speech = speech_windows(windows, threshold_dbfs=-45.0)
    assert [w["start_s"] for w in speech] == [0.0, 0.5, 3.0, 3.5]


def test_quiet_clip_is_all_silence(tmp_path):
    wav = tmp_path / "quiet.wav"
    write_wav(wav, [(1.0, 0.0)])
    windows = read_wav_windows(str(wav), window_s=0.5)
    assert silence_segments(windows)[0]["duration_s"] == 1.0
    assert speech_windows(windows) == []
