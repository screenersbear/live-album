"""His ask, Nov 30: "can you make the green in the live album have a worn record texture like this?"

The wear is drawn from noise in one small file, sits only on the big green, and never covers a photo.
"""
import re
from pathlib import Path

UI = Path(__file__).resolve().parents[1] / "ui"


def test_the_wear_is_drawn_not_a_photo():
    svg = (UI / "wear.svg").read_text()
    assert len(svg) < 8000
    assert "feTurbulence" in svg and "<image" not in svg and "href" not in svg and "data:" not in svg
    assert re.findall(r"#[0-9A-Fa-f]{6}", svg) == ["#FAFAF7"] * len(re.findall(r"#[0-9A-Fa-f]{6}", svg))


def test_the_wear_sits_on_the_big_green_only():
    css = (UI / "app.css").read_text()
    rules = [block for block in re.findall(r"([^{}]+)\{([^}]*)\}", css) if "wear.svg" in block[1]]
    assert sorted(sel.strip().split("\n")[-1].strip() for sel, _ in rules) == [".cover-big", ".sleeve"]
    for _, body in rules:
        assert "var(--green)" in body                     # still the print green underneath
    assert "object-fit: cover" in css.split(".cover-big img")[1].split("}")[0]   # a chosen cover covers it
