"""Find songs that run straight into each other with no gap (a segue or a medley).

Inside one long stretch of music, it compares the sound before and after each moment: the key (which notes
are played) and the colour (which instruments). Where both change at once and stay changed, a new song has
likely begun. These cuts are always marked "check", because only his ear can confirm a segue.
"""
import numpy as np

from .listen import RATE, wav_samples

FRAME = 0.5          # seconds per feature step
NFFT = 8192
KERNEL = 40          # steps each side (20 s): long enough that a verse and a chorus look alike


def features(samples, start, end):
    """Key (12 note classes) and colour (24 bands) for each half second between two times."""
    hop = int(FRAME * RATE)
    a, b = int(start * RATE), int(end * RATE)
    freqs = np.fft.rfftfreq(NFFT, 1 / RATE)
    keep = (freqs > 55) & (freqs < 2000)
    note = (np.round(12 * np.log2(freqs[keep] / 440.0)) % 12).astype(int)
    edges = np.geomspace(60, 7600, 25)
    band = np.digitize(freqs, edges) - 1
    win = np.hanning(NFFT)
    rows = []
    for pos in range(a, max(a, b - NFFT), hop):
        chunk = np.asarray(samples[pos:pos + NFFT], dtype=np.float64)
        if len(chunk) < NFFT:
            break
        spec = np.abs(np.fft.rfft(chunk * win)) ** 2
        chroma = np.bincount(note, weights=spec[keep], minlength=12)
        chroma = chroma / (chroma.sum() + 1e-12)
        colour = np.log10(np.array([spec[band == k].sum() for k in range(24)]) + 1e-10)
        rows.append(np.concatenate([chroma * 4, (colour - colour.mean()) / 3]))
    return np.array(rows)


def novelty(feats, width=KERNEL):
    """How different the 20 s after each step is from the 20 s before it, in the run's own units."""
    feats = (feats - feats.mean(axis=0)) / (feats.std(axis=0) + 1e-6)
    out = np.zeros(len(feats))
    for i in range(width, len(feats) - width):
        out[i] = np.linalg.norm(feats[i:i + width].mean(axis=0) - feats[i - width:i].mean(axis=0))
    return out


def ranked(listen_path, start, end, min_song=20.0):
    """Every place inside [start, end] that could be where a new song begins, strongest first: [(time, strength)].
    Strength is how far the change stands above the music's own changes. Used to reach his setlist's count."""
    if end - start < 2 * max(min_song, 30.0):
        return []
    samples = wav_samples(listen_path)
    feats = features(samples, start, end)
    if len(feats) < 4 * KERNEL:
        return []
    score = novelty(feats)
    inner = score[KERNEL:-KERNEL]
    if not len(inner) or inner.max() <= 0:
        return []
    ratio = score / (np.median(inner) + 1e-6)
    guard = int(max(min_song, 30.0) / FRAME)
    picks = []
    for i in np.argsort(-score):
        if i < guard or len(score) - i < guard or ratio[i] < 1.15:
            continue
        if all(abs(i - j) >= guard for j, _ in picks):
            picks.append((int(i), float(ratio[i])))
    return [(float(start + i * FRAME), strength) for i, strength in picks]


def find(listen_path, start, end, min_song=20.0, hints=()):
    """Times (seconds) inside [start, end] where a new song likely begins. `hints` are listed song times."""
    if end - start < 2 * max(min_song, 30.0):
        return []
    samples = wav_samples(listen_path)
    feats = features(samples, start, end)
    if len(feats) < 4 * KERNEL:
        return []
    score = novelty(feats)
    inner = score[KERNEL:-KERNEL]
    if not len(inner) or inner.max() <= 0:
        return []
    ratio = score / (np.median(inner) + 1e-6)          # a segue stands well above the song's own changes
    z = (score - np.median(inner)) / (np.std(inner) + 1e-6)
    guard = int(max(min_song, 30.0) / FRAME)
    picks = []
    for i in np.argsort(-score):
        t = start + i * FRAME
        hinted = any(abs(t - h) < 20 for h in hints)
        strong = ratio[i] >= (1.5 if hinted else 1.9) and z[i] >= 2.0
        if not strong or i < guard or len(score) - i < guard:
            continue
        if all(abs(i - j) >= guard for j in picks):
            picks.append(i)
    return sorted(float(start + i * FRAME) for i in picks)
