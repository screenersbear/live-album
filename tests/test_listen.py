"""His ask, Nov 30: "'listen' next to '0:20 of talking..' and then 'listen to the cut' are throwing me off ...
I can't really see where it is. it would be more helpful maybe if a popup appears that shows the wave of that clip
and what's playing"

Every listen button says what it plays and opens the box that shows it; the cut row's second Join is gone, since
"Join onto ..." on the track below does the same and says which name stays.
"""
import re
from pathlib import Path

UI = Path(__file__).resolve().parents[1] / "ui"
JS = UI / "js"


def test_every_listen_says_what_it_plays_and_opens_the_box():
    rows = (JS / "setlist.js").read_text() + (JS / "fixes.js").read_text()
    assert "Listen to the cut" not in rows and '"Listen")' not in rows
    for words in ("Hear where ${short(", "Hear the talk", "Hear it", "Hear the start of track"):
        assert words in rows
    assert rows.count("Listen.open(") == 4                       # the cut, the talk, a talky track, a track's start
    assert "Player.play(" not in (JS / "fixes.js").read_text()


def test_one_way_to_join():
    setlist = (JS / "setlist.js").read_text()
    assert 'do: "join"' not in setlist and "join-cut" not in setlist
    assert "join-cut" not in (UI / "app.css").read_text()


def test_the_box_marks_the_spot_and_runs_a_line_across():
    box, draw = (JS / "listen.js").read_text(), (JS / "listen-draw.js").read_text()
    assert "showModal" in box and "requestAnimationFrame" in box and "/api/peaks" in box
    assert 'kind === "cut"' in box and 'do: "move"' in box and "Listen.show(true)" in box   # moves inside, plays again
    assert 'do: "move_talk"' in box and 'do: "split_talk"' in box
    assert "clip.cut" in draw and "clip.span" in draw and "now >= clip.from" in draw
    html = (UI / "index.html").read_text()
    assert html.index("js/listen.js") < html.index("js/setlist.js") and "listen.css" in html


def test_the_box_keeps_to_his_colours_and_small_files():
    css = (UI / "listen.css").read_text()
    colours = set(re.findall(r"#[0-9A-Fa-f]{6}", css + (JS / "listen.js").read_text() + (JS / "listen-draw.js").read_text()))
    assert colours <= {"#FFD100", "#313D45", "#13803F", "#FAFAF7"}
    assert "var(--green)" in css and "blur" not in css               # a hard printed edge, no soft shadow
    for f in ("listen.js", "listen-draw.js", "fixes.js", "setlist.js"):
        assert len((JS / f).read_text().splitlines()) <= 300
