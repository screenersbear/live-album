"""What it learns from his fixes, kept on this Mac (habits.json in the app's folder) and used on later shows.
His ask, Nov 30: "build all" of the ideas, among them learning from the fixes he makes.

Four kinds of fix are counted. Nothing changes until he has made the same kind of fix a few times, and Settings
says in plain words what it learned, with "Forget what it learned" to start again.

- Nudges: a cut between two songs moved by under 3 s. Once most go the same way, later shows start each such
  cut that much earlier or later (never into the music).
- Joins: two songs he joined back into one across a short break. Later shows treat a break that short as part
  of the song.
- Made Speech: a "song" he turned into Speech. Later shows take that much talking over the band as talk.
- Talk: talk on the end of a song he moved onto the next song, or lifted into its own track. Later shows do it.
"""
import json
from statistics import median

from . import edits
from .analyze import sound_of
from .settings import support

NEED = 3            # fixes of one kind before it changes anything
KEEP = 30           # the latest fixes of each kind that count
EMPTY = {"nudges": [], "joined_gaps": [], "made_speech": [], "talk": []}


def _file():
    return support() / "habits.json"


def load():
    try:
        saved = json.loads(_file().read_text())
    except (OSError, ValueError):
        saved = {}
    return {k: list(saved.get(k, [])) for k in EMPTY}


def forget():
    _file().unlink(missing_ok=True)


def _add(h, key, value):
    h[key] = (h[key] + [value])[-KEEP:]


def record(data, change, before):
    """Counts one fix. `before` is the track list as it was just before the fix."""
    what, h = change.get("do"), load()
    size = len(h["nudges"] + h["joined_gaps"] + h["made_speech"] + h["talk"])
    if what in ("move", "join"):
        i = int(change["index"])
        if not 1 <= i < len(before):
            return
        prev, nxt = before[i - 1], before[i]
        between_songs = prev["type"] == nxt["type"] == "song" and not nxt.get("segue")
        if what == "move" and between_songs and edits.talk_end(prev) is None and edits.talk_start(nxt) is None:
            moved = data["tracks"][i]["start"] - nxt["start"]
            if 0.02 <= abs(moved) <= 3.0:           # as found, before any shift it learned
                _add(h, "nudges", round(moved + nxt.get("habit_shift", 0.0), 2))
        elif what == "join" and between_songs:
            gap = nxt.get("music_start", nxt["start"]) - prev.get("music_end", prev["end"])
            if 0 < gap < 15:
                _add(h, "joined_gaps", round(gap, 2))
    elif what == "type" and change.get("type") == "banter":
        t = next((t for t in before if t.get("id") == change.get("id")), None)
        sound = sound_of(data, t["start"], t["end"]) if t and t["type"] == "song" else None
        if sound:
            _add(h, "made_speech", round(sound["speech"], 2))
    elif what in ("move_talk", "split_talk"):
        t = next((t for t in before if t.get("id") == change.get("id")), None)
        if t and edits.talk_end(t) is not None and change.get("where", "end") == "end":
            _add(h, "talk", "next" if what == "move_talk" else "own")
    if len(h["nudges"] + h["joined_gaps"] + h["made_speech"] + h["talk"]) != size:
        _file().write_text(json.dumps(h, indent=1))


def learned(h=None):
    """What it does differently now: {"nudge", "break_min", "talk_over", "talk_goes"}, each only once learned."""
    h = h or load()
    out = {}
    n = h["nudges"]
    if len(n) >= NEED:
        mid = median(n)
        same = sum(1 for x in n if (x > 0) == (mid > 0)) / len(n)
        if abs(mid) >= 0.1 and same >= 0.75:
            out["nudge"] = round(max(-1.5, min(1.5, mid)), 2)
    if len(h["joined_gaps"]) >= NEED:
        out["break_min"] = round(min(8.0, max(2.0, median(h["joined_gaps"]) + 0.5)), 1)
    if len(h["made_speech"]) >= 2 and min(h["made_speech"]) - 0.05 < 0.5:
        out["talk_over"] = round(max(0.25, min(h["made_speech"]) - 0.05), 2)
    t = h["talk"]
    for way in ("next", "own"):
        if len(t) >= NEED and t.count(way) / len(t) >= 0.75:
            out["talk_goes"] = way
    return out


def settings_for():
    """The learned values that change how it listens (merged into the settings of each new show)."""
    got = learned()
    return {k: got[k] for k in ("break_min", "talk_over") if k in got}


def lines(h=None):
    """What it learned, in plain words, for Settings."""
    h = h or load()
    got = learned(h)
    out = []
    if "nudge" in got:
        way = "later" if got["nudge"] > 0 else "earlier"
        out.append(f"Cuts between songs go {abs(got['nudge']):.1f} s {way} than it hears them "
                   f"(you moved {len(h['nudges'])} cuts, most that way).")
    if "break_min" in got:
        out.append(f"A break in the music under {got['break_min']:.1f} s stays part of the song "
                   f"(you joined {len(h['joined_gaps'])} songs split at one).")
    if "talk_over" in got:
        out.append(f"Talking over the band is talk from {round(got['talk_over'] * 100)}% talking "
                   f"(you made {len(h['made_speech'])} of those songs Speech).")
    if got.get("talk_goes") == "next":
        out.append("Talk on the end of a song goes onto the start of the next one (you moved it there).")
    elif got.get("talk_goes") == "own":
        out.append("Talk on the end of a song gets its own Speech track (you lifted it out).")
    return out


def apply(data):
    """Does on a new show what it learned from fixes. Returns a plain line, or ""."""
    got = learned()
    did = []
    tracks = data["tracks"]
    shift = got.get("nudge")
    if shift:
        moved = 0
        for i in range(1, len(tracks)):
            prev, nxt = tracks[i - 1], tracks[i]
            if prev["type"] != "song" or nxt["type"] != "song" or nxt.get("segue") \
                    or edits.talk_end(prev) is not None or edits.talk_start(nxt) is not None:
                continue
            lo = prev.get("music_end", prev["start"]) + 0.2
            hi = nxt.get("onset", nxt.get("music_start", nxt["end"])) - 0.05
            want = min(max(nxt["start"] + shift, lo), hi)
            if hi > lo and abs(want - nxt["start"]) >= 0.02:
                was = nxt["start"]
                edits._set_boundary(data, i, want)
                nxt["habit_shift"] = round(nxt["start"] - was, 3)
                moved += 1
        if moved:
            did.append(f"{moved} cut{'s' if moved > 1 else ''} moved {abs(shift):.1f} s "
                       f"{'later' if shift > 0 else 'earlier'}")
    way = got.get("talk_goes")
    if way:
        talky = [t["id"] for t in tracks[:-1] if edits.talk_end(t) is not None]
        for tid in talky:
            if way == "next":
                edits.move_talk(data, tid)
            else:
                edits.split_talk(data, tid, "end")
        if talky:
            did.append(f"talk on {len(talky)} song{'s' if len(talky) > 1 else ''} "
                       f"{'moved onto the next song' if way == 'next' else 'given its own track'}")
    return ("As you usually fix it: " + "; ".join(did) + ".") if did else ""
