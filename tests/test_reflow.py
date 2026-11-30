"""His ask, Nov 30: "a song will say it's a song title after I add a set list, but it's actually speech. but then
the songs that dont say speech but are now titled dont have the join button. maybe everything needs a join option
that's clear what it's joinign? and a split option to that resets original splits?"

So: a "song" that is mostly talking is pointed out; making it Speech moves the setlist titles along; every track
can join the one before or after; one track or every cut can go back to how it was first found; Undo covers it.
"""
from livealbum import analyze, edits, jobs, reflow

from test_undo import _master, _strip, _track, RATE

TITLES = ["Wildflower", "Night Drive", "Paper Moons", "Last Light"]


def _talky_show():
    """Song, then 60 s of talking the listener called a song, then three songs."""
    parts = [(0, 120, "music"), (120, 180, "talk"), (180, 300, "music"), (300, 420, "music"), (420, 540, "music")]
    data = _strip(540, parts)
    data.update(master=_master(), rate=RATE, channels=1)
    data["tracks"] = [_track(1, "song", 0, 120), _track(2, "song", 120, 180), _track(3, "song", 180, 300),
                      _track(4, "song", 300, 420), _track(5, "song", 420, 540)]
    for t in data["tracks"]:
        t["start_sample"] = int(t["start"] * RATE)
    analyze.name_tracks(data["tracks"], data)
    return data


def _job(tmp_path, data=None):
    job = jobs.Job(["show.wav"], tmp_path)
    job.stage, job.data, job.album = "setlist", data or _talky_show(), {"album": "Live"}
    job.data.update(about="", listener="yamnet", titles_from_page=0, listed=[])
    return job


def _titles(job):
    return [(t["type"], t["title"]) for t in job.data["tracks"]]


def _apply(job, titles=TITLES):
    """As if the setlist were applied while the talk was still called a song (the listener heard music in it)."""
    for t in job.data["tracks"]:
        t["type_from"] = "listener"
    job.import_setlist("\n".join(titles))


def test_a_song_that_is_mostly_talking_is_pointed_out():
    data = _talky_show()
    flags = [reflow.sounds_like_talk(data, t) for t in data["tracks"]]
    assert flags == [False, True, False, False, False]


def test_making_a_titled_track_speech_moves_the_titles_along_and_undo_puts_them_back(tmp_path):
    job = _job(tmp_path)
    _apply(job)
    assert [t for _, t in _titles(job)] == TITLES + ["Song 5"]
    assert job.view()["tracks"][1]["talky"]
    job.edit({"do": "type", "id": "t2", "type": "banter"})
    assert _titles(job) == [("song", "Wildflower"), ("banter", "Speech 1"), ("song", "Night Drive"),
                            ("song", "Paper Moons"), ("song", "Last Light")]
    assert job.setlist_note.startswith("4 titles placed")
    job.step_back()
    assert [t for _, t in _titles(job)] == TITLES + ["Song 5"]


def test_two_songs_joined_hand_the_next_title_on(tmp_path):
    job = _job(tmp_path)
    _apply(job, TITLES + ["Home Again"])
    job.edit({"do": "type", "id": "t2", "type": "banter"})     # now 4 songs, 5 titles
    job.edit({"do": "attach", "id": "t4", "onto": "before"})   # Night Drive and the next were one song
    assert [t for k, t in _titles(job) if k == "song"] == ["Wildflower", "Night Drive", "Paper Moons"]
    assert "not placed: Last Light, Home Again" in job.setlist_note


def test_a_title_he_typed_stays_put(tmp_path):
    job = _job(tmp_path)
    _apply(job)
    job.edit({"do": "title", "id": "t4", "title": "Night Drive"})   # he says track 4 is Night Drive
    job.edit({"do": "type", "id": "t2", "type": "banter"})
    assert [t for k, t in _titles(job) if k == "song"] == ["Wildflower", "Paper Moons", "Night Drive", "Last Light"]


def test_a_song_joined_with_speech_keeps_the_song_from_either_side():
    data = _talky_show()
    data["tracks"][1]["type"] = "banter"
    analyze.name_tracks(data["tracks"], data)
    edits.attach(data, "t1", "after")          # the song takes in the speech after it
    assert [(t["type"], t["title"]) for t in data["tracks"]][:2] == [("song", "Song 1"), ("song", "Song 2")]
    assert data["tracks"][0]["end"] == 180 and edits.talk_end(data["tracks"][0]) == 120


def test_a_joined_track_splits_back_and_every_cut_resets(tmp_path):
    job = _job(tmp_path)
    job.view()                                  # the first cuts are kept when the screen first shows
    job.edit({"do": "join", "index": 3})        # Song 3 and Song 4 become one
    job.edit({"do": "move", "index": 1, "seconds": 110.0})
    joined = next(t for t in job.view()["tracks"] if t["id"] == "t3")
    assert joined["first_parts"] == 2 and job.view()["tracks"][0]["first_parts"] == 0
    job.edit({"do": "split_back", "id": "t3"})
    assert [(t["id"], round(t["start"]), round(t["end"])) for t in job.data["tracks"]][2:4] == \
        [("t3", 180, 300), ("t4", 300, 420)]
    assert job.undo[-1][1] == "splitting track 3 back"
    job.edit({"do": "title", "id": "t1", "title": "Opener"})
    job.edit({"do": "join", "index": 1})
    job.edit({"do": "reset"})
    assert [(t["id"], round(t["start"]), round(t["end"])) for t in job.data["tracks"]] == \
        [("t1", 0, 120), ("t2", 120, 180), ("t3", 180, 300), ("t4", 300, 420), ("t5", 420, 540)]
    assert job.data["tracks"][0]["title"] == "Opener"           # his title stays
    job.step_back()
    assert len(job.data["tracks"]) == 4


def test_reset_keeps_the_setlist_lined_up(tmp_path):
    job = _job(tmp_path)
    _apply(job)
    job.edit({"do": "type", "id": "t2", "type": "banter"})
    job.edit({"do": "join", "index": 3})
    job.edit({"do": "reset"})
    # His choice that track 2 is Speech stays; the cuts are as first found; titles still in order.
    assert _titles(job) == [("song", "Wildflower"), ("banter", "Speech 1"), ("song", "Night Drive"),
                            ("song", "Paper Moons"), ("song", "Last Light")]
