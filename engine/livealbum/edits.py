"""His fixes on the setlist screen: move a cut, add one, join two tracks, change a track's type or title.

Every cut still lands on a zero crossing. Every fix is offered to the brain (if that kind is switched on).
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


def join(job, i, brain=None):
    """Join track i (1-based list index) onto the track before it."""
    tracks = job["tracks"]
    if not 1 <= i < len(tracks):
        raise ValueError("Nothing to join.")
    gone = tracks.pop(i)
    tracks[i - 1]["end"] = gone["end"]
    tracks[i - 1]["check"] = ""
    if brain:
        brain.record("types", "remove", "cut", {"before": tracks[i - 1]["type"], "after": gone["type"]})
    return name_tracks(tracks, job)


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
    t = _find(job, track_id)
    t["keep"] = bool(keep)
    return t


def _find(job, track_id):
    for t in job["tracks"]:
        if t["id"] == track_id:
            return t
    raise ValueError("No such track.")


def cut_talk(job, on, brain=None):
    """His "Cut out the talking" box. On: the talking on the end of each song is lifted out into its own
    Speech track, and every Speech track is left off the album. Off: it all goes back as it was."""
    tracks = job["tracks"]
    if on and not job.get("cut_talk"):
        for i in range(len(tracks) - 1, -1, -1):
            t = tracks[i]
            at = t.get("talk_at")
            if t["type"] != "song" or at is None or not t["start"] + 1.0 < at < t["end"] - 0.5:
                continue
            sample = zero_crossing(job["master"], job["rate"], job["channels"], at)
            piece = {"id": f"t{max(int(x['id'][1:]) for x in tracks) + 1}", "type": "banter", "start": sample / job["rate"],
                     "end": t["end"], "start_sample": sample, "title": "", "title_from": "", "check": "",
                     "keep": False, "label": "", "segue": False, "talk_split": True}
            t["end"] = piece["start"]
            tracks.insert(i + 1, piece)
        for t in tracks:
            if t["type"] == "banter" and t.get("keep", True) is not False and not t.get("talk_split"):
                t["keep"], t["talk_off"] = False, True
        job["cut_talk"] = True
    elif not on and job.get("cut_talk"):
        for i in range(len(tracks) - 1, 0, -1):
            t = tracks[i]
            if t.get("talk_split") and tracks[i - 1]["type"] == "song" and tracks[i - 1]["end"] == t["start"]:
                tracks[i - 1]["end"] = t["end"]
                tracks.pop(i)
            elif t.get("talk_split"):
                t["keep"], t["talk_split"] = True, False      # moved since: left as its own track, put back on
        for t in tracks:
            if t.pop("talk_off", False):
                t["keep"] = True
        job["cut_talk"] = False
    if brain:
        brain.record("types", "change", "talking cut out" if on else "talking kept")
    return name_tracks(tracks, job)
