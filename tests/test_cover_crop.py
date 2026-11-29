"""Check 19: his own framing of the cover. Zoomed in, moved, or zoomed out past the picture with white around it."""
import subprocess

import numpy as np
import pytest

from livealbum import cover


def _picture(path, w=800, h=400):
    # Left half red, right half blue: easy to tell which part of the picture landed where.
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=red:s={w // 2}x{h}:d=1",
                    "-f", "lavfi", "-i", f"color=c=blue:s={w // 2}x{h}:d=1", "-filter_complex", "hstack",
                    "-frames:v", "1", "-q:v", "2", str(path)], check=True)
    return path


def _pixels(path):
    w, h = cover.size(path)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3).astype(int)


def _is(px, colour):
    want = {"red": (255, 0, 0), "blue": (0, 0, 255), "white": (255, 255, 255)}[colour]
    return np.abs(px - want).max() < 40


@pytest.fixture
def work(tmp_path):
    (tmp_path / "covers").mkdir()
    pic = _picture(tmp_path / "pic.jpg")
    return tmp_path, {"id": "own1", "file": str(pic), "full": str(pic), "from": "Your picture"}


def test_plain_crop_is_the_centre_square(work):
    folder, base = work
    made = cover.crop(folder, base, 1, 0, 0)
    px = _pixels(made["file"])
    assert px.shape[:2] == (400, 400)          # the short side, never upscaled
    assert _is(px[200, 20], "red") and _is(px[200, 380], "blue")


def test_moved_picture_shows_only_the_red_half(work):
    folder, base = work
    made = cover.crop(folder, base, 1, 0.5, 0)   # picture centre pushed half a square right
    px = _pixels(made["file"])
    assert _is(px[200, 20], "red") and _is(px[200, 380], "red")


def test_zoomed_out_past_the_picture_leaves_white(work):
    folder, base = work
    made = cover.crop(folder, base, 0.5, 0, 0)
    px = _pixels(made["file"])
    assert _is(px[10, 200], "white") and _is(px[390, 200], "white")    # above and below the picture
    assert _is(px[200, 10], "red") and _is(px[200, 390], "blue")       # the whole width shows
    assert made["crop"] == {"zoom": 0.5, "x": 0.0, "y": 0.0}


def test_zoomed_in_is_closer_and_not_upscaled(work):
    folder, base = work
    made = cover.crop(folder, base, 2, 0, 0)
    px = _pixels(made["file"])
    assert px.shape[:2] == (300, 300)          # 200 px of picture, held at the 300 px floor
    assert _is(px[150, 20], "red") and _is(px[150, 280], "blue")
    small = _pixels(made["small"])
    assert small.shape[1] == 360


def test_layout_math():
    side, w, h, left, top = cover.layout(1600, 900, 1, 0, 0)
    assert (side, h, top) == (900, 900, 0) and left == round(450 - w / 2)
    assert cover.layout(1600, 900, 0.5, 0, 0)[0] == 900
