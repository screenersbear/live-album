"""For the brain: notes land in the shared lesson format, switches work, and no brain means no change."""
import json

from livealbum import brain, edits


def _job():
    tracks = [{"id": "t1", "type": "song", "start": 0.0, "end": 60.0, "title": "Song 1", "title_from": "default",
               "keep": True, "check": "", "label": ""},
              {"id": "t2", "type": "song", "start": 60.0, "end": 120.0, "title": "Song 2", "title_from": "default",
               "keep": True, "check": "", "label": ""}]
    return {"tracks": tracks, "rate": 48000, "duration": 120.0, "listen": "", "master": ""}


def test_actions_land_in_the_lesson_format(tmp_path, monkeypatch):
    (tmp_path / "brain-connected").mkdir()
    b = brain.Brain(tmp_path / "own")
    assert b.record("types", "change", "song to banter")
    here = tmp_path / "brain-connected" / "live-album"
    about = json.loads((here / "app.json").read_text())
    assert about["id"] == "live-album" and all(k["on"] for k in about["kinds"])
    line = json.loads((here / "actions.jsonl").read_text().splitlines()[-1])
    assert line["v"] == 1 and line["app"] == "live-album" and line["kind"] == "types"
    assert line["action"] in brain.ACTIONS and line["at"].endswith("Z")
    assert b.lesson("cuts", "late-cuts", "He moves cuts later after applause.")
    note = json.loads((here / "notes.jsonl").read_text().splitlines()[-1])
    assert note["kind"] == "lesson" and note["topic"] == "cuts"


def test_a_switched_off_kind_writes_nothing(tmp_path):
    (tmp_path / "brain-connected").mkdir()
    b = brain.Brain(tmp_path / "own")
    b.set_switch("names", False)
    assert not b.record("names", "pick", "Opening Number")
    assert b.record("cuts", "move", "later")
    text = (tmp_path / "brain-connected" / "live-album" / "actions.jsonl").read_text()
    assert "Opening Number" not in text
    about = json.loads((tmp_path / "brain-connected" / "live-album" / "app.json").read_text())
    assert {k["id"]: k["on"] for k in about["kinds"]}["names"] is False


def test_no_brain_on_this_mac_changes_nothing(tmp_path):
    b = brain.Brain(tmp_path / "own")
    assert not b.record("cuts", "move", "later")
    assert not (tmp_path / "brain-connected").exists()


def test_edits_tell_the_brain(tmp_path):
    (tmp_path / "brain-connected").mkdir()
    b = brain.Brain(tmp_path / "own")
    job = _job()
    edits.set_type(job, "t2", "banter", "", b)
    edits.join(job, 1, b)
    lines = [json.loads(l) for l in
             (tmp_path / "brain-connected" / "live-album" / "actions.jsonl").read_text().splitlines()]
    assert [l["kind"] for l in lines] == ["types", "types"]
    assert len(job["tracks"]) == 1 and job["tracks"][0]["end"] == 120.0
