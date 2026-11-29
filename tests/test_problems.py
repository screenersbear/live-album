"""Check 6: what goes wrong is said plainly, and the link that broke it is handled.

His link was a YouTube Mix (list=RD...), an endless radio built around one video, and two near-identical
links were added as parts. Live, a Mix is pulled as the one video it is built around, the same video twice
is one part, a part already inside the one before is left out, and an empty part never reaches ffmpeg.
The site itself is a Mac check: here YouTube is stood in for.
"""
import shutil
import subprocess
import time

import pytest

from conftest import SCRATCH
from livealbum import analyze, fetch, jobs, joins, probe, problems
from test_joins import parts  # noqa: F401  (the three part videos)

HIS_LINK = "https://www.youtube.com/watch?v=fLmK4rwUFQw&list=RDfLmK4rwUFQw&start_radio=1"


def _wait(job, stages, most=300):
    end = time.time() + most
    while job.stage not in stages and time.time() < end:
        time.sleep(0.1)
    return job.stage


def _ff(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)


def _sound_seconds(path):
    """How long a file's sound really is, by decoding it. A video's container can say it runs longer than its
    sound (the picture goes on a little past it), so the joined sound is measured against this."""
    out = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(path), "-vn", "-ac", "1",
                          "-ar", "48000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return len(out) / 4 / 48000


# The link --------------------------------------------------------------------------------------------
def test_a_mix_is_one_video_and_real_playlists_stay_playlists():
    assert fetch.is_mix(HIS_LINK)
    assert fetch.video_only(HIS_LINK) == "https://www.youtube.com/watch?v=fLmK4rwUFQw"
    assert fetch.is_mix("youtube.com/watch?v=abc123xyz00&list=RDMMabc&index=2")
    assert not fetch.is_mix("https://www.youtube.com/playlist?list=PLabc123")
    assert not fetch.is_mix("https://www.youtube.com/watch?v=abc123xyz00&list=PLabc123")
    assert not fetch.is_mix("https://music.youtube.com/playlist?list=RDCLAK5uy_abc")    # a curated list
    assert not fetch.is_mix("https://example.com/watch?v=1&list=RD1")


def test_his_link_pulls_only_the_video(tmp_path, monkeypatch):
    def no_playlist(url):
        raise AssertionError("a Mix must not be read as a playlist")

    pulled = []

    def fake_download(url, folder, progress=None, should_stop=None):
        pulled.append(url)
        raise fetch.Cancelled()      # stop here: the download itself is a Mac check

    monkeypatch.setattr(fetch, "playlist", no_playlist)
    monkeypatch.setattr(fetch, "download_audio", fake_download)
    job = jobs.Job(HIS_LINK, tmp_path).start()
    assert _wait(job, {"stopped", "failed", "choose"}) == "stopped"
    assert pulled == ["https://www.youtube.com/watch?v=fLmK4rwUFQw"]
    assert "Mix" in job.view()["note"]


def test_the_same_video_twice_is_one_part(tmp_path):
    job = jobs.Job(["https://youtu.be/fLmK4rwUFQw?si=abc", HIS_LINK,
                    "https://www.youtube.com/watch?v=otherVideo1"], tmp_path)
    assert job.sources == ["https://youtu.be/fLmK4rwUFQw?si=abc", "https://www.youtube.com/watch?v=otherVideo1"]
    assert job.note == "Part 2 was the same video as part 1, so it was left out."
    assert fetch.part_key("https://m.youtube.com/live/fLmK4rwUFQw") == fetch.part_key(HIS_LINK)
    assert fetch.part_key("/Shows/a.mkv") != fetch.part_key("/Shows/b.mkv")


def test_downloader_errors_are_plain(tmp_path, monkeypatch):
    class Site:
        def __init__(self, raw):
            self.raw = raw

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def extract_info(self, url, download):
            raise RuntimeError(self.raw)

    said = {
        "ERROR: [youtube] x: Private video. Sign in if you've been granted access": "private",
        "ERROR: [youtube] x: Sign in to confirm you're not a bot": "bot",
        "ERROR: [youtube] x: Video unavailable": "available",
        "ERROR: Unsupported URL: https://example.com/": "pull from",
        "ERROR: something nobody has seen before": "update the downloader",
    }
    for raw, words in said.items():
        monkeypatch.setattr(fetch, "_ydl", lambda options, raw=raw: Site(raw))
        with pytest.raises(problems.Plain) as caught:
            fetch.download_audio("https://www.youtube.com/watch?v=x", tmp_path / "dl")
        assert words in str(caught.value) and "ERROR" not in str(caught.value)


def test_a_link_that_gives_an_empty_file_says_so(tmp_path, monkeypatch):
    class Site:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def extract_info(self, url, download):
            (tmp_path / "dl").mkdir(exist_ok=True)
            _ff("-f", "lavfi", "-i", "color=c=black:s=160x90:d=3", "-c:v", "libx264", str(tmp_path / "dl" / "source.mp4"))
            return {"title": "x"}

    monkeypatch.setattr(fetch, "_ydl", lambda options: Site())
    with pytest.raises(problems.Plain) as caught:
        fetch.download_audio("https://www.youtube.com/watch?v=x", tmp_path / "dl")
    assert str(caught.value) == problems.LINK_NO_SOUND


# The file --------------------------------------------------------------------------------------------
def test_an_empty_sound_track_is_passed_over(tmp_path):
    """A file listing a 5.1 track with nothing in it, beside a real one: the real one is used."""
    f = tmp_path / "empty-track.mkv"
    _ff("-f", "lavfi", "-i", "color=c=black:s=160x90:d=4", "-f", "lavfi", "-i", "sine=440:d=4",
        "-f", "lavfi", "-i", "anullsrc=cl=5.1:r=48000", "-filter_complex", "[2:a]atrim=end=0[e]",
        "-map", "0:v", "-map", "1:a", "-map", "[e]", "-c:v", "libx264", "-c:a", "aac", str(f))
    assert probe.probe(f)["stream"] == 1


def test_broken_and_silent_files_are_plain(tmp_path):
    whole = tmp_path / "whole.m4a"
    _ff("-f", "lavfi", "-i", "sine=440:d=5", "-c:a", "aac", str(whole))
    broken = tmp_path / "half.m4a"
    broken.write_bytes(whole.read_bytes()[:2000])
    with pytest.raises(problems.Plain, match="broken or only partly downloaded"):
        probe.probe(broken)
    picture_only = tmp_path / "picture.mp4"
    _ff("-f", "lavfi", "-i", "color=c=black:s=160x90:d=3", "-c:v", "libx264", str(picture_only))
    with pytest.raises(problems.NoSound):
        probe.probe(picture_only)


def test_raw_ffmpeg_text_never_reaches_the_screen(tmp_path, monkeypatch):
    raw = ("ffmpeg stopped: r: Invalid argument [aost#0:0/pcm_f32le @ 0x1] Could not open encoder before EOF "
           "Nothing was written into output file, because at least one of its streams received no packets.")

    def breaks(*_args, **_kw):
        raise RuntimeError(raw)

    src = tmp_path / "show.m4a"
    _ff("-f", "lavfi", "-i", "sine=440:d=5", "-c:a", "aac", str(src))
    monkeypatch.setattr(analyze, "analyze", breaks)
    job = jobs.Job(str(src), tmp_path / "home").start()
    assert _wait(job, {"failed", "setlist"}) == "failed"
    message = job.view()["message"]
    assert "ffmpeg" not in message and "aost" not in message and message.endswith(".")
    assert raw in (job.work / "problem.txt").read_text()       # kept for the log


# The parts -------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def two_parts(parts):  # noqa: F811
    files, *_ = parts
    return files[0], files[1]


def test_a_duplicated_part_is_left_out(two_parts, tmp_path):
    first, second = two_parts
    again = tmp_path / "Show (Part 2, again).mp4"
    shutil.copyfile(second, again)
    _, info, joined = joins.combine([(f, probe.probe(f)) for f in (first, second, again)], tmp_path / "join")
    assert info["left_out"] == [3] and info["parts"] == 2
    expected = _sound_seconds(first) + _sound_seconds(second)
    said = [probe.probe(f)["duration"] for f in (first, second)]
    assert abs(info["duration"] - expected) < 0.5, (info["duration"], expected, said)
    assert [j["part"] for j in joined] == [2]


def test_a_part_wholly_inside_the_one_before_is_left_out(two_parts, tmp_path):
    _, second = two_parts
    ending = tmp_path / "Show (last 40 seconds).mkv"
    _ff("-sseof", "-40", "-i", str(second), "-vn", "-c:a", "libopus", "-b:a", "160k", str(ending))
    master, info, joined = joins.combine([(f, probe.probe(f)) for f in (second, ending)], tmp_path / "join")
    assert info["left_out"] == [2] and joined == []
    assert abs(info["duration"] - probe.probe(second)["duration"]) < 0.2


def test_a_job_says_which_part_was_left_out(two_parts, tmp_path):
    first, second = two_parts
    again = SCRATCH / "parts" / "Show (Part 2 copy).mp4"
    if not again.exists():
        shutil.copyfile(second, again)
    job = jobs.Job([str(first), str(second), str(again)], tmp_path / "home").start()
    assert _wait(job, {"setlist", "failed"}, 900) == "setlist", job.message
    assert "Part 3 was already in the part before, so it was left out." in job.view()["note"]
    job.stop()


def test_joins_work_with_an_ffmpeg_that_has_no_soxr(two_parts, tmp_path, monkeypatch):
    """His Mac's ffmpeg (Homebrew) is built without the soxr resampler, and joining a 48 kHz part to a
    44.1 kHz one asked for it: that was the "received no packets" stop. Now the best resampler there is used."""
    from livealbum import extract
    monkeypatch.setattr(extract, "has_soxr", lambda: False)
    assert "soxr" not in extract.resample(48000)
    first, second = two_parts
    master, info, joined = joins.combine([(f, probe.probe(f)) for f in (first, second)], tmp_path / "join")
    expected = _sound_seconds(first) + _sound_seconds(second)
    said = [probe.probe(f)["duration"] for f in (first, second)]
    assert abs(info["duration"] - expected) < 0.5 and len(joined) == 1, (info["duration"], expected, said)


def test_no_step_asks_for_soxr_by_name():
    from conftest import ROOT
    for path in (ROOT / "engine" / "livealbum").glob("*.py"):
        text = path.read_text()
        if path.name != "extract.py":
            assert "resampler=soxr" not in text, f"{path.name} names soxr: use extract.resample()"


def test_a_soundless_download_is_tried_once_more_another_way(tmp_path, monkeypatch):
    asked = []

    class Site:
        def __init__(self, options):
            self.fmt = options["format"]

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def extract_info(self, url, download):
            asked.append(self.fmt)
            out = tmp_path / "dl" / "source.m4a"
            out.parent.mkdir(exist_ok=True)
            if len(asked) == 1:       # the first answer has a picture and no sound
                _ff("-f", "lavfi", "-i", "color=c=black:s=160x90:d=3", "-c:v", "libx264", str(out.with_suffix(".mp4")))
            else:
                _ff("-f", "lavfi", "-i", "sine=440:d=3", "-c:a", "aac", str(out))
            return {"title": "x"}

    monkeypatch.setattr(fetch, "_ydl", Site)
    path, _ = fetch.download_audio("https://www.youtube.com/watch?v=x&list=RDx", tmp_path / "dl")
    assert len(asked) == 2 and asked[0] == "bestaudio/best" and path.suffix == ".m4a"
