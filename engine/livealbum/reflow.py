"""Keeping the setlist lined up while he fixes the tracks, and putting the cuts back as they were first found.

His words, Nov 30: "a song will say it's a song title after I add a set list, but it's actually speech ...
maybe everything needs a join option that's clear what it's joining? and a split option that resets original
splits?"

- Titles move along. Once a setlist is in, the songs keep its titles in order whatever he fixes: a titled track
  he makes Speech hands its title to the next song, two songs joined make one, a new cut takes the next title.
  A title he typed himself stays where he put it.
- The first cuts are kept, so one track or the whole show can go back to how it was first split. Undo covers it.
- A track called a song that is mostly talking is pointed out, with one tap to make it Speech.
"""
import copy

from .analyze import name_tracks, sound_of

GAP = "The setlist ran out before this song. Type its title, or join it to the song before."
FIXED = ("typed", "page")            # titles that stay where they are when the setlist moves along


def remember_first(data):
    """Keep the cuts as first found, once, before any fix."""
    if data and "first_tracks" not in data:
        data["first_tracks"] = copy.deepcopy(data["tracks"])


def song_ids(data):
    return [t["id"] for t in data["tracks"] if t["type"] == "song"]


def place_titles(data):
    """The setlist's titles, in order, onto the kept songs. Returns the plain line for the screen, or ""
    when no setlist is in."""
    titles = data.get("setlist_titles")
    if not titles:
        return ""
    tracks = data["tracks"]
    for t in tracks:
        if t.get("setlist_gap"):
            t["check"], t["setlist_gap"] = "", False
        if t["type"] != "song" and t.get("title_from") == "setlist":
            t["title"], t["title_from"] = "", ""          # it isn't a song now: back to Speech 1 and so on
    songs = [t for t in tracks if t["type"] == "song" and t.get("keep", True) is not False]
    # A setlist song he typed onto a track himself is taken out of the list; the rest go on in order.
    mine = {(t.get("title") or "").casefold() for t in songs if t.get("title_from") in FIXED}
    left = [x for x in titles if x.casefold() not in mine]
    placed = len(titles) - len(left)
    k = 0
    for t in songs:
        if t.get("title_from") in FIXED:
            continue
        if k < len(left):
            t["title"], t["title_from"] = left[k], "setlist"
            k, placed = k + 1, placed + 1
        else:
            if t.get("title_from") == "setlist":
                t["title"], t["title_from"] = "", ""
            if not t.get("check"):
                t["check"], t["setlist_gap"] = GAP, True
    name_tracks(tracks, data)
    said = f"{placed} title{'s' if placed != 1 else ''} placed from the setlist."
    if len(titles) > len(songs):
        rest = left[k:]
        names = ", ".join(rest[:3]) + (f" and {len(rest) - 3} more" if len(rest) > 3 else "")
        said = (f"Setlist has {len(titles)} songs, the show has {len(songs)}. {placed} placed in order"
                + (f"; not placed: {names}." if rest else ".") + " A song may be two tracks joined, or cut short.")
    elif len(titles) < len(songs):
        said = (f"Setlist has {len(titles)} songs, the show has {len(songs)}. {placed} placed in order; "
                f"the rest are marked for you to name.")
    return said


def _fresh_id(tracks, taken):
    n = max([int(t["id"][1:]) for t in tracks] + [int(i[1:]) for i in taken]) + 1
    taken.add(f"t{n}")
    return f"t{n}"


def first_parts(data, t):
    """The tracks first found inside track t, when there were two or more (so it can be split back)."""
    first = data.get("first_tracks") or []
    inside = [f for f in first if t["start"] - 0.01 <= (f["start"] + f["end"]) / 2 <= t["end"] + 0.01]
    return inside if len(inside) >= 2 else []


def split_back(data, track_id):
    """Track `track_id` goes back to the tracks first found inside it. Its outer edges stay where they are."""
    tracks = data["tracks"]
    t = next((x for x in tracks if x["id"] == track_id), None)
    if t is None:
        raise ValueError("No such track.")
    parts = copy.deepcopy(first_parts(data, t))
    if not parts:
        raise ValueError("That track was first found as one track, so there's nothing to split back.")
    others = {x["id"] for x in tracks if x is not t}
    taken = set()
    for p in parts:
        if p["id"] in others or p["id"] in taken:
            p["id"] = _fresh_id(tracks, taken)
        taken.add(p["id"])
        if p["id"] == t["id"] and t.get("title_from") in FIXED:
            p["title"], p["title_from"] = t["title"], t["title_from"]
        p["keep"] = t.get("keep", True)
    parts[0]["start"] = t["start"]
    if t.get("start_sample") is not None:
        parts[0]["start_sample"] = t["start_sample"]
    parts[-1]["end"] = t["end"]
    i = tracks.index(t)
    tracks[i:i + 1] = parts
    name_tracks(tracks, data)
    return parts


def reset_all(data):
    """Every cut back as first found. Titles he typed and types he chose stay on tracks that are still there."""
    first = data.get("first_tracks")
    if not first:
        raise ValueError("The first cuts aren't kept for this show.")
    now = {t["id"]: t for t in data["tracks"]}
    fresh = copy.deepcopy(first)
    for t in fresh:
        mine = now.get(t["id"])
        if not mine:
            continue
        if mine.get("title_from") in FIXED:
            t["title"], t["title_from"] = mine["title"], mine["title_from"]
        if mine.get("type_from") == "typed":
            t["type"], t["label"], t["type_from"] = mine["type"], mine.get("label", ""), "typed"
            if t["type"] != "song" and t.get("title_from") not in FIXED:
                t["title"], t["title_from"] = "", ""
    data["tracks"], data["cut_talk"] = fresh, False
    name_tracks(fresh, data)
    return fresh


def sounds_like_talk(data, t):
    """A track called a song by the listener that is mostly talking (talk over a band tuning or vamping can
    sound like music). Only a hint: he decides, with one tap."""
    if t["type"] != "song" or t.get("type_from") == "typed":
        return False
    sound = sound_of(data, t["start"], t["end"])
    if not sound:
        return False
    return sound["speech"] >= 0.45 or (t["end"] - t["start"] < 100 and sound["speech"] >= 0.25)
