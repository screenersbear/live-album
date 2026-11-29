"""Check 7: his setlist, pasted in. "if I can get the setlist ... import a setlist for it to auto apply and
then I can correct anything". Text or a setlist.fm link; titles go onto the songs in order, banter and
crowd keep their names, no cut moves, and a count that doesn't match is said plainly.
"""
import copy

import pytest

from livealbum import problems, setlist_import as si

PASTED = """Setlist
1. Intro Tape (0:45)
01 - Wildflower 4:12
2) Night Drive
• Paper Moons [5:01]
Encore:
Encore 1: Last Light
E2 - Home Again Play Video
"""

PAGE = """<html><head><meta property="og:title" content="The Night Owls Concert Setlist at The Roundhouse, London, England on November 23, 2024 | setlist.fm">
<title>The Night Owls Concert Setlist at The Roundhouse, London, England on November 23, 2024 | setlist.fm</title></head>
<body><ol class="songsList">
<li class="setlistParts song"><div class="songPart"><a class="songLabel" href="/stats/songs?x=1">Wildflower</a></div></li>
<li class="setlistParts song"><div class="songPart"><a class="songLabel" href="/x">Night Drive</a></div></li>
<li class="setlistParts tape"><div class="songPart"><span>Tape</span></div></li>
<li class="setlistParts encore">Encore:</li>
<li class="setlistParts song"><div class="songPart"><a class="songLabel" href="/y">Rock &amp; Roll Heart</a></div></li>
</ol></body></html>"""

LINK = "https://www.setlist.fm/setlist/the-night-owls/2024/the-roundhouse-london-england-1234abcd.html"


def _show(songs, banter_after=(1,)):
    tracks, n = [], 0
    for k in range(songs):
        n += 1
        tracks.append({"id": f"t{n}", "number": n, "type": "song", "start": k * 300.0, "end": k * 300 + 240.0,
                       "title": f"Track {n}", "title_from": "default", "check": "", "keep": True})
        if k + 1 in banter_after:
            n += 1
            tracks.append({"id": f"t{n}", "number": n, "type": "banter", "start": k * 300 + 240.0,
                           "end": k * 300 + 300.0, "title": "Talk", "title_from": "default", "check": "", "keep": True})
    return {"tracks": tracks}


def test_pasted_text_is_tidied():
    assert si.read(PASTED)["songs"] == ["Wildflower", "Night Drive", "Paper Moons", "Last Light",
                                        "Home Again"]


def test_a_setlistfm_link_is_read_without_an_account():
    asked = []
    found = si.read(LINK, get=lambda url: asked.append(url) or PAGE)
    assert asked == [LINK]
    assert found == {"songs": ["Wildflower", "Night Drive", "Rock & Roll Heart"], "artist": "The Night Owls",
                     "venue": "The Roundhouse, London, England", "date": "2024-11-23"}


def test_other_links_and_empty_pastes_are_plain():
    with pytest.raises(problems.Plain, match="isn't a setlist.fm setlist link"):
        si.read("https://www.setlist.fm/search?query=owls", get=lambda u: PAGE)
    with pytest.raises(problems.Plain, match="No songs found"):
        si.read("Encore:\n\nSet 2\n")


def test_titles_go_on_songs_in_order_and_nothing_is_recut():
    data, album = _show(3), {"artist": "", "album": "Live", "venue": "", "date": ""}
    cuts = [(t["start"], t["end"]) for t in data["tracks"]]
    said = si.apply(data, album, si.read(LINK, get=lambda u: PAGE))
    songs = [t["title"] for t in data["tracks"] if t["type"] == "song"]
    assert songs == ["Wildflower", "Night Drive", "Rock & Roll Heart"]
    assert next(t for t in data["tracks"] if t["type"] == "banter")["title"] == "Speech 1"
    assert [(t["start"], t["end"]) for t in data["tracks"]] == cuts
    assert album == {"artist": "The Night Owls", "album_artist": "The Night Owls",
                     "album": "Live at The Roundhouse, London, England", "venue": "The Roundhouse, London, England",
                     "date": "2024-11-23"}
    assert said == "3 titles placed from the setlist. 1 part with no music skipped."


def test_more_songs_on_the_setlist_than_in_the_show():
    data = _show(2)
    said = si.apply(data, {}, {"songs": ["A", "B", "C"]})
    assert said.startswith("Setlist has 3 songs, the show has 2.") and "not placed: C" in said
    assert [t["title"] for t in data["tracks"] if t["type"] == "song"] == ["A", "B"]


def test_fewer_songs_on_the_setlist_than_in_the_show():
    data = _show(3)
    said = si.apply(data, {}, {"songs": ["A", "B"]})
    assert said.startswith("Setlist has 2 songs, the show has 3.")
    last = [t for t in data["tracks"] if t["type"] == "song"][-1]
    assert last["title"] == "Song 3" and "setlist ran out" in last["check"]
    # A second, longer paste clears the mark it made.
    si.apply(data, {}, {"songs": ["A", "B", "C"]})
    assert last["title"] == "C" and last["check"] == ""


def test_songs_left_off_the_album_are_skipped():
    data = _show(3)
    data["tracks"][0]["keep"] = False
    si.apply(data, {}, {"songs": ["B", "C"]})
    assert [t["title"] for t in data["tracks"] if t["type"] == "song"] == ["Song 1", "B", "C"]
