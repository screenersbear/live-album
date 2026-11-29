"""Check 22: the optional level. Off changes nothing; Raise is one gain with the peaks kept clear; the gentle
limiter goes at most 3 dB further and keeps every sample in its place."""
import subprocess

import numpy as np
import pytest

from livealbum import extract, level


def _quiet_show(path, seconds=20):
    # A quiet tone with a few sharp hits, like a phone recording of a show.
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    rf"aevalsrc='0.05*sin(2*PI*220*t)+0.5*lt(mod(t\,4)\,0.01)*sin(2*PI*1000*t)':s=48000:d={seconds}",
                    "-ac", "2", "-c:a", "pcm_f32le", str(path)], check=True)
    return path


def test_plans():
    assert level.plan("off", -30, -6)["gain_db"] == 0.0
    raise_ = level.plan("raise", -30, -6)
    assert raise_["gain_db"] == 5.0 and not raise_["limiter"]          # stopped by the -1 dBTP ceiling
    limit = level.plan("limit", -30, -6)
    assert limit["gain_db"] == 8.0 and limit["limiter"]                # 3 dB more, the limiter takes it
    assert level.plan("limit", -16, -10)["gain_db"] == 2.0             # only as far as -14 LUFS
    loud = level.plan("raise", -9, -0.2, -0.3)
    assert loud.get("already") and loud["gain_db"] == -0.3             # never lowered beyond the headroom it needs
    assert "already at -9.0 LUFS" in level.note(loud) and "lowered 0.3 dB" in level.note(loud)
    assert "left as it was" in level.note(level.plan("raise", -12, -3))


def test_limiter_raises_keeps_peaks_clear_and_every_sample(tmp_path):
    master = _quiet_show(tmp_path / "master.wav")
    loud, peak = level.measure(master)
    p = level.plan("limit", loud, peak)
    assert p["limiter"]
    out, (after_loud, after_peak) = level.limited_master(master, p["gain_db"], tmp_path)
    assert extract.frame_count(out) == extract.frame_count(master)
    assert (after_loud, after_peak) == level.measure(out)
    assert after_peak <= level.CEILING + 0.05
    assert after_loud == pytest.approx(loud + p["gain_db"], abs=1.0)   # the hits are trimmed, the body is raised
    # Away from the hits, the sound is the source times the gain (the limiter left it alone).
    a = extract.exact(master, 48000 + 2000, 20000) * 10 ** (p["gain_db"] / 20)
    b = extract.exact(out, 48000 + 2000, 20000)
    assert np.max(np.abs(a - b)) < 1e-3


def test_a_lossy_show_with_peaks_between_samples_still_ends_below_the_ceiling(tmp_path):
    # Square-ish hits make peaks between samples, which a plain sample limiter lets through.
    raw = tmp_path / "hot.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    r"aevalsrc='0.03*sin(2*PI*330*t)+0.6*lt(mod(t\,2)\,0.05)*sgn(sin(2*PI*3001*t))':s=48000:d=12",
                    "-ac", "2", "-c:a", "pcm_f32le", str(raw)], check=True)
    loud, peak = level.measure(raw)
    p = level.plan("limit", loud, peak)
    out, (_, after_peak) = level.limited_master(raw, p["gain_db"], tmp_path)
    assert after_peak <= level.CEILING
    assert extract.frame_count(out) == extract.frame_count(raw)
