"""Learning from his fixes (Nov 30): after a few fixes of one kind, new shows start that way; Settings says what
it learned and can forget it. Kept on this Mac only."""
import copy
from pathlib import Path

from livealbum import habits, segment

UI = Path(__file__).resolve().parents[1] / "ui"


def _show():
    tracks = []
    for n, (a, b) in enumerate([(0, 100), (100, 200), (200, 300)]):
        tracks.append({"id": f"t{n + 1}", "type": "song", "start": float(a), "end": float(b), "title": "",
                       "music_start": a + 1.0, "music_end": b - 6.0, "onset": a + 1.0})
    return {"tracks": tracks, "master": "m", "rate": 1000, "channels": 2}


def _moved(data, i, by):
    before = copy.deepcopy(data["tracks"])
    data["tracks"][i]["start"] += by
    data["tracks"][i - 1]["end"] += by
    habits.record(data, {"do": "move", "index": i, "seconds": data["tracks"][i]["start"]}, before)


def test_nothing_is_learned_from_one_or_two_fixes():
    data = _show()
    _moved(data, 1, 0.5)
    _moved(data, 2, 0.4)
    assert habits.learned() == {} and habits.lines() == []


def test_cuts_he_keeps_moving_later_start_later(monkeypatch):
    monkeypatch.setattr(habits.edits, "zero_crossing", lambda master, rate, channels, t: int(round(t * rate)))
    data = _show()
    for by in (0.5, 0.4, 0.6, 0.5):
        _moved(data, 1, by)
    assert habits.learned()["nudge"] == 0.5
    assert "0.5 s later" in habits.lines()[0]
    fresh = _show()
    said = habits.apply(fresh)
    assert fresh["tracks"][1]["start"] == 100.5 and fresh["tracks"][2]["start"] == 200.5
    assert "2 cuts moved 0.5 s later" in said
    _moved(fresh, 1, 0.1)                       # a fix on top counts from where it first heard the cut
    assert habits.load()["nudges"][-1] == 0.6


def test_a_learned_shift_never_moves_a_cut_into_the_music(monkeypatch):
    monkeypatch.setattr(habits.edits, "zero_crossing", lambda master, rate, channels, t: int(round(t * rate)))
    data = _show()
    for by in (1.5, 1.4, 1.6):
        _moved(data, 1, by)
    fresh = _show()
    habits.apply(fresh)
    assert fresh["tracks"][1]["start"] == 100.95          # just before the next song's first note


def test_short_breaks_he_joins_become_part_of_the_song():
    for gap in (3.0, 3.4, 2.8):
        data = _show()
        data["tracks"][1]["music_start"] = data["tracks"][0]["music_end"] + gap
        before = copy.deepcopy(data["tracks"])
        habits.record(data, {"do": "join", "index": 1}, before)
    assert habits.settings_for()["break_min"] == 3.5
    assert any("under 3.5 s" in line for line in habits.lines())


def test_talk_he_moves_onto_the_next_song_goes_there():
    data = _show()
    data["tracks"][0]["talk_at"] = 96.0
    for _ in range(3):
        habits.record(data, {"do": "move_talk", "id": "t1"}, copy.deepcopy(data["tracks"]))
    assert habits.learned()["talk_goes"] == "next"


def test_forget_starts_again():
    data = _show()
    for by in (0.5, 0.4, 0.6):
        _moved(data, 1, by)
    assert habits.learned()
    habits.forget()
    assert habits.learned() == {} and habits.load()["nudges"] == []


def test_a_learned_talk_level_reaches_the_listening():
    frames_settings = {**segment.DEFAULTS, "talk_over": 0.3}
    assert frames_settings["talk_over"] < segment.TALK_OVER


def test_settings_shows_it_and_can_forget():
    js = (UI / "js" / "panels.js").read_text()
    assert "Learned from your fixes" in js and 'api("/api/habits", { forget: true })' in js
