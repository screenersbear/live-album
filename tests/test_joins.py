"""Check 4: one show from several parts. His ask: "if a performance that goes together was spread across a
couple videos", they become one album.

A club show is cut into three videos the way they turn up online: part 1 is Opus at 48 kHz and stops in
the middle of a song, part 2 is AAC at 44.1 kHz, and part 3 starts with the last 3 seconds of part 2 again.
The joined show must line up with the original, with the repeat taken out, no song blended or merged,
and the song that runs across a join marked for a listen.
"""
import json
import subprocess
import time
from pathlib import Path

import pytest

from conftest import SCRATCH, show
from livealbum import extract, fetch, jobs, joins, probe, settings

REPEAT = 3.0


def _cut(wav, start, end, out, codec, rate):
    span = f"atrim=start_sample={round(start * 48000)}" + (f":end_sample={round(end * 48000)}" if end else "")
    # The test parts are made with soxr where this ffmpeg has it (Homebrew's doesn't), else ffmpeg's own resampler.
    how = ":resampler=soxr" if extract.has_soxr() else ""
    resample = f",aresample={rate}{how}" if rate != 48000 else ""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=0x13803F:s=320x180:r=5",
                    "-i", str(wav), "-filter_complex", f"[1:a]{span},asetpts=PTS-STARTPTS{resample}[a]",
                    "-map", "0:v", "-map", "[a]", "-shortest", "-c:v", "libx264", "-preset", "ultrafast",
                    "-c:a", codec, "-b:a", "160k", str(out)], check=True)
    return out


@pytest.fixture(scope="module")
def parts():
    """Three videos of one club show, and where the joins truly fall in the original."""
    source, truth = show("club", 7, "pcm")
    folder = SCRATCH / "parts"
    folder.mkdir(exist_ok=True)
    total = probe.probe(source)["duration"]
    split1 = round((truth[2]["sound_start"] + truth[2]["sound_end"]) / 2, 3)   # in the middle of song 3
    split2 = round(truth[4]["end"] + 12, 3)                                       # in the long encore break
    made = folder / "made.json"
    if not made.exists():
        _cut(source, 0, split1, folder / "Show (Part 1).mkv", "libopus", 48000)
        _cut(source, split1, split2, folder / "Show (Part 2).mp4", "aac", 44100)
        _cut(source, split2 - REPEAT, None, folder / "Show (Part 3).mkv", "libopus", 48000)
        made.write_text("{}")
    files = [folder / "Show (Part 1).mkv", folder / "Show (Part 2).mp4", folder / "Show (Part 3).mkv"]
    return files, truth, (split1, split2), total


@pytest.fixture(scope="module")
def combined(parts, tmp_path_factory):
    files, *_ = parts
    work = tmp_path_factory.mktemp("join")
    return joins.combine([(f, probe.probe(f)) for f in files], work)


def test_joined_show_is_as_long_as_the_original(parts, combined):
    _, _, _, total = parts
    _, info, _ = combined
    assert abs(info["duration"] - total) < 0.05, (info["duration"], total)


def test_joins_land_where_the_parts_meet_and_the_repeat_is_taken_out(parts, combined):
    _, _, (split1, split2), _ = parts
    _, info, found = combined
    assert [j["part"] for j in found] == [2, 3]
    assert abs(found[0]["at"] - split1) < 0.05 and found[0]["repeat_trimmed"] == 0
    assert abs(found[1]["at"] - split2) < 0.15
    assert abs(found[1]["repeat_trimmed"] - REPEAT) < 0.05


@pytest.mark.parametrize("which", [0, 1])
def test_the_sound_runs_on_across_each_join_like_the_original(parts, combined, which):
    """Two seconds either side of each join match the original show (the repeat gone, nothing missing)."""
    import numpy as np
    from livealbum import extract
    files, _, _, _ = parts
    source, _ = show("club", 7, "pcm")
    master, _, found = combined
    j = found[which]
    here = extract.exact(master, j["sample"] - 96000, 192000).mean(axis=1).astype(float)
    there = extract.exact(source, j["sample"] - 96000 - 4800, 192000 + 9600).mean(axis=1).astype(float)
    where, score = joins._match(here, there)
    assert abs(where - 4800) <= 2 and score > 0.99, (where - 4800, score)


def test_never_worse_than_the_best_part(combined):
    _, info, _ = combined
    assert info["sample_rate"] == 48000 and info["channels"] == 2
    assert info["parts"] == 3 and "AAC" in info["codec_name"] and "Opus" in info["codec_name"]


def _wait(job, stages, most=900):
    end = time.time() + most
    while job.stage not in stages and time.time() < end:
        time.sleep(0.3)
    return job.stage


@pytest.fixture(scope="module")
def joined_job(parts, tmp_path_factory):
    import os
    home = tmp_path_factory.mktemp("home")
    os.environ["LIVEALBUM_HOME"] = str(home)
    os.environ["BRAIN_CONNECTED_DIR"] = str(home / "brain")
    settings.save({"output": str(home / "Albums")})
    files, *_ = parts
    job = jobs.Job([str(f) for f in files], settings.support()).start()
    assert _wait(job, ("setlist", "failed", "stopped")) == "setlist", job.message
    return job


def test_a_song_never_breaks_at_a_join(parts, joined_job):
    _, truth, _, _ = parts
    tracks = joined_job.data["tracks"]
    cuts = [t["start"] for t in tracks[1:]]
    for song in truth:
        inside = [round(c, 3) for c in cuts if song["sound_start"] + 0.02 < c < song["sound_end"] - 0.02]
        assert not inside, f"{song['name']} is cut at {inside}"
    for a, b in zip(truth, truth[1:]):
        assert [c for c in cuts if a["sound_end"] - 0.03 <= c <= b["sound_start"] + 0.03], \
            f"{a['name']} and {b['name']} ended up in one track"
    assert sum(t["type"] == "song" for t in tracks) == len(truth)


def test_the_song_across_a_join_is_marked_for_a_listen(parts, joined_job):
    _, _, (split1, _), _ = parts
    across = [t for t in joined_job.data["tracks"] if t["start"] < split1 < t["end"]]
    assert across and across[0]["type"] == "song"
    assert across[0].get("join_at") and "part 1 into part 2" in across[0]["check"]


def test_the_window_sees_the_joins_and_the_parts(joined_job):
    view = joined_job.view()
    assert len(view["joins"]) == 2 and len(view["sources"]) == 3
    assert view["about"].startswith("3 parts joined")
    assert view["album"]["album"] == "Show", "the (Part 1) label should be left out of the album name"
    assert not view["suggested"]["original"]["available"]


def test_a_joined_album_presses_and_passes_every_check(joined_job):
    view = joined_job.view()
    joined_job.make({"artist": "Test", "album": "Joined"}, {"flac": {"on": True}, "mp3": {"on": False}},
                    view["cover"])
    assert _wait(joined_job, ("done", "failed", "stopped")) == "done", joined_job.message
    assert joined_job.result["all_ok"], [c for c in joined_job.result["checks"] if not c["ok"]]
