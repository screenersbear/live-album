"""His ask, Nov 30: "'listen' next to '0:20 of talking..' and then 'listen to the cut' are throwing me off ...
I can't really see where it is. it would be more helpful maybe if a popup appears that shows the wave of that clip
and what's playing"

Then: "so you can see maybe an overlap to the next clip and THERE you can nudge it to be more or less. maybe the end
of talk listen and moving and making its own track can be in the main bubble"

Every listen button says what it plays. The cut's opens the box that shows the two tracks meeting, with the moves in
it; the talk's plays in its row, beside Move onto and Its own track. The cut row's second Join is gone, since
"Join onto ..." on the track below does the same and says which name stays.
"""
import re
from pathlib import Path

UI = Path(__file__).resolve().parents[1] / "ui"
JS = UI / "js"


def test_every_listen_says_what_it_plays_and_the_cut_opens_the_box():
    rows = (JS / "setlist.js").read_text() + (JS / "fixes.js").read_text()
    assert "Listen to the cut" not in rows and '"Listen")' not in rows
    for words in ("Hear where ${short(", "Hear the talk", "Hear it", "Play track ${t.number}, start to end"):
        assert words in rows
    assert rows.count("Listen.open(") == 1 and 'Listen.open({ kind: "cut"' in rows
    fixes = (JS / "fixes.js").read_text()
    talk = fixes.split("function talkLine")[1].split("function joinLine")[0]
    assert "ShowPlay.toggleFor(" in talk and "move_talk" in talk and "split_talk" in talk     # the talk stays in its row


def test_one_way_to_join():
    setlist = (JS / "setlist.js").read_text()
    assert 'do: "join"' not in setlist and "join-cut" not in setlist
    assert "join-cut" not in (UI / "app.css").read_text()


def test_the_box_marks_the_spot_and_runs_a_line_across():
    box, draw = (JS / "listen.js").read_text(), (JS / "listen-draw.js").read_text()
    assert "showModal" in box and "requestAnimationFrame" in box and "/api/peaks" in box
    assert 'kind === "cut"' in box and 'do: "move"' in box and "Listen.show(true)" in box   # moves inside, plays again
    assert "move_talk" not in box and '" ends"' in draw and '" starts"' in draw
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


def test_the_talk_choices_are_on_the_drop_screen_and_in_settings():
    choices, drop = (JS / "choices.js").read_text(), (JS / "drop.js").read_text()
    assert "talkChoices()" in drop and "cut_talk" in choices and "talk_min" in choices and "Before it listens" in choices
    assert "cut_talk" in (JS / "panels.js").read_text()
    assert "Left off: Cut out the talking is ticked" in (JS / "setlist.js").read_text()
    for f in ("drop.js", "choices.js", "panels.js"):
        assert len((JS / f).read_text().splitlines()) <= 300


def test_listen_here_plays_on_until_stopped():
    """His words: "it doesnt play long and keeps stopping after a few seconds so you can't hear the whole thing"."""
    stream, setlist = (JS / "stream.js").read_text(), (JS / "setlist.js").read_text()
    assert "ShowPlay.toggle()" in setlist and "Player.play(hear, LA.playhead, 10" not in setlist
    assert "node.start(ShowPlay.t0 + n * SHOW_PIECE)" in stream            # pieces laid end to end, no gap
    assert "ShowPlay.from + n * SHOW_PIECE < end" in stream and "job.duration;" in stream   # on to the end of the show
    assert 'e.code !== "Space"' in stream
    assert "ShowPlay.now()" in (JS / "wave.js").read_text()                # the running line on the strip
    assert "ShowPlay.stop()" in (JS / "api.js").read_text()                # one thing plays at a time


def test_a_cuts_arrowhead_drags_the_cut():
    """His words: "allow clicking the arrowhead at the top of the wave form to let you move that cut"."""
    wave = (JS / "wave.js").read_text()
    assert "function cutHandleAt" in wave and "setPointerCapture" in wave
    assert 'edit(null, { do: "move", index: i, seconds: moved.t }' in wave            # through edit, so Undo has it
    assert 'Listen.open({ kind: "cut", i })' in wave                                  # a plain click hears it
    assert "LA.dragCut" in wave and "tag(g, `Cut ${i} · ${clock(at, true)}`" in wave   # the time while dragging


def test_every_play_on_the_list_plays_to_the_end_unless_stopped():
    rows = (JS / "setlist.js").read_text() + (JS / "fixes.js").read_text()
    assert "Player.play(" not in rows                               # the short, capped player is only the cut box now
    assert "Math.min(10" not in rows and "Math.min(12" not in rows and "Math.min(30" not in rows
    assert rows.count("ShowPlay.toggleFor(") >= 3                    # track, Hear it, Hear the talk
    stream = (JS / "stream.js").read_text()
    assert "ShowPlay.until" in stream and "ShowPlay.toggleFor" in stream and "data-play" in stream


def test_see_in_timeline_on_every_track_and_its_talk():
    setlist, fixes, wave = ((JS / f).read_text() for f in ("setlist.js", "fixes.js", "wave.js"))
    assert "seeLink(job, t.start, t.end" in setlist                  # under each track's title
    assert "seeInTimeline(job, from, to" in fixes                   # beside the talk
    assert '"See in timeline"' in setlist and "Zoom here" not in setlist and "Show on the strip" not in setlist
    see = fixes.split("function seeInTimeline")[1]
    assert "setWaveView" in see and "scrollIntoView" in see and "LA.highlight" in see
    assert "LA.highlight" in wave and "255, 209, 0" in wave         # the stretch shaded mango on the strip
