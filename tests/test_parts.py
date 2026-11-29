"""Small parts: setlists from a video page, album guesses, settings, segment rules."""
import numpy as np

from livealbum import album, segment, setlist, settings


def test_setlist_from_a_description():
    text = """Full show!
0:00 Intro
1:12 First Song
5:40 - Second Song
1:02:03 Encore Song"""
    got = setlist.from_text(text)
    assert got[1] == (72, "First Song") and got[2] == (340, "Second Song") and got[3][0] == 3723


def test_numbered_setlist_without_times():
    got = setlist.from_text("1. Opener\n2. Second\n3) Closer")
    assert [t for _, t in got] == ["Opener", "Second", "Closer"]


def test_intro_and_banter_are_not_song_titles():
    assert not setlist.is_song_title("Intro")
    assert setlist.is_song_title("First Song")


def test_album_guess_from_a_title():
    got = album.guess({"title": "The Night Owls - Live at the Roundhouse 2024", "uploader": "someone"})
    assert got["artist"] == "The Night Owls" and got["date"] == "2024"
    assert "Roundhouse" in got["album"]


def test_settings_are_clamped(tmp_path, monkeypatch):
    monkeypatch.setenv("LIVEALBUM_HOME", str(tmp_path))
    saved = settings.save({"banter_min": 99999, "min_song": 1})
    assert saved["banter_min"] == 600 and saved["min_song"] == 5


class _Frames:
    def __init__(self, music, crowd):
        self.music, self.crowd = np.array(music, float), np.array(crowd, float)
        n = len(music)
        self.speech, self.loud = np.zeros(n), np.full(n, -20.0)
        self.step = 0.48
        self.times = np.arange(n) * self.step + 0.48


def test_a_short_burst_of_applause_with_no_music_splits_two_songs():
    music = [0.9] * 80 + [0.01, 0.01, 0.01] + [0.9] * 80
    crowd = [0.0] * 80 + [0.9, 0.9, 0.9] + [0.0] * 80
    runs = segment.music_runs(_Frames(music, crowd), dict(segment.DEFAULTS))
    assert len(runs) == 2


def test_a_quiet_bar_inside_a_song_does_not_split_it():
    music = [0.9] * 80 + [0.3, 0.1, 0.3] + [0.9] * 80
    crowd = [0.0] * 163
    runs = segment.music_runs(_Frames(music, crowd), dict(segment.DEFAULTS))
    assert len(runs) == 1
