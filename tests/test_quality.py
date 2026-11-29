"""Check 2: quality. Every file is checked against the source after pressing.

FLAC must match the source sample for sample (or to the last bit after the album's level change).
MP3 must be VBR at the suggested setting, the right length and full bandwidth.
"""
import pytest

from conftest import show
from livealbum import analyze, export, fetch, quality, verify


@pytest.fixture(scope="module")
def pressed(tmp_path_factory):
    source, _ = show("club", 7, "libopus")
    work = tmp_path_factory.mktemp("q")
    job = analyze.analyze(str(source), fetch.file_meta(source), work / "work")
    chosen = quality.suggest(job["info"])
    chosen["original"]["on"] = True
    meta = {"artist": "Test Band", "album": "Live Test", "album_artist": "", "date": "2024", "venue": "",
            "genre": "", "comment": ""}
    files, tracks = export.press(job, meta, chosen, work / "album", lambda f: None, lambda: False)
    return job, files, tracks


def test_suggestions_never_go_below_the_source():
    lossy = {"lossless": False, "bits": 0, "sample_rate": 48000, "bitrate": 160, "codec": "opus",
             "codec_name": "Opus"}
    s = quality.suggest(lossy)
    assert s["flac"]["bits"] == 24 and s["flac"]["rate"] == 48000
    assert s["mp3"]["mode"] == "v0" and s["original"]["available"]
    hires = {"lossless": True, "bits": 24, "sample_rate": 96000, "bitrate": 0, "codec": "flac",
             "codec_name": "FLAC"}
    s = quality.suggest(hires)
    assert s["flac"]["bits"] == 24 and s["flac"]["rate"] == 96000
    assert s["mp3"]["rate"] == 48000 and not s["original"]["available"]


def test_custom_mp3_settings():
    assert quality.mp3_args({"mode": "other", "custom": "V3"}) == ["-q:a", "3"]
    assert quality.mp3_args({"mode": "other", "custom": "224k"}) == ["-b:a", "224k"]
    assert quality.mp3_args({"mode": "other", "custom": "nonsense"}) == ["-q:a", "0"]
    assert quality.mp3_args({"mode": "v2"}) == ["-q:a", "2"]


def test_every_file_passes_its_check(pressed):
    job, files, tracks = pressed
    checks = verify.check_album(files, tracks, job)
    failed = [c for c in checks if not c["ok"]]
    assert not failed, failed
    assert {c["format"] for c in checks} == {"flac", "mp3", "original"}


def test_flac_tracks_together_hold_every_sample(pressed):
    job, files, tracks = pressed
    whole = [c for c in verify.check_album(files, tracks, job) if c["file"] == "All FLAC tracks"]
    assert whole and whole[0]["ok"]


def test_level_change_only_when_the_source_went_over_full_scale(pressed):
    job, _, _ = pressed
    if job["peak"] <= 1.0:
        assert job.get("gain_db", 0.0) == 0.0
    else:
        assert job["gain_db"] < 0 and job["peak"] * 10 ** (job["gain_db"] / 20) <= 1.0
