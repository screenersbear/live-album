"""Fade ins and outs, pressed into the MP3 and FLAC files.

His words, Nov 30: "can we add an option to add fade ins and outs?", then "have an auto fadeout at the end and
fade in at beginning of a long show where it's not just one song by default".

- The album: the first track fades in and the last fades out. On by default for a show with more than one song
  (2 s in, 5 s out, set in Settings); a single song gets none. He can change or switch them off per show.
- Every track: one length that fades every track in and out. Off by default, so the live run between songs
  stays seamless.
- One track: its own fade in and fade out.
A track's fade is the longest of these that applies. A fade never runs past the track; when in and out would
overlap they share the track. The Original (copied, not re-encoded) files are never faded.
"""

LENGTHS = (0, 0.5, 1, 2, 3, 5, 8, 10)          # the lengths offered on screen, in seconds (0 is off)
LONGEST = 30.0
CURVE = "qsin"                                  # a quarter sine: smooth at both ends, no audible corner


def length(value):
    try:
        return round(max(0.0, min(LONGEST, float(value or 0))), 2)
    except (TypeError, ValueError):
        raise ValueError("A fade is a number of seconds.")


def of(data):
    """The show's fades, with nothing set for a show from before fades were added."""
    f = data.get("fades") or {}
    return {"first_in": length(f.get("first_in")), "last_out": length(f.get("last_out")), "every": length(f.get("every"))}


def start(data, chosen):
    """A new show's fades: the album's start and end, only when it holds more than one song."""
    songs = sum(1 for t in data["tracks"] if t["type"] == "song")
    on = songs > 1
    data["fades"] = {"first_in": length(chosen.get("album_fade_in")) if on else 0.0,
                     "last_out": length(chosen.get("album_fade_out")) if on else 0.0, "every": 0.0}


def set_show(data, change):
    f = of(data)
    for key in ("first_in", "last_out", "every"):
        if key in change:
            f[key] = length(change[key])
    data["fades"] = f


def set_track(data, track_id, change):
    t = next((x for x in data["tracks"] if x["id"] == track_id), None)
    if t is None:
        raise ValueError("No such track.")
    for key in ("fade_in", "fade_out"):
        if key in change:
            t[key] = length(change[key])


def effective(data):
    """{track id: (fade in, fade out)} in seconds, for the tracks on the album."""
    f = of(data)
    kept = [t for t in data["tracks"] if t.get("keep", True)]
    out = {}
    for n, t in enumerate(kept):
        a = max(length(t.get("fade_in")), f["every"], f["first_in"] if n == 0 else 0.0)
        b = max(length(t.get("fade_out")), f["every"], f["last_out"] if n == len(kept) - 1 else 0.0)
        room = max(0.0, t["end"] - t["start"])
        if a + b > room > 0:
            a, b = a * room / (a + b), b * room / (a + b)
        out[t["id"]] = (round(a, 3), round(b, 3))
    return out


def chain(fade):
    """The ffmpeg filters for (in, out, track length in seconds), after the track starts at time 0."""
    if not fade:
        return ""
    a, b, long = fade
    out = ""
    if a > 0:
        out += f",afade=t=in:st=0:d={a:.6f}:curve={CURVE}"
    if b > 0:
        out += f",afade=t=out:st={max(0.0, long - b):.6f}:d={b:.6f}:curve={CURVE}"
    return out
