"""His words, Nov 30: "can we add an option to add fade ins and outs?", then "have an auto fadeout at the end and
fade in at beginning of a long show where it's not just one song by default".

The album fades in and out by default when it holds more than one song; a single song gets none. Every track, or
one track, can fade too. Each change goes through Undo, and the fades are pressed into the FLAC (and MP3): silent
at the edges, untouched to the last bit everywhere else.
"""
import wave
from pathlib import Path

import numpy as np

from livealbum import export, fades, settings, verify
from test_undo import _job

RATE = 48000


def test_a_show_of_several_songs_fades_in_and_out_and_a_single_song_does_not(tmp_path):
    job = _job(tmp_path)
    fades.start(job.data, settings.load())
    assert fades.of(job.data) == {"first_in": 2.0, "last_out": 5.0, "every": 0.0}
    eff = fades.effective(job.data)
    assert eff["t1"] == (2.0, 0.0) and eff["t5"] == (0.0, 5.0) and eff["t3"] == (0.0, 0.0)   # between songs: none
    one = {"tracks": [{"id": "t1", "type": "song", "start": 0.0, "end": 300.0}]}
    fades.start(one, settings.load())
    assert fades.effective(one) == {"t1": (0.0, 0.0)}


def test_the_album_fades_follow_the_first_and_last_tracks_on_the_album(tmp_path):
    job = _job(tmp_path)
    fades.start(job.data, settings.load())
    job.edit({"do": "keep", "id": "t5", "keep": False})
    assert fades.effective(job.data)["t4"] == (0.0, 5.0) and "t5" not in fades.effective(job.data)


def test_every_track_and_one_track_and_undo(tmp_path):
    job = _job(tmp_path)
    fades.start(job.data, settings.load())
    job.edit({"do": "fades", "every": 1})
    assert fades.effective(job.data)["t3"] == (1.0, 1.0) and fades.effective(job.data)["t1"] == (2.0, 1.0)
    job.edit({"do": "fade", "id": "t3", "fade_out": 8})
    assert fades.effective(job.data)["t3"] == (1.0, 8.0)
    job.edit({"do": "fades", "first_in": 0, "last_out": 0})
    assert fades.effective(job.data)["t1"] == (1.0, 1.0)
    assert [w for _, w in job.undo] == ["the album's fades", "the fades on track 3", "the album's fades"]
    job.step_back()
    job.step_back()
    assert fades.effective(job.data)["t3"] == (1.0, 1.0) and job.data["fades"]["first_in"] == 2.0
    assert '"fade_at": fades.effective(d)' in (Path(__file__).parents[1] / "engine/livealbum/jobs.py").read_text()


def test_fades_never_run_past_a_track():
    data = {"fades": {"first_in": 0, "last_out": 0, "every": 0},
            "tracks": [{"id": "t1", "type": "song", "start": 0.0, "end": 4.0, "fade_in": 3, "fade_out": 3}]}
    a, b = fades.effective(data)["t1"]
    assert a + b <= 4.0 + 1e-6 and a == b


def _master(path, seconds=12.0):
    """A 24-bit tone, loud all the way through."""
    t = np.arange(int(seconds * RATE)) / RATE
    value = (np.sin(2 * np.pi * 440 * t) * 0.5 * (1 << 23)).astype(np.int32)
    raw = np.stack([value & 0xFF, (value >> 8) & 0xFF, (value >> 16) & 0xFF], axis=1).astype(np.uint8).tobytes()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(3)
        w.setframerate(RATE)
        w.writeframes(raw)
    return path


def test_fades_are_pressed_into_the_flac_and_the_rest_is_untouched(tmp_path):
    master = _master(tmp_path / "master.wav")
    track = lambda n, a, b: {"id": f"t{n}", "type": "song", "start": a, "end": b, "start_sample": int(a * RATE),
                             "title": f"Song {n}", "keep": True}
    job = {"master": str(master), "rate": RATE, "peak": 0.5, "tracks": [track(1, 0.0, 6.0), track(2, 6.0, 12.0)],
           "fades": {"first_in": 2.0, "last_out": 3.0, "every": 0.0}}
    files, pressed = export.press(job, {}, {"flac": {"on": True, "bits": 24, "level": 5}}, tmp_path / "album")
    assert [t["fade"][:2] for t in pressed] == [(2.0, 0.0), (0.0, 3.0)]
    for path, t in zip(files["flac"], pressed):
        ok, says = verify.check_flac(Path(path), str(master), t, 1, RATE, 24)
        assert ok and "outside its fade" in says, says
    first = np.frombuffer(verify._decoded_frames(files["flac"][0]), dtype="<f4")
    last = np.frombuffer(verify._decoded_frames(files["flac"][1]), dtype="<f4")
    assert np.max(np.abs(first[:480])) < 0.01 and np.max(np.abs(first[3 * RATE:4 * RATE])) > 0.45   # in from silence
    assert np.max(np.abs(last[-480:])) < 0.01 and np.max(np.abs(last[:RATE])) > 0.45                 # out to silence
    assert 0.1 < np.max(np.abs(first[RATE - 240:RATE + 240])) < 0.45                                  # halfway up


def test_the_screen_shows_and_plays_the_fades():
    ui = Path(__file__).parents[1] / "ui"
    js = (ui / "js" / "fades.js").read_text()
    assert "fadesPart" in (ui / "js" / "setlist.js").read_text() and "trackFades(job, t)" in (ui / "js" / "fixes.js").read_text()
    assert "drawFades(" in (ui / "js" / "wave.js").read_text() and "drawFades(" in (ui / "js" / "listen-draw.js").read_text()
    assert "fadeGainAt" in (ui / "js" / "stream.js").read_text() and "fadeGainAt" in (ui / "js" / "listen.js").read_text()
    assert "Math.sin(" in js and "#FFD100" not in js                    # the same quarter-sine as the files
    assert 'href="fades.css"' in (ui / "index.html").read_text() and "album_fade_in" in (ui / "js" / "panels.js").read_text()
