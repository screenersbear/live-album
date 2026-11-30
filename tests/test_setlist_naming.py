"""His asks, Nov 29: "the set list thing should be placed earlier when you're able to name the songs. also, when
it does it, it should skip silence files and not apply a setlist name to that. it should still let you name
those but also not fill them with a song title." And: "a generic term for no music files? like "speech 1,"
etc. or "audience"".

So: parts with no music are named Speech 1, Audience 1, Silence 1…, a setlist only names songs, a piece of
silence cut off a song stops being a song, and every one of them can still be named by hand.
"""
import subprocess

import numpy as np

from livealbum import analyze, edits, fetch, setlist_import as si

from conftest import SCRATCH, show
from make_concert import RATE

BARS = 100


def _strip(duration, parts):
    """A waveform strip and music/talk scores, painted from (start, end, kind) with kind music/talk/crowd/quiet."""
    peaks, music, speech = [0.3] * BARS, [0.0] * BARS, [0.0] * BARS
    step = duration / BARS
    for start, end, kind in parts:
        for i in range(int(start / step), int(end / step)):
            music[i] = 0.9 if kind == "music" else 0.0
            speech[i] = 0.8 if kind == "talk" else 0.0
            peaks[i] = {"music": 0.8, "talk": 0.4, "crowd": 0.3, "quiet": 0.005}[kind]
    return {"duration": duration, "peaks": peaks, "scores": {"music": music, "speech": speech}}


def _track(n, kind, start, end, title=""):
    return {"id": f"t{n}", "type": kind, "start": float(start), "end": float(end), "title": title,
            "title_from": "default" if title else "", "check": "", "keep": True, "label": ""}


def _night():
    """Song, talk, song, silence (marked a song by a cut), applause, song, silence."""
    parts = [(0, 200, "music"), (200, 260, "talk"), (260, 460, "music"), (460, 520, "quiet"),
             (520, 560, "crowd"), (560, 760, "music"), (760, 800, "quiet")]
    data = _strip(800, parts)
    data["tracks"] = [_track(1, "song", 0, 200), _track(2, "banter", 200, 260), _track(3, "song", 260, 460),
                      _track(4, "song", 460, 520), _track(5, "crowd", 520, 560), _track(6, "song", 560, 760),
                      _track(7, "crowd", 760, 800)]
    analyze.name_tracks(data["tracks"], data)
    return data


def test_parts_with_no_music_get_speech_audience_and_silence_names():
    data = _night()
    names = [t["title"] for t in data["tracks"]]
    assert names == ["Song 1", "Speech 1", "Song 2", "Song 3", "Audience 1", "Song 4", "Silence 1"]


def test_a_setlist_skips_silence_talk_and_crowd():
    data = _night()
    said = si.apply(data, {}, si.read("Wildflower\nBanter\nNight Drive\nPaper Moons\nSpeech\n"))
    names = [(t["type"], t["title"], t["title_from"]) for t in data["tracks"]]
    assert names == [("song", "Wildflower", "setlist"), ("banter", "Speech 1", "default"),
                     ("song", "Night Drive", "setlist"), ("crowd", "Silence 1", "default"),
                     ("crowd", "Audience 1", "default"), ("song", "Paper Moons", "setlist"),
                     ("crowd", "Silence 2", "default")]
    assert said == ("3 titles placed from the setlist. 4 parts with no music skipped. Track 4 had no music in it, "
                    "so it is no longer counted as a song.")


def test_parts_with_no_music_can_still_be_named_and_keep_the_name():
    data = _night()
    si.apply(data, {}, {"songs": ["A", "B", "C"]})
    silence = data["tracks"][3]
    edits.set_title(data, silence["id"], "Tuning up")
    edits.set_title(data, data["tracks"][1]["id"], "Hello, London")
    si.apply(data, {}, {"songs": ["A", "B", "C"]})
    assert silence["title"] == "Tuning up" and silence["title_from"] == "typed"
    assert data["tracks"][1]["title"] == "Hello, London"
    assert [t["title"] for t in data["tracks"] if t["type"] == "song"] == ["A", "B", "C"]


def test_a_part_he_calls_a_song_gets_a_setlist_title_even_if_quiet():
    data = _night()
    edits.set_type(data, "t7", "song")            # his choice: a quiet song after all
    si.apply(data, {}, {"songs": ["A", "B", "C", "D", "E"]})
    assert data["tracks"][-1]["title"] == "D" and data["tracks"][-1]["type"] == "song"


def test_default_names_stay_in_order_after_a_join():
    data = _night()
    data["master"], data["rate"], data["channels"] = None, 48000, 2
    edits.join(data, 2)                           # Speech 1 and Song 2: the song stays, the speech rides on it
    assert [t["title"] for t in data["tracks"]][:4] == ["Song 1", "Song 2", "Song 3", "Audience 1"]


def test_lines_that_are_not_songs_are_left_out_of_a_paste():
    assert si.read("1. Wildflower\n2. Banter\nSpeech 2\nApplause\nSilence\n3. Night Drive")["songs"] == \
        ["Wildflower", "Night Drive"]


# --- A real show with talking, applause and 40 s of dead silence -------------------------------------------

def _show_with_silence():
    """The club show with 40 s of digital silence put in before its third song."""
    source, truth = show("club", 7, "pcm")
    out = SCRATCH / "club-7-silence"
    out.mkdir(parents=True, exist_ok=True)
    wav = out / "club-with-silence.wav"
    at = truth[2]["start"]
    if not wav.exists():
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(source), "-filter_complex",
                        f"[0:a]atrim=0:{at},asetpts=N/SR/TB,aformat=sample_fmts=s32:channel_layouts=stereo[a];"
                        f"[0:a]atrim={at},asetpts=N/SR/TB,aformat=sample_fmts=s32:channel_layouts=stereo[b];"
                        f"anullsrc=r={RATE}:cl=stereo,atrim=0:40,aformat=sample_fmts=s32:channel_layouts=stereo[q];"
                        f"[a][q][b]concat=n=3:v=0:a=1[o]",
                        "-map", "[o]", "-c:a", "pcm_s24le", str(wav)], check=True)
    return wav, at


def test_a_real_show_names_its_quiet_parts_and_the_setlist_skips_them():
    wav, at = _show_with_silence()
    data = analyze.analyze(str(wav), fetch.file_meta(wav), wav.parent / "work")
    tracks = data["tracks"]
    songs = [t for t in tracks if t["type"] == "song"]
    rest = [t for t in tracks if t["type"] != "song"]
    assert len(songs) >= 5 and rest
    # The 40 s of silence sits in its own part, called Silence.
    quiet = [t for t in rest if t["start"] <= at + 20 <= t["end"]]
    assert quiet and quiet[0]["title"].startswith("Silence "), [(t["type"], t["title"]) for t in tracks]
    assert {t["title"].rsplit(" ", 1)[0] for t in rest} <= {"Speech", "Audience", "Silence"}

    album = {"album": "Live"}
    titles = ["Wildflower", "Night Drive", "Paper Moons", "Last Light", "Home Again", "Rock & Roll Heart"][:len(songs)]
    said = si.apply(data, album, {"songs": titles})
    assert said.startswith(f"{len(titles)} titles placed from the setlist.")
    assert [t["title"] for t in tracks if t["type"] == "song"] == titles
    assert not any(t["title_from"] == "setlist" for t in tracks if t["type"] != "song")

    # Join the silence onto the song before it, then cut it off again: the piece is silence, not a song.
    i = tracks.index(quiet[0])
    edits.join(data, i)
    song_before = tracks[i - 1]
    assert song_before["end"] > at + 35
    edits.add_cut(data, at + 2, None)
    piece = next(t for t in tracks if t["start"] <= at + 20 <= t["end"])
    assert piece["type"] == "crowd" and piece["title"].startswith("Silence ")
    assert song_before["type"] == "song" and song_before["title"] in titles
    # And the next paste still lands only on the songs.
    si.apply(data, album, {"songs": titles})
    assert [t["title"] for t in tracks if t["type"] == "song"] == titles
    assert piece["title"].startswith("Silence ")
    assert np.isclose(sum(t["end"] - t["start"] for t in tracks), data["duration"], atol=0.01)
