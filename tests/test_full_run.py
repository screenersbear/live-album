"""Check 3: a full run, the way the app does it: source in, tagged album with a cover out.

A link run needs the internet and a real video site, so it is a Mac check (docs/mac-next.md).
Here the same job runs on a video file, through the same Job the window uses.
"""
import time
from pathlib import Path

import mutagen
import pytest

from conftest import show
from livealbum import brain, jobs, settings


def _wait(job, stages, most=600):
    end = time.time() + most
    while job.stage not in stages and time.time() < end:
        time.sleep(0.3)
    return job.stage


@pytest.fixture(scope="module")
def finished(tmp_path_factory):
    import os
    home = tmp_path_factory.mktemp("home")
    os.environ["LIVEALBUM_HOME"] = str(home)
    os.environ["BRAIN_CONNECTED_DIR"] = str(home / "brain")
    (home / "brain").mkdir()
    settings.save({"output": str(home / "Albums")})
    source, truth = show("festival", 3, "libopus")
    named = source.with_name("The Night Owls - Live at the Roundhouse 2024" + source.suffix)
    if not named.exists():
        named.symlink_to(source)
    b = brain.Brain(settings.support())
    job = jobs.Job(str(named), settings.support(), b).start()
    assert _wait(job, ("setlist", "failed", "stopped")) == "setlist", job.message
    view = job.view()
    first_song = next(t for t in view["tracks"] if t["type"] == "song")
    job.edit({"do": "title", "id": first_song["id"], "title": "Opening Number"})
    cover = view["covers"][0]["id"] if view["covers"] else None
    job.make({"artist": "The Night Owls", "album": "Live at the Roundhouse", "genre": "Rock", "date": "2024"},
             {"mp3": {"on": True, "mode": "v0"}, "flac": {"on": True}}, cover, "limit")
    assert _wait(job, ("done", "failed", "stopped")) == "done", job.message
    return job, truth, home


def test_album_guess_from_the_file_name(finished):
    job, _, _ = finished
    assert job.album["artist"] == "The Night Owls"


def test_every_check_passed(finished):
    job, _, _ = finished
    assert job.result["all_ok"], [c for c in job.result["checks"] if not c["ok"]]


def test_files_are_tagged_with_titles_numbers_and_cover(finished):
    job, truth, _ = finished
    folder = Path(job.result["folder"])
    assert (folder / "cover.jpg").exists() and (folder / "Quality check.txt").exists()
    flacs = sorted(folder.rglob("*.flac"))
    mp3s = sorted(folder.rglob("*.mp3"))
    assert len(flacs) == len(mp3s) == job.result["tracks"]
    first = mutagen.File(flacs[0])
    assert first["artist"] == ["The Night Owls"] and first["album"] == ["Live at the Roundhouse"]
    assert first["tracknumber"][0].split("/")[0] == "1"
    assert first.pictures, "FLAC has no cover"
    titles = [mutagen.File(p)["title"][0] for p in flacs]
    assert "Opening Number" in titles
    tagged = mutagen.File(mp3s[0])
    assert tagged.tags.getall("APIC"), "MP3 has no cover"
    assert str(tagged.tags["TPE1"]) == "The Night Owls"


def test_the_level_was_raised_and_checked(finished):
    job, _, _ = finished
    row = next(c for c in job.result["checks"] if c["format"] == "level")
    assert row["ok"] and ("raised" in row["says"] or "already" in row["says"]), row
    assert job.result["level_note"] in (Path(job.result["folder"]) / "Quality check.txt").read_text()
    flac_rows = [c for c in job.result["checks"] if c["format"] == "flac" and c["file"].endswith(".flac")]
    assert all(c["ok"] for c in flac_rows)
    assert not (Path(job.work) / "levelled.wav").exists(), "the levelled copy is cleaned up"
    tag_rows = [c for c in job.result["checks"] if c["file"].endswith("tags")]
    assert len(tag_rows) == 2 and all(c["ok"] for c in tag_rows)


def test_the_brain_heard_about_his_title(finished):
    _, _, home = finished
    lines = (home / "brain" / "live-album" / "actions.jsonl").read_text()
    assert "Opening Number" in lines
