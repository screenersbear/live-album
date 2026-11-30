"""His setlist, typed before it listens, sets how many songs to look for (his words, Nov 30: "adding the set list up
to is great also, should be one of the options before it does its work")."""
from pathlib import Path

import numpy as np

from livealbum import fit, segment
from livealbum.listen import Frames

UI = Path(__file__).resolve().parents[1] / "ui"


def _frames(seconds, talk=(), crowd=()):
    times = np.arange(0, seconds, 0.48) + 0.49
    speech = np.array([any(a <= t < b for a, b in talk) for t in times], float)
    clap = np.array([any(a <= t < b for a, b in crowd) for t in times], float)
    music = 1 - np.maximum(speech, clap)
    return Frames(times, music, speech, clap, np.zeros(len(times)), np.full(len(times), -20.0), "test")


def _songs(*spans):
    return [{"start": a, "end": b, "segue": False, "check": ""} for a, b in spans]


def test_too_many_songs_joins_the_quiet_break_not_the_one_with_applause():
    frames = _frames(400, crowd=[(100, 108)])
    songs = _songs((0, 100), (108, 200), (203.5, 300))          # a 3.5 s dead-quiet break inside the 2nd song
    out, said = fit.to_count(songs, 2, frames)
    assert [(s["start"], s["end"]) for s in out] == [(0, 100), (108, 300)]
    assert out[1]["check"] == fit.JOINED and "joined back into one" in said


def test_a_song_that_is_mostly_talking_stops_being_one_first():
    frames = _frames(400, talk=[(150, 175)])
    songs = _songs((0, 140), (148, 178), (180, 300))
    out, said = fit.to_count(songs, 2, frames)
    assert [(s["start"], s["end"]) for s in out] == [(0, 140), (180, 300)] and "mostly talking" in said


def test_too_few_songs_splits_at_the_strongest_change():
    frames = _frames(400)
    ranked = lambda a, b: [(a + 90, 1.4), (a + 150, 2.2)] if b - a > 200 else []   # noqa: E731
    out, said = fit.to_count(_songs((0, 300), (305, 400)), 3, frames, ranked)
    assert [(s["start"], s["end"]) for s in out] == [(0, 150), (150, 300), (305, 400)]
    assert out[1]["segue"] and out[1]["check"] == fit.SPLIT and "split where the music changes" in said


def test_no_setlist_or_the_right_count_changes_nothing():
    frames = _frames(400)
    songs = _songs((0, 100), (108, 200))
    assert fit.to_count(songs, 2, frames) == (songs, "")
    tracks = segment.plan(frames, 400.0, {"target_songs": 0})
    assert all(not t["check"].startswith("Joined") for t in tracks)


def test_the_setlist_box_is_on_the_first_screen_and_goes_with_the_show():
    assert "setlistFirst()" in (UI / "js" / "choices.js").read_text()
    drop = (UI / "js" / "drop.js").read_text()
    assert 'api("/api/start", { sources, setlist })' in drop and 'LA.startSetlist = ""' in drop
