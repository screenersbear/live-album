"""Cuts land where the applause dies down, and talking over the band isn't taken for a song (Nov 30)."""
import numpy as np

from livealbum import fit, segment
from livealbum.cutpoint import applause_end
from livealbum.listen import Frames

RATE = 16000


def _gap(applause, room, then=0.0):
    """Noise at about -20 dB for the applause, the room at about -50 dB, then (optionally) loud again."""
    rng = np.random.default_rng(1)
    parts = [rng.normal(0, 0.1, int(applause * RATE)), rng.normal(0, 0.003, int(room * RATE))]
    if then:
        parts.append(rng.normal(0, 0.1, int(then * RATE)))
    return np.concatenate(parts).astype(np.float32)


def test_the_cut_goes_where_the_applause_falls_back_to_the_room():
    samples = _gap(4.0, 3.0)
    died = applause_end(samples, 0.0, 7.0)
    assert died is not None and 4.0 <= died <= 4.3


def test_applause_that_runs_into_the_next_song_leaves_the_old_way():
    assert applause_end(_gap(6.5, 0.3, 0.2), 0.0, 7.0) is None


def test_no_applause_to_hear_leaves_the_old_way():
    room = np.random.default_rng(2).normal(0, 0.003, 7 * RATE).astype(np.float32)
    assert applause_end(room, 0.0, 7.0) is None


def _frames(seconds, talk=(), sung=(), clap=()):
    times = np.arange(0, seconds, 0.48) + 0.49
    within = lambda spans: np.array([any(a <= t < b for a, b in spans) for t in times], float)   # noqa: E731
    speech, singing, gap = within(talk), within(sung), within(clap)
    music = 1 - gap
    return Frames(times, music, speech, gap, gap, np.full(len(times), -20.0), "yamnet", singing)


def test_talk_share_counts_talking_but_not_singing():
    frames = _frames(100, talk=[(0, 100)], sung=[(50, 100)])
    assert abs(fit.talk_share(frames, 0, 100) - 0.5) < 0.05


def test_a_stretch_of_talking_over_the_band_is_not_a_song():
    frames = _frames(400, talk=[(160, 200)], sung=[(0, 150), (210, 400)], clap=[(150, 158), (202, 208)])
    said = []
    tracks = segment.plan(frames, 400.0, said=said)
    songs = [t for t in tracks if t["type"] == "song"]
    assert len(songs) == 2 and not any(158 < t["music_start"] < 200 for t in songs)
    assert "talking over the band" in " ".join(said)


def test_without_the_singing_score_nothing_is_taken_away():
    frames = _frames(400, talk=[(160, 200)], clap=[(150, 158), (202, 208)])
    frames.singing = None
    songs = [t for t in segment.plan(frames, 400.0) if t["type"] == "song"]
    assert len(songs) == 3
