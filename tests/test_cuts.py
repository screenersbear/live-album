"""Check 1: the cuts. His rule: cuts always have to be accurate, never blend songs.

Each show is laid out from real recordings with every song's true first and last audible sample
written down. A cut inside a song is a blend. Two songs with no cut between them is a merge.
"""
import pytest

from conftest import analysed

SHOWS = [
    ("club", 7, "libopus"),       # clear gaps, long talk, a segue, an encore break
    ("club", 4, "aac"),
    ("festival", 3, "libopus"),   # 2-second applause gap, cheering over a start, talk over a last chord
    ("festival", 11, "aac"),
    ("festival", 5, "pcm"),       # lossless source
    ("club", 7, "pcm"),           # a long fade into silence before the crowd (once cut 0.2 s early)
]


def _cuts(result):
    return [t["start"] for t in result["tracks"][1:]]


@pytest.mark.parametrize("layout,seed,codec", SHOWS)
def test_no_cut_lands_inside_a_song(layout, seed, codec):
    result, truth = analysed(layout, seed, codec)
    for song in truth:
        inside = [round(c, 3) for c in _cuts(result) if song["sound_start"] < c < song["sound_end"]]
        assert not inside, f"{song['name']} is cut at {inside}"


@pytest.mark.parametrize("layout,seed,codec", SHOWS)
def test_every_song_gets_its_own_track(layout, seed, codec):
    result, truth = analysed(layout, seed, codec)
    cuts = _cuts(result)
    for a, b in zip(truth, truth[1:]):
        between = [c for c in cuts if a["sound_end"] - 0.01 <= c <= b["sound_start"] + 0.01]
        assert between, f"{a['name']} and {b['name']} ended up in one track"
    assert sum(t["type"] == "song" for t in result["tracks"]) == len(truth)


@pytest.mark.parametrize("layout,seed,codec", SHOWS)
def test_tracks_cover_the_whole_show_with_no_gaps(layout, seed, codec):
    result, _ = analysed(layout, seed, codec)
    tracks = result["tracks"]
    assert tracks[0]["start"] == 0
    assert abs(tracks[-1]["end"] - result["duration"]) < 1e-6
    for a, b in zip(tracks, tracks[1:]):
        assert a["end"] == b["start"]


def test_talk_under_a_minute_stays_on_the_end_of_the_song_before():
    """His rule, Nov 29: "if the banter is under a minute, lets just leave it attached to the song? at the end
    instead of at the beginning of the next one." The club show talks for 24 s after its first song."""
    result, truth = analysed("club", 7, "libopus")
    assert not any(t["type"] == "banter" for t in result["tracks"])
    first = next(t for t in result["tracks"] if t["type"] == "song")
    talk_from = truth[0]["end"] + 7                     # 7 s of applause, then the talking
    assert first["end"] >= truth[1]["start"] - 0.3      # the cut comes after the last word
    assert truth[0]["sound_end"] <= first["talk_at"] <= talk_from + 1.5   # and where the talk starts is known


def test_segue_is_found_and_flagged_for_a_listen():
    result, _ = analysed("club", 7, "libopus")
    assert any(t.get("segue") and t["check"] for t in result["tracks"])
