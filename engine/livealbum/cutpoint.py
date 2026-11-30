"""Place every cut exactly: after the last note of one song, before the first note of the next,
at the quietest moment in between, on a zero crossing so there is never a click.
"""
import numpy as np

from . import onset as onsets
from .extract import read_wav
from .listen import load_model, wav_samples
from .onset import ENV, envelope


def quietest(samples, lo, hi, prefer_late=0.0):
    """The quietest 50 ms between two times. prefer_late > 0 leans toward the later end."""
    if hi <= lo:
        return lo
    env, e0 = envelope(samples, lo, hi)
    if len(env) < 5:
        return (lo + hi) / 2
    smooth = np.convolve(env, np.ones(5) / 5, mode="same")
    lean = np.linspace(prefer_late, 0, len(smooth))
    return e0 + (int(np.argmin(smooth + lean)) + 2.5) * ENV


def tail_end(samples, t, limit):
    """Where a song's last ringing note has died away: the level falls to the room's floor, or a new
    sound (applause, a voice) lifts it again. The sound model stops hearing music before the ring ends."""
    # The room's floor is judged over a longer stretch than the search, so a long fade that fills the
    # first seconds isn't taken for the floor itself.
    env, e0 = envelope(samples, t, min(limit, t + 20.0))
    if len(env) < 10:
        return t
    smooth = np.convolve(env, np.ones(5) / 5, mode="same")
    floor = np.percentile(smooth, 5)
    smooth = smooth[: int(8.0 / ENV)]
    low = smooth[0]
    for i, value in enumerate(smooth):
        if value <= floor + 1.5 or value > low + 6:
            return e0 + i * ENV + 0.1      # a little past it, to be safe
        low = min(low, value)
    return e0 + len(smooth) * ENV


def applause_end(samples, lo, hi):
    """Where the applause between two songs falls back to the room and stays there until the next song, or None
    when it doesn't (it runs into the next song, or there was none to hear)."""
    env, e0 = envelope(samples, lo, hi)
    if len(env) < 100:
        return None
    # Padded with its own edge values: padding with zeros would read as 0 dB, the loudest thing there is.
    smooth = np.convolve(np.pad(env, 7, mode="edge"), np.ones(15) / 15, mode="valid")
    floor = np.percentile(smooth, 10)
    loud = np.where(smooth > floor + 9)[0]
    if not len(loud) or smooth.max() < floor + 12:          # no applause standing above the room
        return None
    last = loud[-1]
    if (len(smooth) - last) * ENV < 0.8:                    # still going when the next song starts
        return None
    return e0 + (last + 8) * ENV


def zero_crossing(master, rate, channels, t):
    """Nudge a time onto the nearest zero crossing (within 3 ms) so the cut never clicks. Returns a sample index."""
    span = 0.003
    raw = read_wav(master, max(0.0, t - span), 2 * span)
    if channels > 1:
        raw = raw[:len(raw) // channels * channels].reshape(-1, channels).mean(axis=1)
    base = int(round(max(0.0, t - span) * rate))
    signs = np.signbit(raw)
    flips = np.where(signs[1:] != signs[:-1])[0]
    if not len(flips):
        return int(round(t * rate))
    centre = len(raw) // 2
    return base + int(flips[np.argmin(np.abs(flips - centre))]) + 1


def place(tracks, listen_path, master, rate, channels):
    """Fix every boundary between tracks in place. Adds `cut_sample` to each track's start."""
    samples = wav_samples(listen_path)
    model = load_model()
    for prev, nxt in zip(tracks, tracks[1:]):
        lo = prev.get("music_end", prev["start"] + 0.5) if prev["type"] == "song" else prev["start"] + 0.5
        lo = max(lo, prev["start"] + 0.5)
        if prev["type"] == "song" and "music_end" in prev:
            lo = max(lo, tail_end(samples, prev["music_end"], nxt["end"]))
        if nxt.get("segue"):
            t = nxt["music_start"]
            cut = quietest(samples, t - 2.0, t + 1.0)
            sample = zero_crossing(master, rate, channels, cut)
            prev["end"] = nxt["start"] = sample / rate
            nxt["start_sample"] = sample
            continue
        if nxt["type"] == "song":
            hi, sure = onsets.find(samples, model, lo, nxt.get("music_start", nxt["start"]))
            nxt["onset"] = round(hi, 3)
            if not sure:
                nxt["check"] = nxt["check"] or "Hard to hear where this song starts. Hear the cut just above it."
        else:
            hi = nxt["end"] - 0.5
        if hi - lo < 0.25:
            cut = (lo + hi) / 2 if hi > lo else hi
            nxt["check"] = nxt["check"] or "This song may run straight on from the last one. Hear the cut just above it."
        elif prev["type"] == "song" and nxt["type"] == "song":
            talk = prev.get("tail_talk")
            if talk:
                # Talking under a minute stays on the end of the song before (his rule): cut after the last
                # word, before the next song's first note.
                a = min(max(lo, talk[1] + 0.2), hi - 0.3)
                cut = quietest(samples, a, hi, prefer_late=1.5)
                _mark_talk(prev, samples, master, rate, channels, lo, talk, cut)
            else:
                # The applause stays with the song before. When it dies down to the room before the next song,
                # the cut snaps to that moment (the quietest point just after it); when it runs right into the
                # next song, the cut goes late in the gap, at its quietest.
                died = applause_end(samples, lo, hi)
                cut = quietest(samples, died, min(hi, died + 1.0)) if died is not None else \
                    quietest(samples, lo + max(0.3, 0.4 * (hi - lo)), hi, prefer_late=1.5)
        else:
            # Near where the model heard the change, but never before the last note has died away.
            target = nxt["start"]
            a, b = max(lo, target - 1.0), min(hi, target + 0.3)
            if b - a < 0.25:
                b = min(hi, a + 1.0)
            cut = quietest(samples, a, b) if b - a >= 0.05 else max(lo, min(hi, target))
        sample = zero_crossing(master, rate, channels, cut)
        prev["end"] = nxt["start"] = sample / rate
        nxt["start_sample"] = sample
    last = tracks[-1]
    if last["type"] == "song" and last.get("tail_talk") and "music_end" in last:
        lo = max(last["music_end"], tail_end(samples, last["music_end"], last["end"]))
        _mark_talk(last, samples, master, rate, channels, lo, last["tail_talk"], last["end"])
    tracks[0]["start"], tracks[0]["start_sample"] = 0.0, 0
    return tracks


def _mark_talk(song, samples, master, rate, channels, lo, talk, before):
    """Where the talking on the end of a song starts, on a zero crossing between the last note and the first
    word, for "Cut out the talking". Nothing is cut here."""
    a, b = max(lo, talk[0] - 1.0), min(talk[0] + 0.2, before - 0.5)
    if b - a < 0.05:
        a, b = lo, min(lo + 0.5, before - 0.5)
    if b - a < 0.05:
        return
    sample = zero_crossing(master, rate, channels, quietest(samples, a, b))
    if song["start"] + 1.0 < sample / rate < before - 0.5:
        song["talk_at"] = sample / rate
