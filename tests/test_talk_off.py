"""His words, Nov 30: "hitting cut out the talking cuts all individual speeches AND ones in tracks already? I think it
leaves behind speeches that were already set alone." And: "maybe we can have some options for a track like that one,
right when you click to press it before it does all it's analyzing initially?"

With the box ticked, every Speech track is off the album: ones there before, talk lifted off songs, and any track
made Speech afterwards. One he ticks Keep on himself stays as he set it. The box can be ticked before it listens.
"""
from livealbum import edits, jobs, settings

from test_undo import _job


def _speech(job):
    return [(t["id"], t["keep"]) for t in job.data["tracks"] if t["type"] == "banter"]


def test_every_speech_track_is_off_with_the_box_ticked(tmp_path):
    job = _job(tmp_path)
    job.edit({"do": "talk", "on": True})
    speech = _speech(job)
    assert len(speech) == 2 and all(keep is False for _, keep in speech)    # the one already alone, and the lifted talk


def test_a_track_made_speech_afterwards_is_off_too_and_back_on_when_it_isnt(tmp_path):
    job = _job(tmp_path)
    job.edit({"do": "talk", "on": True})
    job.edit({"do": "type", "id": "t3", "type": "banter"})
    assert [t["keep"] for t in job.data["tracks"] if t["id"] == "t3"] == [False]
    job.edit({"do": "type", "id": "t3", "type": "song"})
    assert [t["keep"] for t in job.data["tracks"] if t["id"] == "t3"] == [True]
    job.edit({"do": "type", "id": "t3", "type": "banter"})
    job.edit({"do": "talk", "on": False})
    assert all(t["keep"] for t in job.data["tracks"])                       # unticked: all back on


def test_talk_made_its_own_track_after_ticking_is_off(tmp_path):
    job = _job(tmp_path)
    job.edit({"do": "talk", "on": True})
    lifted = next(t for t in job.data["tracks"] if t.get("talk_split"))
    job.edit({"do": "attach", "id": lifted["id"], "onto": "before"})      # back onto its song
    song = job.data["tracks"][0]
    assert edits.talk_end(song) is not None
    job.edit({"do": "split_talk", "id": song["id"], "where": "end"})       # Its own track
    assert all(keep is False for _, keep in _speech(job))


def test_a_speech_track_he_keeps_by_hand_stays_kept(tmp_path):
    job = _job(tmp_path)
    job.edit({"do": "talk", "on": True})
    job.edit({"do": "keep", "id": "t2", "keep": True})
    job.edit({"do": "title", "id": "t3", "title": "Night Drive"})
    assert dict(_speech(job))["t2"] is True
    assert jobs._public(job.data["tracks"][0])["keep"] is True


def test_the_box_can_be_chosen_before_it_listens(tmp_path, monkeypatch):
    monkeypatch.setenv("LIVEALBUM_HOME", str(tmp_path))
    assert settings.load()["cut_talk"] is False and settings.load()["talk_min"] == 60     # defaults as before
    saved = settings.save({"cut_talk": True, "talk_min": 90})
    assert saved["cut_talk"] is True and saved["talk_min"] == 90
    assert "chosen[\"cut_talk\"]" in open(jobs.__file__).read()           # applied right after the first listen
