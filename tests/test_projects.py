"""His words, Nov 30: "for the volume boost, can it say when it's not recommended? also ... it should be an included
option before doing that clip. finally, can it be made to save links and projects in case something like the audio
goes wrong or you need to change an edit? after pressing a project there should also be the option to go back and
rename/recut things if you listen to it right after editing and made a mistake".
"""
import copy
from pathlib import Path

import pytest

from livealbum import jobs, level, projects, settings
from test_undo import _job

UI = Path(__file__).resolve().parents[1] / "ui"


def _kept(tmp_path):
    job = _job(tmp_path)
    job.work.mkdir(parents=True)
    return job


def test_every_change_is_kept_and_the_show_opens_again_as_left(tmp_path):
    job = _kept(tmp_path)
    job.edit({"do": "title", "id": "t1", "title": "Wildflower"})
    job.edit({"do": "move", "index": 2, "seconds": 141.0})
    assert (job.work / "project.json").exists()
    shows = projects.listing(tmp_path)
    assert [s["id"] for s in shows] == [job.id] and shows[0]["sound"] and not shows[0]["pressed"]
    again = jobs.Job.reopen(job.id, tmp_path)
    assert again.stage == "setlist" and again.work == job.work
    assert [(t["title"], round(t["start"], 2)) for t in again.data["tracks"]] == \
           [(t["title"], round(t["start"], 2)) for t in job.data["tracks"]]
    again.edit({"do": "title", "id": "t3", "title": "Night Drive"})            # and it keeps working, with Undo
    again.step_back()
    assert again.data["tracks"][2]["title"] != "Night Drive"


def test_a_show_pulled_again_gets_its_cuts_back_when_it_is_the_same_length(tmp_path):
    job = _kept(tmp_path)
    job.edit({"do": "title", "id": "t1", "title": "Wildflower"})
    state = projects.load(tmp_path, job.id)
    fresh = copy.deepcopy(state["data"])
    fresh["tracks"] = fresh["tracks"][:2]
    said = projects.put_back(fresh, state)
    assert "put your cuts and titles back" in said and fresh["tracks"][0]["title"] == "Wildflower"
    other = {**copy.deepcopy(state["data"]), "duration": state["data"]["duration"] + 9, "tracks": []}
    assert "different length" in projects.put_back(other, state) and other["tracks"] == []


def test_after_pressing_back_to_fix_and_the_new_press_replaces_the_old_album(tmp_path):
    job = _kept(tmp_path)
    album = tmp_path / "Music" / "Band" / "Live"
    (album / "FLAC").mkdir(parents=True)
    (album / "FLAC" / "01 Song 1.flac").write_bytes(b"x")
    (album / "cover.jpg").write_bytes(b"x")
    (album / "his notes.txt").write_text("mine")
    job.stage, job.result = "done", {"folder": str(album)}
    job.back_to_edit()
    assert job.stage == "setlist" and job.result is None and job.last_result["folder"] == str(album)
    jobs._clear_album(album)
    assert not (album / "FLAC").exists() and not (album / "cover.jpg").exists() and (album / "his notes.txt").exists()
    (album / "his notes.txt").unlink()
    jobs._clear_album(album)
    assert not album.exists()                                    # nothing else in it: the folder goes too
    with pytest.raises(ValueError):
        job.back_to_edit()                                        # only from a pressed album


def test_removing_a_show_frees_its_folder_but_never_the_open_one_or_anything_outside(tmp_path):
    job = _kept(tmp_path)
    job.edit({"do": "title", "id": "t1", "title": "Wildflower"})
    with pytest.raises(ValueError):
        projects.remove(tmp_path, job.id, job.work)
    with pytest.raises(ValueError):
        projects.folder_of(tmp_path, "../..")
    projects.remove(tmp_path, job.id)
    assert not job.work.exists() and projects.listing(tmp_path) == []


def test_the_level_says_when_a_boost_is_not_advised():
    loud = level.advice(-12.0, -0.5)
    assert not loud["raise"]["ok"] and not loud["limit"]["ok"] and "already at streaming level" in loud["raise"]["says"]
    peaky = level.advice(-23.0, -1.0)
    assert not peaky["raise"]["ok"] and "reach the top" in peaky["raise"]["says"]
    assert not peaky["limit"]["ok"] and "flattens" in peaky["limit"]["says"]
    quiet = level.advice(-20.0, -6.0)
    assert quiet["raise"]["ok"] and quiet["limit"]["ok"] and "Raises it 5.0 dB" in quiet["raise"]["says"]


def test_the_level_is_chosen_before_it_listens_and_kept():
    assert settings.load()["level"] == "off"
    assert settings.save({"level": "limit"})["level"] == "limit"
    assert settings.save({"level": "nonsense"})["level"] == "limit"
    choices = (UI / "js" / "choices.js").read_text()
    assert 'id: "start-level"' in choices and "level_start" in (UI / "js" / "sleeve.js").read_text()


def test_the_screens_offer_your_shows_fix_something_and_the_advice():
    page = (UI / "index.html").read_text()
    assert 'id="open-shows"' in page and "js/projects.js" in page
    assert "fixButton(job)" in (UI / "js" / "done.js").read_text()
    sleeve = (UI / "js" / "sleeve.js").read_text()
    assert "replacePart(job, d)" in sleeve and "data-advice" in sleeve and "replace: d.replace !== false" in sleeve
    assert '"/api/project/open"' in (UI / "js" / "projects.js").read_text()
