"""Listening to the words (Nov 30: "this next one is called…" goes with the next song; a thank-you stays on the
song before; a title said out loud names the song). The speech model is faked here; test_words_real.py runs it."""
from types import SimpleNamespace as NS

import numpy as np
import pytest

from livealbum import words
from livealbum.listen import Frames


def _said(*lines):
    """Fake model output: one segment per (start, text), words a third of a second apart."""
    out = []
    for start, text in lines:
        ws = [NS(word=" " + w, start=start + i / 3, end=start + i / 3 + 0.3) for i, w in enumerate(text.split())]
        out.append(NS(words=ws))
    return out


def test_sentences_are_split_on_their_own_words():
    got = words.sentences(_said((10, "Thank you so much. This next one is called Choice.")), offset=100)
    assert [s["text"] for s in got] == ["Thank you so much.", "This next one is called Choice."]
    assert got[1]["start"] == pytest.approx(111.33, abs=0.01)


@pytest.mark.parametrize("text, kind", [
    ("This next one is called Let's Go Fishin.", "intro"), ("Here is one called Pistachio Ice Cream.", "intro"),
    ("This last one is Hungarian Dance.", "intro"), ("Thanks everybody.", "thanks"),
    ("You are amazing tonight.", "thanks"), ("La próxima se llama Mi Gente.", "intro"), ("Is this thing on?", None)])
def test_what_kind_of_talk(text, kind):
    assert words.kind(text) == kind


@pytest.mark.parametrize("text, title", [
    ("This next one is called Let's Go Fishin.", "Let's Go Fishin"),
    ("Thanks everybody. Here is one called pistachio ice cream.", "Pistachio Ice Cream"),
    ("This last one is Hungarian Dance.", "Hungarian Dance"),
    ("This next one is for you.", ""), ("This one's called", "")])
def test_titles_said_out_loud(text, title):
    assert words.heard_title(text) == title


@pytest.fixture
def plain(monkeypatch):
    monkeypatch.setattr(words, "wav_samples", lambda path: None)
    monkeypatch.setattr(words, "quietest", lambda samples, a, b: (a + b) / 2)
    monkeypatch.setattr(words, "zero_crossing", lambda master, rate, channels, t: int(round(t * rate)))
    monkeypatch.setattr(words, "applause_end", lambda samples, lo, hi: None)


def _show():
    return [{"type": "song", "start": 0.0, "end": 80.0, "music_end": 60.0, "talk_at": 66.0, "title": "", "title_from": ""},
            {"type": "song", "start": 80.0, "end": 200.0, "music_start": 80.5, "title": "", "title_from": ""}]


def test_an_introduction_goes_with_the_song_it_brings_on(plain):
    tracks = _show()
    said = [{"start": 66.2, "end": 69, "text": "Thank you so much."},
            {"start": 72.0, "end": 76, "text": "This next one is called Let's Go Fishin."}]
    assert words.place(tracks, said, "l", "m", 1000, 2) == 1
    a, b = tracks
    assert 71.3 <= b["start"] <= 72.1 and a["end"] == b["start"] and b["talk_until"] == 80.0
    assert a["talk_at"] == 66.0                      # the thank-you stays on the song before
    assert b["heard_title"] == "Let's Go Fishin"
    assert words.name_heard(tracks) == 1 and b["title"] == "Let's Go Fishin" and b["title_from"] == "heard"


def test_when_all_the_talk_is_the_introduction_the_song_before_keeps_none(plain):
    tracks = _show()
    words.place(tracks, [{"start": 66.1, "end": 69, "text": "This last one is Hungarian Dance."}], "l", "m", 1000, 2)
    assert "talk_at" not in tracks[0] and tracks[1]["start"] < 66.2


def test_turned_off_it_still_hears_the_title_but_moves_no_cut(plain):
    tracks = _show()
    said = [{"start": 72.0, "end": 76, "text": "This next one is called Choice."}]
    assert words.place(tracks, said, "l", "m", 1000, 2, intros_next=False) == 0
    assert tracks[1]["start"] == 80.0 and tracks[1]["heard_title"] == "Choice"


def test_a_setlist_or_the_page_wins_over_a_heard_title():
    tracks = [{"type": "song", "title": "Vibe Ace", "title_from": "page", "heard_title": "Fibe Race"}]
    assert words.name_heard(tracks) == 0 and tracks[0]["title"] == "Vibe Ace"


def test_talk_spans_come_from_the_sound_model():
    times = np.arange(0, 60, 0.48) + 0.49
    speech = ((times > 10) & (times < 14)) | ((times > 15) & (times < 18)) | ((times > 40) & (times < 40.5))
    f = Frames(times, 1 - speech, speech.astype(float), np.zeros(len(times)), np.zeros(len(times)),
               np.full(len(times), -20.0), "test")
    spans = words.talk_spans(f)
    assert len(spans) == 1 and spans[0][0] < 10.5 and spans[0][1] > 18


def test_without_the_package_the_show_is_cut_as_before(monkeypatch):
    from livealbum import analyze
    monkeypatch.setattr(words, "available", lambda: False)
    assert analyze._hear_words(None, [], "l", "m", 1000, 2, {}, lambda *a: None, []) == []


def test_settings_have_the_two_switches():
    from livealbum import settings
    assert settings.DEFAULTS["listen_words"] is True and settings.DEFAULTS["intros_next"] is True


@pytest.mark.parametrize("text", ["There was a man called John.", "It is one of the best.", "Next to the river."])
def test_ordinary_talk_is_not_an_introduction(text):
    assert words.kind(text) != "intro"


def test_a_misheard_title_names_nothing(plain):
    tracks = _show()
    said = [{"start": 72.0, "end": 76, "text": "This next one is called Coral's At Skowfishing.",
             "sure": [0.9, 0.9, 0.9, 0.9, 0.9, 0.4, 0.3, 0.5]}]
    words.place(tracks, said, "l", "m", 1000, 2)
    assert "heard_title" not in tracks[1] and tracks[1]["start"] < 72.1     # the cut still moves


def test_applause_after_a_thank_you_stays_on_the_song_before(plain, monkeypatch):
    monkeypatch.setattr(words, "applause_end", lambda samples, lo, hi: 71.2)
    tracks = _show()
    said = [{"start": 66.2, "end": 68, "text": "Thank you so much."},
            {"start": 72.0, "end": 76, "text": "This next one is called Choice."}]
    words.place(tracks, said, "l", "m", 1000, 2)
    assert 71.2 <= tracks[1]["start"] <= 72.0
