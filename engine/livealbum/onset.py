"""Where does the next song really start? Two independent ears, and the cut goes before both.

1. Level: the first note lifts the sound above the gap's floor.
2. The sound model, stepped every 50 ms: the last moment it hears clearly no music marks a point the song
   can't have started before. A soft first note under loud cheering can fool the level, never both.
"""
import numpy as np

from .listen import MUSIC, MUSIC_PARTS, PATCH, RATE, SINGING

ENV = 0.01
CLEAR = 0.1      # the model hears no music below this
SURE = 0.5       # and clearly hears music above this
SLACK = 0.35     # a patch the model calls "no music" can still hold this much of a soft first note


def envelope(samples, start, end):
    """10 ms RMS levels in dB between two times, from the 16 kHz listening copy."""
    a, b = max(0, int(start * RATE)), min(len(samples), int(end * RATE))
    step = int(ENV * RATE)
    chunk = np.asarray(samples[a:b], dtype=np.float64)
    n = len(chunk) // step
    if n == 0:
        return np.array([]), a / RATE
    blocks = chunk[:n * step].reshape(n, step)
    return 10 * np.log10(np.mean(blocks ** 2, axis=1) + 1e-10), a / RATE


def by_level(samples, gap_start, rough):
    """(seconds, sure) from the level alone."""
    before, _ = envelope(samples, max(gap_start, rough - 6), rough - 0.6)
    after, _ = envelope(samples, rough, rough + 3)
    look, l0 = envelope(samples, max(gap_start, rough - 2.0), rough + 1.5)
    if len(before) < 20 or len(after) < 20 or len(look) < 5:
        return None
    floor, top = np.percentile(before, 30), np.percentile(after, 80)
    if top - floor < 6:
        return None                                   # the crowd is as loud as the band
    rise = floor + (top - floor) * 0.5
    for i in range(len(look) - 5):
        if np.all(look[i:i + 5] >= rise):
            j = i
            while j > 0 and look[j - 1] > floor + 3:   # walk back to where the note leaves the floor
                j -= 1
            return l0 + j * ENV
    return None


def by_model(samples, model, gap_start, rough):
    """The latest time the song can't have started before, from the sound model. None if unclear."""
    if model is None:
        return None
    feed = model.get_input_details()[0]["index"]
    read = model.get_output_details()[0]["index"]
    starts = np.arange(max(gap_start, rough - 4.0), rough + 1.0, 0.05)
    music = []
    for s in starts:
        a = int(s * RATE)
        patch = np.zeros(PATCH, dtype=np.float32)
        chunk = samples[a:a + PATCH]
        patch[:len(chunk)] = chunk
        model.set_tensor(feed, patch)
        model.invoke()
        out = model.get_tensor(read)[0]
        music.append(max(out[MUSIC], out[MUSIC_PARTS].max() * 0.9, out[SINGING].max()))
    first = next((i for i, v in enumerate(music) if v >= SURE), None)
    if first is None:
        return None
    clear = [i for i in range(first) if music[i] < CLEAR]
    if not clear:
        return None
    return float(starts[clear[-1]] + PATCH / RATE - SLACK)


def find(samples, model, gap_start, rough):
    """(latest safe cut time, sure). The cut must land at or before this time.
    The level is trusted only when it agrees with the model: on its own it can mistake talk or a cheer
    for the first note."""
    level = by_level(samples, gap_start, rough)
    bound = by_model(samples, model, gap_start, rough)
    if bound is not None:
        if level is not None and bound - 1.0 <= level - 0.08 <= bound:
            return level - 0.08, True
        return bound, True
    if level is not None:
        return level - 0.08, False
    return rough - 1.5, False
