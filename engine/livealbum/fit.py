"""Aim for the number of songs on his setlist, typed in before it listens.

His words, Nov 30, on "if you paste 14 songs, it hunts for 14 songs and merges or splits until the count fits":
"oh yes adding the set list up to is great also, should be one of the options before it does its work."

The listener's first guess comes first. Only when its count differs from the setlist does this step in:
- Too many songs: a "song" that is mostly talking (the singer talking over the band noodling) stops being a song
  first. Then the weakest break is closed: the shortest, with the least applause or talking in it, so a song with a
  dead-quiet breakdown in the middle becomes one song again.
- Too few: the strongest change of key and sound inside a long song is split, as for a segue.
Every change is marked for a listen, and can be undone with Join, Split back or a cut of his own.
"""
import numpy as np

SPLIT = "Split here to match your setlist. Hear the cut just above it."
JOINED = "Joined to match your setlist: the break in it looked like part of the song. Add a cut if it's two."
TALKY = 0.3             # a share of half seconds with talking this high, and it may not be a song at all


def talk_share(frames, start, end):
    """Share of half seconds between two times where someone talks and nobody sings. The sound model hears
    singing and talking apart (rapping counts as singing), so a singer talking over the band noodling shows up
    here while a sung verse doesn't. Without the model's singing score, talking alone is counted."""
    window = (frames.times >= start) & (frames.times <= end)
    if not window.any():
        return 0.0
    talking = np.asarray(frames.speech)[window] > 0.4
    if getattr(frames, "singing", None) is not None:
        talking &= np.asarray(frames.singing)[window] < 0.25
    return float(np.mean(talking))


def _share(frames, start, end, values, above):
    window = (frames.times >= start) & (frames.times <= end)
    return float(np.mean(np.asarray(values)[window] > above)) if window.any() else 0.0


def to_count(songs, target, frames, ranked=None):
    """songs: [{"start", "end", "segue", "check"}] in order. Returns (songs, what was done, in plain words)."""
    songs = [dict(s) for s in songs]
    done = {"joined": 0, "split": 0, "talk": 0}
    while target and len(songs) > target:
        best = None
        for i, s in enumerate(songs):
            talky = talk_share(frames, s["start"], s["end"])
            if talky >= TALKY and len(songs) > 1:
                score = -10 * talky
                if best is None or score < best[0]:
                    best = (score, "talk", i)
        for i, (a, b) in enumerate(zip(songs, songs[1:])):
            gap = max(0.0, b["start"] - a["end"])
            crowd = _share(frames, a["end"], b["start"], frames.crowd, 0.3)
            talk = _share(frames, a["end"], b["start"], frames.speech, 0.4)
            score = gap + 8 * crowd + 8 * talk - (5 if min(a["end"] - a["start"], b["end"] - b["start"]) < 45 else 0)
            if b.get("segue"):
                score -= 2                   # a segue the ear guessed is the first to take back
            if best is None or score < best[0]:
                best = (score, "join", i)
        _, how, i = best
        if how == "talk":
            songs.pop(i)
            done["talk"] += 1
        else:
            a, b = songs[i], songs.pop(i + 1)
            a["end"], a["check"] = b["end"], JOINED
            done["joined"] += 1
    while target and len(songs) < target and ranked:
        best = None
        for i, s in enumerate(songs):
            for t, strength in ranked(s["start"], s["end"]):
                if best is None or strength > best[0]:
                    best = (strength, i, t)
        if best is None:
            break
        _, i, t = best
        a = songs[i]
        b = {"start": t, "end": a["end"], "segue": True, "check": SPLIT}
        a["end"] = t
        songs.insert(i + 1, b)
        done["split"] += 1
    return songs, words(done, target, len(songs))


def words(done, target, now):
    parts = []
    if done["talk"]:
        parts.append(f"{done['talk']} part{'s' if done['talk'] > 1 else ''} that was mostly talking isn't counted as a song")
    if done["joined"]:
        parts.append(f"{done['joined']} song{'s' if done['joined'] > 1 else ''} with a break in the middle "
                     f"{'were' if done['joined'] > 1 else 'was'} joined back into one")
    if done["split"]:
        parts.append(f"{done['split']} long stretch{'es were' if done['split'] > 1 else ' was'} split where the music changes")
    if not parts:
        return ""
    lead = f"Your setlist has {target} songs. "
    tail = "" if now == target else f" It still found {now}, so check the marked cuts."
    return lead + "; ".join(parts).capitalize() + "." + tail
