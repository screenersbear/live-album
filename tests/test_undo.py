"""His ask, Nov 29: "how does the join feature work? and can we have an undo option? i heard some speech that
sounded like I'd want it connected to a song but I think it connected to the wrong one and I couldn't see where it was"

So: every fix on the setlist screen can be undone and redone; a join keeps the song and can go either way;
talking riding on a song is marked, shown, and can be moved to the next song or lifted back out.
"""
import subprocess

import numpy as np
import pytest

from livealbum import analyze, edits, jobs, setlist_import as si

from conftest import SCRATCH

RATE = 8000
BARS = 200


def _master():
    """Eight minutes of a low hum, so every cut has zero crossings to land on."""
    path = SCRATCH / "undo-master.wav"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=f=110:d=480:sample_rate=8000",
                        "-c:a", "pcm_s16le", str(path)], check=True)
    return path


def _strip(duration, parts):
    peaks, music, speech = [0.3] * BARS, [0.0] * BARS, [0.0] * BARS
    step = duration / BARS
    for start, end, kind in parts:
        for i in range(int(start / step), int(end / step)):
            music[i] = 0.9 if kind == "music" else 0.0
            speech[i] = 0.8 if kind == "talk" else 0.0
            peaks[i] = {"music": 0.8, "talk": 0.4, "crowd": 0.3}[kind]
    return {"duration": duration, "peaks": peaks, "scores": {"music": music, "speech": speech}}


def _track(n, kind, start, end, **more):
    return {"id": f"t{n}", "type": kind, "start": float(start), "end": float(end), "start_sample": int(start * RATE),
            "title": "", "title_from": "", "check": "", "keep": True, "label": "", **more}


def _show():
    """Song 1 with 40 s of talk riding on its end, a Speech track, Song 2, applause, Song 3."""
    parts = [(0, 100, "music"), (100, 140, "talk"), (140, 200, "talk"), (200, 300, "music"), (300, 330, "crowd"),
             (330, 460, "music")]
    data = _strip(480, parts)
    data.update(master=_master(), rate=RATE, channels=1)
    data["tracks"] = [_track(1, "song", 0, 140, talk_at=100.0), _track(2, "banter", 140, 200),
                      _track(3, "song", 200, 300), _track(4, "crowd", 300, 330), _track(5, "song", 330, 480)]
    analyze.name_tracks(data["tracks"], data)
    return data


def _shape(data):
    return [(t["type"], t["title"], round(t["start"], 2), round(t["end"], 2)) for t in data["tracks"]]


# Joins -----------------------------------------------------------------------------------------------------

def test_joining_speech_and_a_song_keeps_the_song_whichever_side_it_is_on():
    data = _show()
    edits.join(data, 2)                       # the cut between Speech 1 and Song 2
    assert _shape(data)[:2] == [("song", "Song 1", 0, 140), ("song", "Song 2", 140, 300)]
    song = data["tracks"][1]
    assert edits.talk_start(song) == pytest.approx(200, abs=0.01)     # the speech shows as talk at its start


def test_speech_can_go_onto_the_song_before_or_the_song_after():
    data = _show()
    edits.attach(data, "t2", "before")
    assert _shape(data)[0] == ("song", "Song 1", 0, 200) and edits.talk_end(data["tracks"][0]) == 100.0
    data = _show()
    edits.attach(data, "t2", "after")
    assert _shape(data)[:2] == [("song", "Song 1", 0, 140), ("song", "Song 2", 140, 300)]
    assert edits.talk_end(data["tracks"][0]) == 100.0 and edits.talk_start(data["tracks"][1]) == 200


def test_two_songs_joined_keep_the_first_name_and_the_last_talk():
    data = _show()
    edits.attach(data, "t2", "after")         # Song 2 now has talk at its start
    edits.join(data, 1)                       # Song 1 + Song 2
    one = data["tracks"][0]
    assert (one["title"], one["end"]) == ("Song 1", 300) and edits.talk_end(one) is None
    assert edits.talk_start(one) is None


# Talk riding on a song --------------------------------------------------------------------------------------

def test_talk_on_the_end_of_a_song_moves_to_the_start_of_the_next():
    data = _show()
    edits.attach(data, "t2", "before")        # all the talk on Song 1 (100 to 200)
    edits.move_talk(data, "t1")
    one, two = data["tracks"][0], data["tracks"][1]
    assert one["end"] == pytest.approx(100, abs=0.01) and edits.talk_end(one) is None
    assert two["start"] == one["end"] and two["start_sample"] == round(two["start"] * RATE)
    assert edits.talk_start(two) == pytest.approx(200, abs=0.01)
    edits.move_talk(data, "t3")               # and back again
    assert data["tracks"][0]["end"] == pytest.approx(200, abs=0.01)
    assert edits.talk_end(data["tracks"][0]) == pytest.approx(100, abs=0.01)


def test_talk_can_be_lifted_out_into_its_own_speech_track():
    data = _show()
    edits.split_talk(data, "t1", "end")
    assert _shape(data)[:3] == [("song", "Song 1", 0, 100.0), ("banter", "Speech 1", 100.0, 140),
                                ("banter", "Speech 2", 140, 200)]
    assert data["tracks"][1]["start_sample"] == round(data["tracks"][1]["start"] * RATE)
    data = _show()
    edits.attach(data, "t2", "after")
    edits.split_talk(data, "t3", "start")
    assert _shape(data)[1:3] == [("banter", "Speech 1", 140, 200.0), ("song", "Song 2", 200.0, 300)]


def test_cut_out_the_talking_takes_talk_from_the_start_of_songs_too_and_puts_it_back():
    data = _show()
    edits.attach(data, "t2", "after")
    before = _shape(data)
    edits.cut_talk(data, True)
    kinds = [(t["type"], t["keep"]) for t in data["tracks"]]
    assert kinds[:4] == [("song", True), ("banter", False), ("banter", False), ("song", True)]
    edits.cut_talk(data, False)
    assert _shape(data) == before


def test_a_cut_moved_past_the_talk_drops_the_mark():
    data = _show()
    edits.move_cut(data, 1, 90.0)             # Song 1 now ends before its talk began
    edits.tidy(data)
    assert "talk_at" not in data["tracks"][0]


# Undo and redo ----------------------------------------------------------------------------------------------

def _job(tmp_path):
    job = jobs.Job(["show.wav"], tmp_path)
    job.stage, job.data, job.album = "setlist", _show(), {"album": "Live"}
    return job


def test_every_fix_can_be_undone_and_redone(tmp_path):
    job = _job(tmp_path)
    start = _shape(job.data)
    job.edit({"do": "attach", "id": "t2", "onto": "after"})
    joined = _shape(job.data)
    job.edit({"do": "title", "id": "t1", "title": "Wildflower"})
    job.edit({"do": "talk", "on": True})
    assert [w for _, w in job.undo] == ["joining track 2 onto the track after", "the title of track 1",
                                        "Cut out the talking"]
    assert job.step_back() == "Cut out the talking" and not job.data["cut_talk"]
    assert job.undo_note == "Undid Cut out the talking."
    job.step_back()
    assert job.data["tracks"][0]["title"] == "Song 1"
    job.step_back()
    assert _shape(job.data) == start
    with pytest.raises(ValueError):
        job.step_back()
    job.step_back(forward=True)
    assert _shape(job.data) == joined and job.undo_note == "Redid joining track 2 onto the track after."


def test_a_new_fix_clears_redo_and_a_fix_that_changes_nothing_is_not_kept(tmp_path):
    job = _job(tmp_path)
    job.edit({"do": "join", "index": 2})
    job.step_back()
    assert job.redo
    job.edit({"do": "keep", "id": "t4", "keep": False})
    assert not job.redo and len(job.undo) == 1
    job.edit({"do": "title", "id": "t1", "title": "Song 1"})        # the same as it was
    assert len(job.undo) == 1


def test_a_setlist_can_be_undone(tmp_path):
    job = _job(tmp_path)
    job.data.update(about="", listener="yamnet", titles_from_page=0, listed=[])
    job.import_setlist("Wildflower\nNight Drive\nPaper Moons")
    assert [t["title"] for t in job.data["tracks"] if t["type"] == "song"] == ["Wildflower", "Night Drive", "Paper Moons"]
    assert job.view()["undo"] == "the setlist"
    job.step_back()
    assert [t["title"] for t in job.data["tracks"] if t["type"] == "song"] == ["Song 1", "Song 2", "Song 3"]
    assert job.setlist_note == "" and job.view()["redo"] == "the setlist"


def test_the_list_shows_where_talk_rides(tmp_path):
    job = _job(tmp_path)
    job.data.update(about="", listener="yamnet", titles_from_page=0, listed=[])
    job.edit({"do": "attach", "id": "t2", "onto": "after"})
    tracks = job.view()["tracks"]
    assert tracks[0]["talk_at"] == 100.0 and tracks[0]["talk_until"] is None
    assert tracks[1]["talk_until"] == pytest.approx(200) and tracks[1]["talk_at"] is None
    assert job.view()["talk_in_songs"] == 2
    assert np.isclose(sum(t["end"] - t["start"] for t in tracks), 480)
