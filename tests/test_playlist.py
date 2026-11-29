"""Check 5: a whole YouTube playlist. The site itself is a Mac check (docs/mac-next.md); here the playlist
reader and the download are stood in for with the three part videos from test_joins, so the job runs the
same way the window drives it: read the link, wait for his answer, then pull and join.
"""
import time

import pytest

from livealbum import fetch, jobs, settings
from test_joins import parts  # noqa: F401  (the three part videos)

LINK = "https://www.youtube.com/playlist?list=PLtest"


def _wait(job, stages, most=900):
    end = time.time() + most
    while job.stage not in stages and time.time() < end:
        time.sleep(0.2)
    return job.stage


@pytest.fixture
def playlist_site(parts, monkeypatch):  # noqa: F811
    files, *_ = parts
    links = {f"https://www.youtube.com/watch?v=part{k + 1}": f for k, f in enumerate(files)}
    pulled = []

    def fake_playlist(url):
        if "list=" not in url:
            return None
        return {"title": "The Night Owls - Live at the Roundhouse 2024", "uploader": "Night Owls Fan",
                "entries": [{"url": u, "title": f.stem, "duration": 0.0} for u, f in links.items()],
                "hidden": 1, "single": url if "v=" in url else None}

    def fake_download(url, folder, progress=None, should_stop=None):
        pulled.append(url)
        path = links[url.split("&")[0]]
        return path, {**fetch.file_meta(path), "site": "youtube"}

    monkeypatch.setattr(fetch, "playlist", fake_playlist)
    monkeypatch.setattr(fetch, "download_audio", fake_download)
    return links, pulled


def _job(link=LINK):
    settings.save({"output": str(settings.support() / "Albums")})
    return jobs.Job(link, settings.support()).start()


def test_a_playlist_waits_for_his_answer_with_the_videos_listed(playlist_site):
    job = _job()
    assert _wait(job, ("choose", "failed")) == "choose", job.message
    view = job.view()
    assert [e["title"] for e in view["playlist"]["entries"]] == ["Show (Part 1)", "Show (Part 2)", "Show (Part 3)"]
    assert view["playlist"]["hidden"] == 1 and not view["playlist"]["single"]
    with pytest.raises(ValueError):
        job.choose("single")
    with pytest.raises(ValueError):
        job.choose("one", keep=[])
    job.stop()


def test_one_album_joins_every_video_in_order(playlist_site):
    links, pulled = playlist_site
    job = _job()
    assert _wait(job, ("choose", "failed")) == "choose"
    job.choose("one")
    assert _wait(job, ("setlist", "failed", "stopped")) == "setlist", job.message
    assert pulled == list(links)
    view = job.view()
    assert len(view["joins"]) == 2
    assert view["album"]["artist"] == "The Night Owls" and view["album"]["album"].startswith("Live at the Roundhouse")
    assert view["queue"] == []


def test_one_album_per_video_queues_the_rest(playlist_site):
    links, pulled = playlist_site
    job = _job()
    assert _wait(job, ("choose", "failed")) == "choose"
    job.choose("each", keep=[0, 2])
    assert _wait(job, ("listen", "cuts", "covers", "setlist", "failed")) != "failed", job.message
    view = job.view()
    assert view["sources"] == [list(links)[0]]
    assert [q["url"] for q in view["queue"]] == [list(links)[2]]
    assert view["queue_info"]["total"] == 2 and view["queue_info"]["at"] == 1
    job.stop()


def test_a_video_link_inside_a_playlist_can_be_pulled_alone(playlist_site):
    links, pulled = playlist_site
    first = list(links)[0]
    job = _job(first + "&list=PLtest")
    assert _wait(job, ("choose", "failed")) == "choose"
    assert job.view()["playlist"]["single"]
    job.choose("single")
    assert _wait(job, ("listen", "cuts", "covers", "setlist", "failed")) != "failed", job.message
    job.stop()


def test_a_plain_video_link_skips_the_question(playlist_site):
    links, pulled = playlist_site
    job = _job(list(links)[1])
    assert _wait(job, ("listen", "cuts", "covers", "setlist", "failed", "choose")) not in ("choose", "failed"), \
        job.message
    assert job.view()["playlist"] is None
    job.stop()
