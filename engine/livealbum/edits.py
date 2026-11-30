"""His fixes on the setlist screen: move a cut, add one, join two tracks, change a track's type or title,
and move the talking that rides on a song.

Every cut still lands on a zero crossing. Every fix is offered to the brain (if that kind is switched on).

Talking that rides on a song is marked on it: `talk_at` where talk on its end begins, `talk_until` where talk
at its start ends. A join keeps the song (never lets speech swallow it) and marks the talk it took in, so it
shows on the strip and in the list, and can be moved to the next song or split back out.
"""
from .analyze import has_music, name_tracks, no_music_kind
from .cutpoint import zero_crossing

TYPES = ("song", "banter", "crowd", "other")


def _renumber(tracks):
    for n, t in enumerate(tracks, start=1):
        t["number"] = n
    return tracks


def _set_boundary(job, i, seconds):
    tracks = job["tracks"]
    lo, hi = tracks[i - 1]["start"] + 0.2, tracks[i]["end"] - 0.2
    seconds = min(max(seconds, lo), hi)
    sample = zero_crossing(job["master"], job["rate"], job["channels"], seconds)
    tracks[i - 1]["end"] = tracks[i]["start"] = sample / job["rate"]
    tracks[i]["start_sample"] = sample
    return tracks[i]["start"]


def move_cut(job, i, seconds, brain=None):
    """Move the cut at the start of track i (1-based list index) to `seconds`."""
    tracks = job["tracks"]
    if not 1 <= i < len(tracks):
        raise ValueError("No cut there.")
    before = tracks[i]["start"]
    after = _set_boundary(job, i, seconds)
    tracks[i]["check"] = ""
    shift = after - before
    if brain and abs(shift) >= 0.05:
        brain.record("cuts", "move", "later" if shift > 0 else "earlier",
                     {"seconds": round(abs(shift), 2), "before": tracks[i - 1]["type"], "after": tracks[i]["type"]})
    return after


def add_cut(job, seconds, brain=None):
    tracks = job["tracks"]
    i = next((k for k, t in enumerate(tracks) if t["start"] + 1.0 < seconds < t["end"] - 1.0), None)
    if i is None:
        raise ValueError("Too close to another cut.")
    old = tracks[i]
    new = {**old, "id": f"t{max(int(t['id'][1:]) for t in tracks) + 1}", "title": "", "title_from": "", "check": "",
           "segue": False}
    for key in ("onset", "music_start", "music_end"):
        new.pop(key, None)
    tracks.insert(i + 1, new)
    _set_boundary(job, i + 1, seconds)
    # A cut that splits off a stretch with no music (silence, talking, the crowd) makes that piece a
    # speech or audience track, so it's never called a song or given a song title from a setlist.
    for piece in (old, new):
        if piece["type"] == "song" and not piece.get("type_from") and not has_music(job, piece):
            piece["type"], piece["label"] = no_music_kind(job, piece), ""
            if piece.get("title_from") in ("default", "", None):
                piece["title"] = ""
    name_tracks(tracks, job)
    if brain:
        brain.record("types", "add", "cut", {"inside": old["type"]})
    return _renumber(tracks)


def talk_end(t):
    """Where talk on the end of song t begins, or None."""
    at = t.get("talk_at")
    return at if t["type"] == "song" and at is not None and t["start"] + 1.0 < at < t["end"] - 0.5 else None


def talk_start(t):
    """Where talk at the start of song t ends, or None."""
    until = t.get("talk_until")
    return until if t["type"] == "song" and until is not None and t["start"] + 0.5 < until < t["end"] - 1.0 else None


def tidy(job):
    """Drops talk marks left outside their track (a cut was moved or added past them). A mark sitting right on
    the track's edge stays: that is talk lifted out by "Cut out the talking", waiting to be put back."""
    for t in job["tracks"]:
        at, until = t.get("talk_at"), t.get("talk_until")
        if at is not None and not t["start"] < at <= t["end"] + 1e-6:
            t.pop("talk_at")
        if until is not None and not t["start"] - 1e-6 <= until < t["end"]:
            t.pop("talk_until")
    return job["tracks"]


def _merge(job, a, keep):
    """Tracks a and a+1 become one. `keep` (a or a+1) is the track that stays, with its name and type."""
    tracks = job["tracks"]
    first, second = tracks[a], tracks[a + 1]
    stay, other = (first, second) if keep == a else (second, first)
    talk_was = other["start"] if other is second else other["end"]
    if other is second:                     # the other one came after: the kept track now runs on to its end
        stay["end"] = other["end"]
        if stay["type"] == "song":
            if other["type"] == "banter":
                stay["talk_at"] = min(talk_end(stay) or talk_was, talk_was)
            elif other["type"] == "song":
                stay.pop("talk_at", None)
                if talk_end(other) is not None:
                    stay["talk_at"] = other["talk_at"]
    else:                                   # it came before: the kept track now starts where it did
        stay["start"] = other["start"]
        if other.get("start_sample") is not None:
            stay["start_sample"] = other["start_sample"]
        if stay["type"] == "song":
            if other["type"] == "banter":
                stay["talk_until"] = max(talk_start(stay) or talk_was, talk_was)
            elif other["type"] == "song":
                stay.pop("talk_until", None)
                if talk_start(other) is not None:
                    stay["talk_until"] = other["talk_until"]
    for key in ("talk_split", "talk_off"):
        stay.pop(key, None)
    stay["check"] = ""
    tracks.pop(tracks.index(other))
    return stay, other


def join(job, i, brain=None):
    """Remove the cut at the start of track i (1-based list index): the two tracks either side become one.
    If one of them is a song and the other isn't, the song stays (speech or applause ride on it);
    otherwise the earlier one stays."""
    tracks = job["tracks"]
    if not 1 <= i < len(tracks):
        raise ValueError("Nothing to join.")
    a, b = tracks[i - 1], tracks[i]
    keep = i if b["type"] == "song" and a["type"] != "song" else i - 1
    stay, gone = _merge(job, i - 1, keep)
    if brain:
        brain.record("types", "remove", "cut", {"before": a["type"], "after": b["type"]})
    name_tracks(tracks, job)
    return _renumber(tracks)


def attach(job, track_id, onto, brain=None):
    """Put a whole track onto the track before it or after it ("before" / "after"): that one stays, unless
    this one is a song and that one isn't. A song always keeps its name; talk or applause rides on it."""
    tracks = job["tracks"]
    t = _find(job, track_id)
    i = tracks.index(t)
    j = i - 1 if onto == "before" else i + 1
    if 0 <= j < len(tracks) and onto in ("before", "after"):
        keep = i if t["type"] == "song" and tracks[j]["type"] != "song" else j
        _merge(job, min(i, j), keep)
    else:
        raise ValueError("There's no track there to join it onto.")
    if brain:
        brain.record("types", "remove", "cut", {"joined": t["type"], "onto": onto})
    name_tracks(tracks, job)
    return _renumber(tracks)


def move_talk(job, track_id, brain=None):
    """The talk on the end of a song goes onto the start of the next track instead, or the talk at the
    start of a song goes onto the end of the track before."""
    tracks = job["tracks"]
    t = _find(job, track_id)
    i = tracks.index(t)
    if talk_end(t) is not None and i < len(tracks) - 1:
        nxt, was = tracks[i + 1], t["end"]
        at = _set_boundary(job, i + 1, t.pop("talk_at"))
        if nxt["type"] == "song":
            nxt["talk_until"] = max(talk_start(nxt) or was, was)
        where = "next"
    elif talk_start(t) is not None and i > 0:
        prev, was = tracks[i - 1], t["start"]
        at = _set_boundary(job, i, t.pop("talk_until"))
        if prev["type"] == "song":
            prev["talk_at"] = min(talk_end(prev) or was, was)
        where = "before"
    else:
        raise ValueError("That track has no talking on it to move.")
    t["check"] = ""
    if brain:
        brain.record("cuts", "move", f"talk onto the {where} track", {"seconds": round(at, 2)})
    return _renumber(tracks)


def split_talk(job, track_id, where, brain=None):
    """Lift the talk on the end ("end") or start ("start") of a song out into its own Speech track."""
    tracks = job["tracks"]
    t = _find(job, track_id)
    i = tracks.index(t)
    at = talk_end(t) if where == "end" else talk_start(t)
    if at is None:
        raise ValueError("That track has no talking there.")
    sample = zero_crossing(job["master"], job["rate"], job["channels"], at)
    cut = sample / job["rate"]
    piece = {"id": f"t{max(int(x['id'][1:]) for x in tracks) + 1}", "type": "banter", "title": "", "title_from": "",
             "check": "", "keep": True, "label": "", "segue": False}
    if where == "end":
        piece.update(start=cut, end=t["end"], start_sample=sample)
        t["end"] = cut
        t.pop("talk_at")
        tracks.insert(i + 1, piece)
    else:
        piece.update(start=t["start"], end=cut)
        if t.get("start_sample") is not None:
            piece["start_sample"] = t["start_sample"]
        t["start"], t["start_sample"] = cut, sample
        t.pop("talk_until")
        tracks.insert(i, piece)
    if brain:
        brain.record("types", "add", "cut", {"inside": "song", "talk": where})
    name_tracks(tracks, job)
    return _renumber(tracks)


def set_type(job, track_id, kind, label="", brain=None):
    if kind not in TYPES:
        raise ValueError("Unknown type.")
    t = _find(job, track_id)
    was = t["type"]
    t["type"], t["label"] = kind, (label.strip()[:40] if kind == "other" else "")
    t["type_from"] = "typed"           # his choice: never changed back by the app
    if t["title_from"] == "default":
        t["title"] = ""
    name_tracks(job["tracks"], job)
    if brain and was != kind:
        brain.record("types", "change", f"{was} to {kind}", {"label": t["label"]} if t["label"] else None)
    return t


def set_title(job, track_id, title):
    t = _find(job, track_id)
    title = " ".join(str(title).split())[:120]
    if title and title != t["title"]:
        t["title"], t["title_from"] = title, "typed"
    return t


def set_keep(job, track_id, keep):
    """His Keep box. On a Speech track it is his say, so "Cut out the talking" leaves that track as he set it."""
    t = _find(job, track_id)
    t["keep"] = bool(keep)
    t.pop("talk_off", None)
    if t["type"] == "banter":
        t["kept_by_hand"] = bool(keep)
    return t


def talk_stays_off(job):
    """While "Cut out the talking" is ticked, every Speech track stays off the album, including one that becomes
    Speech after the box was ticked (its own track, Make it Speech, a split put back), unless he ticked its Keep
    himself. A track that stops being Speech goes back on. His words, Nov 30: "I think it leaves behind speeches"."""
    if not job.get("cut_talk"):
        return job["tracks"]
    for t in job["tracks"]:
        if t["type"] == "banter":
            if t.get("keep", True) is not False and not t.get("kept_by_hand") and not t.get("talk_split"):
                t["keep"], t["talk_off"] = False, True
        elif t.pop("talk_off", False) or t.pop("talk_split", False):
            t["keep"] = True
    return job["tracks"]


def _find(job, track_id):
    for t in job["tracks"]:
        if t["id"] == track_id:
            return t
    raise ValueError("No such track.")


def cut_talk(job, on, brain=None):
    """His "Cut out the talking" box. On: the talking riding on each song (on its end, or at its start where
    he joined it there) is lifted out into its own Speech track, and every Speech track is left off the album.
    Off: it all goes back as it was."""
    tracks = job["tracks"]

    def piece(start, end, sample, where):
        return {"id": f"t{max(int(x['id'][1:]) for x in tracks) + 1}", "type": "banter", "start": start, "end": end,
                "start_sample": sample, "title": "", "title_from": "", "check": "", "keep": False, "label": "",
                "segue": False, "talk_split": where}

    if on and not job.get("cut_talk"):
        for i in range(len(tracks) - 1, -1, -1):
            t = tracks[i]
            at, until = talk_end(t), talk_start(t)
            if at is not None:
                sample = zero_crossing(job["master"], job["rate"], job["channels"], at)
                tracks.insert(i + 1, piece(sample / job["rate"], t["end"], sample, "end"))
                t["end"] = t["talk_at"] = sample / job["rate"]
            if until is not None:
                sample = zero_crossing(job["master"], job["rate"], job["channels"], until)
                tracks.insert(i, piece(t["start"], sample / job["rate"], t.get("start_sample"), "start"))
                t["start"] = t["talk_until"] = sample / job["rate"]
                t["start_sample"] = sample
        for t in tracks:
            t.pop("kept_by_hand", None)            # ticking the box means every Speech track, his earlier ticks too
        job["cut_talk"] = True
        talk_stays_off(job)
    elif not on and job.get("cut_talk"):
        for i in range(len(tracks) - 1, -1, -1):
            t = tracks[i]
            where = t.get("talk_split")
            if not where:
                continue
            if where == "start" and i + 1 < len(tracks) and tracks[i + 1]["type"] == "song" \
                    and tracks[i + 1]["start"] == t["end"]:
                nxt = tracks[i + 1]
                nxt["start"] = t["start"]
                if t.get("start_sample") is not None:
                    nxt["start_sample"] = t["start_sample"]
                tracks.pop(i)
            elif where != "start" and i > 0 and tracks[i - 1]["type"] == "song" and tracks[i - 1]["end"] == t["start"]:
                tracks[i - 1]["end"] = t["end"]
                tracks.pop(i)
            else:
                t["keep"], t["talk_split"] = True, False      # moved since: left as its own track, put back on
        for t in tracks:
            if t.pop("talk_off", False):
                t["keep"] = True
            t.pop("kept_by_hand", None)
        job["cut_talk"] = False
    if brain:
        brain.record("types", "change", "talking cut out" if on else "talking kept")
    return name_tracks(tracks, job)
