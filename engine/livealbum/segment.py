"""Turn the half-second scores into tracks: songs, and the stretches between them.

Rules (his words: cuts always accurate, never blend songs; banter or long non-music gets its own track):
- Music that keeps going for at least `min_song` seconds is a song.
- A break in the music only splits a song when it is a real break: long enough, and full of a crowd,
  talking or near-silence. A quiet bar inside a song never splits it.
- Between two songs, a gap shorter than `banter_min` gets one cut, at its quietest point. The applause
  stays with the song before it, like a live record.
- A longer gap becomes its own track: banter when someone talks, crowd when it is only noise.
- Talking between songs that lasts under `talk_min` (a minute) stays on the end of the song before, never at the
  start of the next one (his rule, Nov 29). Where it starts is kept, so "Cut out the talking" can lift it out.
"""
import numpy as np

from . import fit

TALK_OVER = 0.5        # a stretch of "music" where someone talks and nobody sings at least half the time
DEFAULTS = {"min_song": 20.0, "banter_min": 20.0, "talk_min": 60.0, "break_min": 2.0}


def smooth(values, width):
    """Running median, so a single odd half second never decides anything."""
    pad = width // 2
    padded = np.pad(values, pad, mode="edge")
    return np.array([np.median(padded[i:i + width]) for i in range(len(values))])


def music_runs(frames, settings):
    """[(first_index, last_index)] of steady music, after filling small holes."""
    m = smooth(frames.music, 5)
    on = np.zeros(len(m), dtype=bool)
    state = False
    for i, value in enumerate(m):
        state = value >= 0.5 if not state else value >= 0.25    # hysteresis: hard to start, hard to stop
        on[i] = state
    hard = hard_breaks(frames)
    on &= ~hard
    runs = _runs(on)
    step = frames.step
    # Fill holes that are not real breaks. Applause with no music at all always counts, however short.
    merged = []
    for run in runs:
        a, b = merged[-1][1] + 1 if merged else 0, run[0] - 1
        if merged and not hard[a:b + 1].any() and not _real_break(frames, a, b, settings):
            merged[-1] = (merged[-1][0], run[1])
        else:
            merged.append(run)
    return [r for r in merged if (r[1] - r[0] + 1) * step >= settings["min_song"]]


def hard_breaks(frames, hold_seconds=0.9):
    """Frames inside a stretch of at least ~1 s where the music stops dead and the crowd takes over.
    A band that keeps playing under a clap-along keeps the music score high, so this only fires
    between songs, and it fires even when the gap is too short for the median to see it."""
    raw = (np.asarray(frames.music) < 0.2) & (np.asarray(frames.crowd) >= 0.5)
    hold = max(2, int(round(hold_seconds / frames.step)))
    out = np.zeros(len(raw), dtype=bool)
    for start, end in _runs(raw):
        if end - start + 1 >= hold:
            out[start:end + 1] = True
    return out


def _real_break(frames, a, b, settings):
    """Is the stretch between two music runs a break between songs?"""
    if b < a:
        return False
    seconds = (b - a + 1) * frames.step
    if seconds < settings["break_min"]:
        return False
    window = slice(a, b + 1)
    crowd = np.mean(frames.crowd[window] > 0.3)
    talk = np.mean(frames.speech[window] > 0.4)
    near = slice(max(0, a - 20), min(len(frames.loud), b + 21))
    music_level = np.percentile(frames.loud[near], 90)
    quiet = np.mean(frames.loud[window] < music_level - 18)
    return crowd + talk + quiet >= 0.5 or seconds >= 8


def _runs(mask):
    runs, start = [], None
    for i, value in enumerate(mask):
        if value and start is None:
            start = i
        if not value and start is not None:
            runs.append((start, i - 1))
            start = None
    if start is not None:
        runs.append((start, len(mask) - 1))
    return runs


def music_edges(frames, run):
    """Rough seconds where a run's music starts and stops (YAMNet patches are about a second wide)."""
    first, last = run
    start = max(0.0, frames.times[first] - 0.49)
    end = frames.times[last] + 0.49
    return start, end


def gap_kind(frames, a_end, b_start):
    """banter if someone talks for a good part of it, otherwise crowd."""
    window = (frames.times >= a_end) & (frames.times <= b_start)
    if not window.any():
        return "crowd"
    return "banter" if np.mean(frames.speech[window] > 0.4) >= 0.2 else "crowd"


def first_talk(frames, a_end, b_start):
    """Seconds where talking first holds for 1.5 s inside a gap, or None."""
    idx = np.where((frames.times > a_end) & (frames.times < b_start))[0]
    hold = max(1, int(round(1.5 / frames.step)))
    for k in range(len(idx) - hold + 1):
        if np.all(frames.speech[idx[k:k + hold]] > 0.4):
            return frames.times[idx[k]] - 0.49
    return None


def last_talk(frames, a_end, b_start):
    """Seconds where the last talking inside a gap stops."""
    idx = np.where((frames.times > a_end) & (frames.times < b_start) & (frames.speech > 0.4))[0]
    return float(frames.times[idx[-1]] + 0.49) if len(idx) else None


def crowd_fades(frames, a_end, b_start):
    """Seconds where the applause after a song dies down, or None if there was none."""
    idx = np.where((frames.times > a_end) & (frames.times < b_start))[0]
    loud = [i for i in idx if frames.crowd[i] >= 0.5]
    if not loud:
        return None
    for i in idx[idx > loud[0]]:
        if frames.crowd[i] < 0.3 and frames.speech[i] < 0.4:
            return frames.times[i] - 0.49
    return None


def plan(frames, duration, settings=None, seams=None, ranked=None, said=None):
    """The first draft of the tracks, as rough times. cutpoint.py places each cut exactly afterwards.
    `seams(start, end)` may return times inside one stretch of music where a new song begins (a segue).
    With `target_songs` in settings (his setlist, typed before it listens), the count is fitted to it, using
    `ranked(start, end)` for places a long song could split. What that did, in plain words, goes into `said`."""
    settings = {**DEFAULTS, **(settings or {})}
    runs = music_runs(frames, settings)
    if not runs:
        return [_track("other", 0.0, duration, "No music found")]
    found, segue_next = [], False
    for run in runs:
        start, end = music_edges(frames, run)
        for t in (seams(start, end) if seams else []):
            found.append({"start": start, "end": t, "segue": segue_next, "check": ""})
            segue_next, start = True, t
        found.append({"start": start, "end": end, "segue": segue_next, "check": ""})
        segue_next = False
    talked = [s for s in found if fit.talk_share(frames, s["start"], s["end"]) >= settings.get("talk_over", TALK_OVER)
              and s["end"] - s["start"] < 150 and len(found) > 1]
    if talked and getattr(frames, "singing", None) is not None:    # only the sound model hears singing apart
        found = [s for s in found if s not in talked]
        if said is not None:
            said.append(f"{len(talked)} stretch{'es' if len(talked) > 1 else ''} of talking over the band "
                        f"{'are' if len(talked) > 1 else 'is'} taken as talk, not a song.")
    if settings.get("target_songs"):
        found, words = fit.to_count(found, int(settings["target_songs"]), frames, ranked)
        if words and said is not None:
            said.append(words)
    songs = [(s["start"], s["end"]) for s in found]
    segues = {n for n, s in enumerate(found) if s["segue"]}
    checks = [s["check"] for s in found]
    tracks = []
    # Before the first song.
    lead = songs[0][0]
    if lead >= settings["banter_min"]:
        tracks.append(_track(gap_kind(frames, 0, lead), 0.0, lead, label="Intro"))
        tracks.append(_track("song", lead, songs[0][1]))
    else:
        tracks.append(_track("song", 0.0, songs[0][1]))
    for n, ((a_start, a_end), (b_start, b_end)) in enumerate(zip(songs, songs[1:]), start=1):
        gap = b_start - a_end
        if n in segues:
            tracks[-1]["end"] = b_start
            tracks.append(_track("song", b_start, b_end, checks[n] or "Songs run together here. Hear the cut just above it."))
            tracks[-1]["segue"] = True
            continue
        talk = first_talk(frames, a_end, b_start)
        # Talking under a minute stays with the song before. Only longer talk, or a long stretch of crowd or
        # silence, gets its own track.
        own = gap >= settings["banter_min"] and (talk is None or b_start - talk >= settings["talk_min"])
        if own:
            fade = crowd_fades(frames, a_end, b_start)
            # Talk opens the banter track. With no talk, up to 8 s of applause stays with the song.
            split = talk if talk is not None else min(fade if fade is not None else 1e9, a_end + 8.0)
            split = min(max(split, a_end + 0.5), b_start - 1.0)
            tracks[-1]["end"] = split
            tracks.append(_track(gap_kind(frames, a_end, b_start), split, b_start))
        else:
            tracks[-1]["end"] = b_start
            if talk is not None:
                tracks[-1]["tail_talk"] = [talk, last_talk(frames, a_end, b_start) or talk + 1.5]
        tracks.append(_track("song", b_start, b_end))
    tracks[-1]["end"] = duration
    tail = duration - songs[-1][1]
    talk = first_talk(frames, songs[-1][1], duration) if tail >= settings["banter_min"] else None
    if talk is not None and duration - talk >= settings["talk_min"]:
        tracks[-1]["end"] = talk
        tracks.append(_track("banter", talk, duration, label="Outro"))
    elif talk is not None:
        tracks[-1]["tail_talk"] = [talk, last_talk(frames, songs[-1][1], duration) or duration]
    for t, edges, check in zip([t for t in tracks if t["type"] == "song"], songs, checks):
        t["music_start"], t["music_end"] = edges
        t["check"] = t["check"] or check
    for t in tracks:
        if t["type"] == "song" and t["music_end"] - t["music_start"] < 45:
            t["check"] = t["check"] or "Short for a song. Hear it to check it is one."
    return tracks


def _track(kind, start, end, check="", label=""):
    return {"type": kind, "start": float(start), "end": float(end), "check": check, "label": label,
            "title": "", "title_from": "", "keep": True}
