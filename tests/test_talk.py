"""His asks, Nov 29: "if the banter is under a minute, lets just leave it attached to the song? at the end instead
of at the beginning of the next one. but also maybe an option to totally cut banter where you hit a check box and
it separates banter that's embedded in the song files?"
"""
import copy

import numpy as np

from livealbum import edits, segment
from livealbum.listen import Frames

from conftest import analysed

STEP = 0.48


def _frames(parts, duration):
    """Scores every 0.48 s from (start, end, kind): music, talk or crowd."""
    times = np.arange(0, duration, STEP) + 0.49
    music, speech, crowd = (np.zeros(len(times)) for _ in range(3))
    for start, end, kind in parts:
        on = (times >= start) & (times < end)
        {"music": music, "talk": speech, "crowd": crowd}[kind][on] = 0.9
    loud = np.where(music > 0, -12.0, -30.0)
    return Frames(times, music, speech, crowd, np.zeros(len(times)), loud, "test")


def _plan(gap_parts, gap):
    """Song, a gap painted from gap_parts (relative times), song."""
    parts = [(0, 120, "music")] + [(120 + a, 120 + b, k) for a, b, k in gap_parts] + [(120 + gap, 240 + gap, "music")]
    return segment.plan(_frames(parts, 240 + gap), 240 + gap)


def test_talk_under_a_minute_rides_on_the_song_before():
    tracks = _plan([(0, 6, "crowd"), (6, 46, "talk")], 48)
    assert [t["type"] for t in tracks] == ["song", "song"]
    assert tracks[0]["tail_talk"][0] < 128 and tracks[0]["tail_talk"][1] > 160


def test_talk_of_a_minute_or_more_gets_its_own_track():
    tracks = _plan([(0, 6, "crowd"), (6, 76, "talk")], 78)
    assert [t["type"] for t in tracks] == ["song", "banter", "song"]


def test_long_applause_with_no_talk_still_gets_its_own_track():
    tracks = _plan([(0, 30, "crowd")], 32)
    assert [t["type"] for t in tracks] == ["song", "crowd", "song"]


def test_talk_after_the_last_song_rides_on_it_when_short():
    parts = [(0, 120, "music"), (126, 160, "talk")]
    tracks = segment.plan(_frames(parts, 165), 165)
    assert [t["type"] for t in tracks] == ["song"] and tracks[0].get("tail_talk")


def test_cut_out_the_talking_lifts_it_out_and_puts_it_back():
    result, truth = analysed("club", 7, "libopus")
    data = copy.deepcopy(result)
    before = [(t["type"], round(t["start"], 6), round(t["end"], 6), t["title"]) for t in data["tracks"]]
    songs = sum(t["type"] == "song" for t in data["tracks"])
    edits.cut_talk(data, True)
    lifted = [t for t in data["tracks"] if t.get("talk_split")]
    assert lifted, "no talking was lifted out of the songs"
    assert all(t["type"] == "banter" and t["keep"] is False and t["title"].startswith("Speech ") for t in lifted)
    assert sum(t["type"] == "song" for t in data["tracks"]) == songs
    # The 24 s of talking after the first song is out of it, and its music is all still there.
    first = data["tracks"][0]
    assert first["end"] >= truth[0]["sound_end"] and first["end"] <= truth[0]["end"] + 8.5
    assert data["tracks"][1].get("talk_split")
    for a, b in zip(data["tracks"], data["tracks"][1:]):
        assert a["end"] == b["start"]
    assert abs(sum(t["end"] - t["start"] for t in data["tracks"]) - data["duration"]) < 1e-6
    edits.cut_talk(data, False)
    after = [(t["type"], round(t["start"], 6), round(t["end"], 6), t["title"]) for t in data["tracks"]]
    assert after == before
